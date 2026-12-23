"""
:mod:`modellang_core.query` module.

Compile the MODEL SELECT fragment into parameterized SQLite statements.
"""

import json
import re

from .database import require
from .logic import ID
from .syntax import REF, TERM, source_level

# SECTION: CONSTANTS


SELECT = re.compile(
    rf'SELECT (.+?) FROM ({ID})(?: AS OF ([0-9]+))? WHERE (.+?)(?: ORDER BY (\?{ID})(?: (ASC|DESC))?)?(?: LIMIT ([0-9]+))?',
    re.I | re.ASCII,
)


# !SECTION


# SECTION: FUNCTIONS


def bindings(
    db,
    rev,
):
    """
    Prepare the predicate binder and cardinality estimates.

    Parameters
    ----------
    db : Database
        Open database containing the requested revision.
    rev : int
        Revision identifier in the open database.

    Returns
    -------
    tuple
        Pattern compiler and stored cardinalities.
    """
    config = json.loads(
        db.conn.execute(
            'SELECT bindings FROM revisions WHERE id=?',
            (rev['id'],),
        ).fetchone()[0],
    )

    def qualify(
        term,
    ):
        """
        Resolve a term against the root ontology.

        Parameters
        ----------
        term : str
            Identifier or literal in a query pattern.

        Returns
        -------
        str
            Qualified identifier or unchanged literal.
        """
        if (
            'root' not in config
            or term.startswith('?')
            or term.isdecimal()
            or term in ('true', 'false')
        ):
            return term
        if '.' in term:
            alias, name = term.split('.', 1)
            return config['aliases'].get(alias, alias) + '.' + name
        return config['root'] + '.' + term

    def pattern(
        text,
    ):
        """
        Parse a signed query pattern and qualify its arguments.

        Parameters
        ----------
        text : str
            Source text to interpret.

        Returns
        -------
        tuple
            Predicate, arguments and polarity.
        """
        m = re.fullmatch(rf'({TERM}) (?:has_a )?({REF})([+]?) ({TERM})', text)
        require(m, 'expected <subject> <predicate> <object>, got ' + text)
        x, p, plus, y = m.groups()
        pred = (
            'isa'
            if p in ('isa', 'is_a')
            or (source_level(config.get('version')) >= 17 and p == 'instance_of')
            else qualify(p)
        )
        require(
            not plus
            or (
                pred != 'isa' and ('root' not in config or pred in config['relations'])
            ),
            '+ requires a relation',
        )
        return pred, qualify(x), qualify(y), bool(plus)

    return pattern, config['counts']


def window(
    text,
):
    """
    Split a query into its text and optional time range.

    Parameters
    ----------
    text : str
        Source text to interpret.

    Returns
    -------
    tuple
        Query body and optional date bounds.
    """
    from .temporal import day

    match = re.fullmatch(r'(.+?) (?:AT ([^ ]+)|DURING ([^ ]+) TO ([^ ]+))', text, re.I)
    if not match:
        return text, None
    start = day(match[2] or match[3])
    end = start + 1 if match[2] else day(match[4])
    require(start < end, 'empty or reversed query window')
    return match[1], (start, end)


def snapshots(
    db,
    rev,
    span,
):
    """
    Select revision slices overlapping the requested interval.

    Parameters
    ----------
    db : Database
        Open database containing the requested revision.
    rev : int
        Revision identifier in the open database.
    span : tuple
        Start and end bounds for temporal filtering.

    Returns
    -------
    list
        Stored slices within the time window.
    """
    ir = json.loads(
        db.conn.execute('SELECT ir FROM revisions WHERE id=?', (rev['id'],)).fetchone()[
            0
        ],
    )
    return [
        row
        for row in ir.get('slices', [])
        if row['start'] < span[1] and span[0] < row['end']
    ]


def execute(
    db,
    text,
    *,
    plan=False,
    at=None,
):
    """
    Evaluate a query or describe its execution plan.

    Parameters
    ----------
    db : Database
        Open database containing the requested revision.
    text : str
        Source text to interpret.
    plan : bool, optional
        Whether to describe the query plan.
    at : object, optional
        Revision or time at which to evaluate the query.

    Returns
    -------
    dict
        Query response or execution plan.
    """
    normalized = ' '.join(text.strip().removesuffix(';').split())
    if normalized.upper().startswith('DISCOVER '):
        from .discovery import select

        return select(db, normalized, at, plan)
    m = SELECT.fullmatch(' '.join(text.strip().removesuffix(';').split()))
    require(m, 'expected SELECT ?x FROM Ontology [AS OF N] WHERE ...')
    fields, scope, v, body, order, direction, limit = m.groups()
    require(at is None or v is None, 'choose --at or AS OF')
    rev = db.revision(scope, v if v is not None else at)
    if body.lower().startswith('probability('):
        from .probability import select

        return select(db, rev, fields, body, order, limit, plan)
    body, span = window(body)
    slices = snapshots(db, rev, span) if span else []
    parse, counts = bindings(db, rev)
    parts = re.split(r'\s+AND\s+|\s*∧\s*', body, flags=re.I)
    require(len(parts) <= 32, 'at most 32 joined patterns')
    patterns = [parse(item) for item in parts]
    # Prefer constrained patterns and then joins on already bound variables.
    selected = []
    bound = set()
    while patterns:

        def cost(
            row,
        ):
            """
            Rank a candidate join by bindings and estimated selectivity.

            Parameters
            ----------
            row : object
                Current record in the input sequence.

            Returns
            -------
            tuple
                Ordering key used by the planner.
            """
            predicate, x, y, recursive = row
            free = {t for t in (x, y) if t.startswith('?')}
            return (
                len(free - bound),
                recursive,
                -len(free & bound),
                counts.get(predicate, 0),
            )

        item = min(patterns, key=cost)
        patterns.remove(item)
        selected.append(item)
        bound.update(t for t in item[1:3] if t.startswith('?'))
    require(bound, 'query requires a variable')
    aggregate = fields.upper() == 'COUNT(*)'
    cols = (
        sorted(bound)
        if aggregate or fields == '*'
        else [x.strip() for x in fields.split(',')]
    )
    require(
        len(set(cols)) == len(cols) and set(cols) <= bound,
        'expected distinct bound variables',
    )
    require(
        not order or (not aggregate and order in cols),
        'ORDER BY needs a projected variable',
    )
    if limit:
        require(0 < int(limit) <= 1000000, 'LIMIT must be 1..1000000')
    args = {'rev': rev['id']}
    tables, where, ctes, expr = [], [], [], {}
    source = 'visible_edges'
    if slices:
        source = 'dated'
        args['snapshots'] = json.dumps([s['proof'] for s in slices])
        ctes.append("""dated(epoch,revision,p,x,y) AS (
          SELECT s.key,:rev,json_extract(f.value,'$[0]'),json_extract(f.value,'$[1]'),json_extract(f.value,'$[2]')
          FROM json_each(:snapshots) s JOIN json_each(s.value) f)""")
    for i, (p, x, y, recursive) in enumerate(selected):
        alias = f't{i}'
        args[f'p{i}'] = p
        if slices and i:
            where.append(f'{alias}.epoch=t0.epoch')
        if recursive:
            seed = ''
            if not x.startswith('?'):
                seed = f' AND x=:x{i}'
            epoch = 'epoch,' if slices else ''
            retain = 'r.epoch,' if slices else ''
            same = ' AND r.epoch=e.epoch' if slices else ''
            ctes.append(f"""reach{i}({epoch}x,y) AS (
               SELECT {epoch}x,y FROM {source} WHERE revision=:rev AND p=:p{i}{seed}
               UNION SELECT {retain}r.x,e.y FROM reach{i} r JOIN {source} e
                 ON e.revision=:rev AND e.p=:p{i} AND e.x=r.y{same})""")
            tables.append(f'reach{i} {alias}')
        else:
            tables.append(source + ' ' + alias)
            where.extend([f'{alias}.revision=:rev', f'{alias}.p=:p{i}'])
        for field, val in (('x', x), ('y', y)):
            col = alias + '.' + field
            if not val.startswith('?'):
                key = f'{field}{i}'
                args[key] = val
                where.append(f'{col}=:{key}')
            elif val in expr:
                where.append(f'{col}={expr[val]}')
            else:
                expr[val] = col
    sql = 'WITH RECURSIVE ' + ', '.join(ctes) + ' ' if ctes else ''
    sql += (
        'SELECT DISTINCT '
        + ','.join(expr[c] for c in cols)
        + ' FROM '
        + ', '.join(tables)
    )
    if where:
        sql += ' WHERE ' + ' AND '.join(where)
    if aggregate:
        sql = 'SELECT COUNT(*) FROM (' + sql + ')'
    else:
        ordering = (
            [str(cols.index(order) + 1) + ' ' + (direction or 'ASC').upper()]
            if order
            else []
        )
        ordering.extend(str(i + 1) for i, k in enumerate(cols) if k != order)
        sql += ' ORDER BY ' + ', '.join(ordering)
    if limit:
        args['cap'] = int(limit)
        sql += ' LIMIT :cap'
    result = {'scope': scope, 'version': rev['version']}
    if span:
        from .temporal import iso

        result.update(
            recorded=rev['created'],
            valid_from=iso(span[0]),
            valid_until=iso(span[1]),
        )
    if plan:
        result.update(
            patterns=selected,
            sql=sql,
            parameters={k: v for k, v in args.items() if k != 'snapshots'},
            snapshot_count=len(slices),
            plan=[r[3] for r in db.conn.execute('EXPLAIN QUERY PLAN ' + sql, args)],
        )
    else:
        result.update(
            columns=['count'] if aggregate else cols,
            rows=[list(r) for r in db.conn.execute(sql, args)],
        )
    return result


def why(
    db,
    scope,
    statement,
    at=None,
):
    """
    Explain a stored result in the requested revision and scope.

    Parameters
    ----------
    db : Database
        Open database containing the requested revision.
    scope : str
        Namespace or context that limits the operation.
    statement : object
        Statement to inspect or render.
    at : object, optional
        Revision or time at which to evaluate the query.

    Returns
    -------
    list
        Evidence rows for the requested statement.
    """
    rev = db.revision(scope, at)
    statement, span = window(' '.join(statement.split()))
    require(not span or span[1] == span[0] + 1, 'why requires a single valid day')
    p, x, y, recursive = bindings(db, rev)[0](statement)
    require(
        not recursive and not x.startswith('?') and not y.startswith('?'),
        'why requires one ground fact',
    )
    if span:
        from .concepts import trace
        from .temporal import iso

        slices = snapshots(db, rev, span)
        if slices:
            snap = slices[0]
            proof = {
                (op, a, b): (label, tuple(map(tuple, parents)))
                for op, a, b, label, parents in snap['proof']
            }
            require((p, x, y) in proof, 'fact is not valid on this day')
            return [
                dict(
                    atom=a,
                    reason=proof[a][0],
                    parents=proof[a][1],
                    asserted=not proof[a][1],
                    version=rev['version'],
                    recorded=rev['created'],
                    valid_from=iso(snap['start']),
                    valid_until=iso(snap['end']),
                )
                for a in trace(proof, [(p, x, y)])
            ]
    pending = [(p, x, y)]
    seen = {}
    while pending:
        a = pending.pop()
        if a in seen:
            continue
        row = db.conn.execute(
            'SELECT ordinal,reason,parents,asserted FROM visible_edges WHERE revision=? AND p=? AND x=? AND y=?',
            (rev['id'], *a),
        ).fetchone()
        require(row, 'fact is not in the stored closure')
        parents = list(map(tuple, json.loads(row['parents'])))
        seen[a] = dict(
            ordinal=row['ordinal'],
            atom=a,
            reason=row['reason'],
            asserted=bool(row['asserted']),
            parents=parents,
        )
        pending.extend(parents)
    metadata = json.loads(
        db.conn.execute('SELECT ir FROM revisions WHERE id=?', (rev['id'],)).fetchone()[
            0
        ],
    )
    for key, data in metadata.get('provenance', {}).items():
        a = tuple(data['statement'])
        if a in seen:
            seen[a].setdefault('evidence', {})[key] = data
    for namespace, doc in metadata.get('citations', {}).items():
        from collections import defaultdict

        by_target = defaultdict(dict)
        by_rule = {}
        by_fact = {}
        for key, entry in doc['passages'].items():
            target = entry['target']
            by_target[target][key] = entry
            if target.startswith('rules / '):
                by_rule[
                    namespace + '.' + target.split(' / ', 1)[1].split(':', 1)[0]
                ] = target
            evidence = metadata.get('provenance', {}).get(namespace + '.' + key)
            if not evidence or evidence['source'] != doc['source']:
                continue
            op, x, y = evidence['statement']
            if op == 'subclass':
                by_rule[f'{namespace}.is_a({x.split('.')[-1]},{y.split('.')[-1]})'] = (
                    target
                )
            else:
                by_fact[op, x, y] = target
        for atom, step in seen.items():
            target = (
                by_fact.get(atom) if step['asserted'] else by_rule.get(step['reason'])
            )
            if target:
                step.setdefault('citations', {})[namespace] = dict(
                    file=doc['file'],
                    source=doc['source'],
                    passages=by_target[target],
                )
    return sorted(seen.values(), key=lambda row: row['ordinal'])


# !SECTION
