"""
:mod:`modellang_core.storage.query` module.

Compile the MODEL SELECT fragment into parameterized SQLite statements.
"""

from __future__ import annotations

import json
import re
from collections.abc import Callable
from fractions import Fraction
from typing import TYPE_CHECKING, Any, NotRequired, TypedDict

from ..kernel import require
from ..language.source import source_level
from ..lexical import ID, REF, SOURCE_TERM, VARIABLE
from ..logic.horn import trace
from .limits import row_limit

if TYPE_CHECKING:
    from .revision import RevisionStore

# SECTION: CONSTANTS


DISCOVER = re.compile(
    r'DISCOVER (IMPLICATIONS|EQUIVALENCES|INHERITANCE|SYMMETRY|'
    rf'TRANSITIVITY|CONJECTURES|ALL) FROM ({ID})(?: AS OF (\d+))?'
    r'(?: WHERE confidence >= (\d+(?:\.\d+)?))?'
    r'(?: ORDER BY (support|confidence)(?: (ASC|DESC))?)?(?: LIMIT (\d+))?',
    re.I,
)
PATTERN = re.compile(rf'({SOURCE_TERM}) (?:has_a )?({REF})([+]?) ({SOURCE_TERM})')
JOINED = re.compile(rf'{PATTERN.pattern}(?P<join> (?i:AND) | *∧ *)')
SELECT = re.compile(
    rf'SELECT (.+?) FROM ({ID})(?: AS OF ([0-9]+))? WHERE (.+)',
    re.I | re.ASCII,
)
CLAUSES = re.compile(
    rf'(?: ORDER BY ({VARIABLE})(?: (ASC|DESC))?)?(?: LIMIT ([0-9]+))?$',
    re.I | re.ASCII,
)


# !SECTION


# SECTION: CLASSES


class QueryBindings(TypedDict):
    """Describe stored query metadata shared by both snapshot schemas."""

    counts: dict[str, int]
    root: NotRequired[str]
    aliases: NotRequired[dict[str, str]]
    relations: NotRequired[list[str]]
    version: NotRequired[str]


# !SECTION


# SECTION: FUNCTIONS


def bindings(
    config: QueryBindings,
) -> tuple[Callable[[str], tuple[str, str, str, bool]], dict[str, int]]:
    """
    Prepare the predicate binder and cardinality estimates.

    Parameters
    ----------
    config : dict
        Stored names, aliases, and counts for one revision.

    Returns
    -------
    tuple
        Pattern compiler and stored cardinalities.
    """

    def pattern(
        text: str,
    ) -> tuple[str, str, str, bool]:
        """
        Parse a query pattern and qualify its arguments.

        Parameters
        ----------
        text : str
            Source text to interpret.

        Returns
        -------
        tuple
            Predicate, subject, object, and transitive traversal flag.

        Raises
        ------
        ValueError
            If the text is not a subject, predicate, and object pattern.
        """
        m = PATTERN.fullmatch(text)
        if not m:
            raise ValueError('expected <subject> <predicate> <object>, got ' + text)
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

    def qualify(
        term: str,
    ) -> str:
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

    return pattern, config['counts']


def execute(
    db: RevisionStore,
    text: str,
    *,
    plan: bool = False,
    at: int | str | None = None,
) -> dict[str, Any]:
    """
    Evaluate a query or describe its execution plan.

    Parameters
    ----------
    db : RevisionStore
        Open database containing the requested revision.
    text : str
        Source text to interpret.
    plan : bool, optional
        Whether to describe the query plan.
    at : int or str, optional
        Revision or time at which to evaluate the query.

    Returns
    -------
    dict
        Query response or execution plan.

    Raises
    ------
    ValueError
        If the query is malformed or uses an unsupported operation.
    """
    normalized = ' '.join(text.strip().removesuffix(';').split())
    if normalized.upper().startswith('DISCOVER '):
        return _discover(db, normalized, at, plan)
    m = SELECT.fullmatch(normalized)
    if not m:
        raise ValueError('expected SELECT ?x FROM Ontology [AS OF N] WHERE ...')
    fields, scope, v, body = m.groups()
    require(at is None or v is None, 'choose --at or AS OF')
    revision = v if v is not None else at

    # Consume complete patterns before interpreting identifiers as keywords.
    parts: list[str] = []
    start = 0
    while joined := JOINED.match(body, start):
        parts.append(body[start : joined.start('join')])
        require(len(parts) < 32, 'at most 32 joined patterns')
        start = joined.end()
    body = body[start:]
    order = direction = limit = None
    if not PATTERN.fullmatch(body) and (suffix := CLAUSES.search(body)):
        order, direction, cap = suffix.groups()
        limit = row_limit(cap)
        body = body[: suffix.start()]
    if not parts and body.lower().startswith('probability('):
        from ..math.probability import select

        metadata, ir = db._report(scope, revision)
        return select(metadata, ir, fields, body, order, limit, plan)
    body, span = window(body)
    rev = db._revision_row(scope, revision, 'query' if span else 'bindings')
    slices = snapshots(json.loads(rev['ir']), span) if span else []
    parse, counts = bindings(json.loads(rev['bindings']))
    parts.append(body)
    patterns = [parse(item) for item in parts]
    # Prefer constrained patterns and then joins on already bound variables.
    selected = []
    bound: set[str] = set()

    def cost(
        row: tuple[str, str, str, bool],
    ) -> tuple[int, bool, int, int]:
        """
        Rank a candidate join by bindings and estimated selectivity.

        Parameters
        ----------
        row : tuple[str, str, str, bool]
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

    while patterns:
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
    args = {'rev': rev['id']}
    tables, where, ctes = [], [], []
    expr: dict[str, str] = {}
    source = 'visible_edges'
    if slices:
        source = 'dated'
        args['snapshots'] = json.dumps([s['proof'] for s in slices])
        ctes.append("""dated(epoch,revision,p,x,y) AS (
          SELECT s.key,:rev,json_extract(f.value,'$[0]'),
                 json_extract(f.value,'$[1]'),json_extract(f.value,'$[2]')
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
        args['cap'] = limit
        sql += ' LIMIT :cap'
    result = {'scope': scope, 'version': rev['version']}
    if span:
        from ..logic.temporal import iso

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


def snapshots(
    ir: dict[str, Any],
    span: tuple[int, int],
) -> list[dict[str, Any]]:
    """
    Select revision slices overlapping the requested interval.

    Parameters
    ----------
    ir : dict
        Stored intermediate representation for the selected revision.
    span : tuple
        Start and end bounds for temporal filtering.

    Returns
    -------
    list
        Stored slices within the time window.
    """
    return [
        row
        for row in ir.get('slices', [])
        if row['start'] < span[1] and span[0] < row['end']
    ]


def why(
    db: RevisionStore,
    scope: str,
    statement: str,
    at: int | str | None = None,
) -> list[dict[str, Any]]:
    """
    Explain a stored result in the requested revision and scope.

    Parameters
    ----------
    db : RevisionStore
        Open database containing the requested revision.
    scope : str
        Namespace or context that limits the operation.
    statement : str
        Statement to inspect or render.
    at : int or str, optional
        Revision or time at which to evaluate the query.

    Returns
    -------
    list
        Evidence rows for the requested statement.
    """
    rev = db._revision_row(scope, at, 'query')
    statement, span = window(' '.join(statement.split()))
    require(not span or span[1] == span[0] + 1, 'why requires a single valid day')
    negative = statement.startswith('¬')
    if negative:
        statement = statement[1:].lstrip()
    p, x, y, recursive = bindings(json.loads(rev['bindings']))[0](statement)
    if negative:
        p = '¬' + p
    require(
        not recursive and not x.startswith('?') and not y.startswith('?'),
        'why requires one ground fact',
    )
    metadata = json.loads(rev['ir'])
    if span:
        from ..logic.temporal import iso

        slices = snapshots(metadata, span)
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
            'SELECT ordinal,reason,parents,asserted FROM visible_edges'
            ' WHERE revision=? AND p=? AND x=? AND y=?',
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
    for key, data in metadata.get('provenance', {}).items():
        a = tuple(data['statement'])
        if a in seen:
            seen[a].setdefault('evidence', {})[key] = data
    for namespace, doc in metadata.get('citations', {}).items():
        from collections import defaultdict

        by_target: defaultdict[str, dict[str, dict[str, object]]] = defaultdict(dict)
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


def window(
    text: str,
) -> tuple[str, tuple[int, int] | None]:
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
    from ..logic.temporal import day

    match = re.fullmatch(r'(.+?) (?:AT ([^ ]+)|DURING ([^ ]+) TO ([^ ]+))', text, re.I)

    # A complete pattern such as "A at ?place" already has an object.
    # Only a trailing clause outside that pattern can specify a date.
    if not match or PATTERN.fullmatch(text):
        return text, None
    start = day(match[2] or match[3])
    end = start + 1 if match[2] else day(match[4])
    require(start < end, 'empty or reversed query window')
    return match[1], (start, end)


# !SECTION


# SECTION: PROTECTED FUNCTIONS


def _discover(
    db: RevisionStore,
    text: str,
    at: int | str | None,
    plan: bool,
) -> dict[str, Any]:
    """
    Execute a discovery query against a database snapshot.

    Parameters
    ----------
    db : RevisionStore
        Open database containing the requested revision.
    text : str
        Source text to interpret.
    at : object
        Revision or time at which to evaluate the query.
    plan : bool
        Whether to describe the query plan.

    Returns
    -------
    dict
        Query results or planning information.

    Raises
    ------
    ValueError
        If the query is outside the discovery grammar.
    """
    m = DISCOVER.fullmatch(text)
    if not m:
        raise ValueError('invalid DISCOVER query')
    kind, scope, v, threshold, order, direction, limit = m.groups()
    if at is not None and v:
        raise ValueError('choose --at or AS OF')
    limit = row_limit(limit)
    result, bindings = db._report(scope, v or at, 'bindings')
    kind = kind.lower().removesuffix('s')
    rows = bindings.get('discoveries')
    if not isinstance(rows, list):
        raise ValueError('no discoveries stored for this revision')
    if kind != 'all':
        rows = [
            r
            for r in rows
            if r['kind'] == kind
            or (kind == 'inheritance' and r.get('inheritance'))
            or (kind == 'conjecture' and r.get('named'))
        ]
    if threshold:
        t = Fraction(threshold)
        if t > 1:
            raise ValueError('confidence must be in [0,1]')
        rows = [
            r
            for r in rows
            if r.get('confidence') is not None and Fraction(r['confidence']) >= t
        ]
    if order:
        key = order.lower()
        known = [r for r in rows if r.get(key) is not None]
        rows = sorted(
            known,
            key=lambda r: Fraction(r[key]),
            reverse=(direction or '').upper() == 'DESC',
        ) + [r for r in rows if r.get(key) is None]
    if plan:
        result['plan'] = 'read revision discoveries and filter exact fractions'
    else:
        result['rows'] = rows[:limit]
    return result


# !SECTION
