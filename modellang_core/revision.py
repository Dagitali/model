"""
Recompute finite Horn consequences and compare independent proof snapshots.
"""

from dataclasses import dataclass

from .kernel import require
from .learning import assumptions
from .logic import close, counterexample, matches, substitute, verdict
from .syntax import compact, tree


def without(
    source,
    number,
):
    """Remove only a marked, top-level premise and reserve its number."""
    rows = source.splitlines(keepends=True)
    hits = [i for i, n, _ in assumptions(source) if n == number]
    require(
        len(hits) == 1,
        'Expected one approved premise. Use :assumptions for the current numbers.',
    )
    line = hits[0]
    for section in tree(source).children:
        if section.text not in ('rules:', 'facts:'):
            continue
        for node in section.children:
            if node.line != line:
                continue
            require(
                not node.children,
                'Only single-line approved premises can be retracted.',
            )
            if len(section.children) == 1:
                rows[section.line - 1] = ''
            rows[line - 1] = f'# MODEL retracted {number}\n'
            return ''.join(rows)
    raise ValueError('Expected a marked premise in facts or rules.')


def affected(
    program,
    number,
):
    """Find all ground rule applications reachable from this assumption."""
    _, facts, rules, _ = program
    prefix = getattr(facts, 'schema', {}).get('namespace', '')
    line = next(i for i, n, _ in assumptions(facts.original) if n == number)
    touched = {
        a for a, label in facts.items() if label == f'{prefix} fact line {line}'.strip()
    }
    label = (prefix + '.' if prefix else '') + f'assumption_{number}'
    _, index = close(facts, rules)
    edges = {}
    for rule in rules:
        for env, parents in matches(rule.body, index):
            result = substitute(rule.head, env)
            if rule.name == label:
                touched.add(result)
            for parent in parents:
                edges.setdefault(parent, set()).add(result)
    pending = list(touched)
    while pending:
        for child in edges.get(pending.pop(), ()):
            if child not in touched:
                touched.add(child)
                pending.append(child)
    return touched


@dataclass
class Snapshot:
    program: tuple
    ground: dict
    claims: dict

    @classmethod
    def build(
        cls,
        program,
    ):
        _, facts, rules, commands = program
        ground, index = close(facts, rules)
        claims = {}
        for kind, arg in commands:
            if kind == 'theorem':
                proof, _ = close(dict.fromkeys([*facts, *arg.body]), rules)
                claims[arg.name] = (
                    'PROVED'
                    if arg.head in proof
                    else 'DISPROVED'
                    if counterexample(index, arg)
                    else 'UNKNOWN'
                )
            elif kind == 'prove':
                claims[compact(arg)] = verdict(ground, arg)
        if 'formulas' in getattr(facts, 'schema', {}) and (
            claims
            or any(k in ('lemma', 'theorem') for k, _, _ in facts.schema['formulas'])
        ):
            from .search import run_search

            claims = {
                r['name']: ('DISPROVED' if r['status'] == 'REFUTED' else r['status'])
                for r in run_search(program)
            }
        return cls(program, ground, claims)

    def report(
        self,
        after,
        number=None,
    ):
        rows = []
        if number:
            touched = affected(self.program, number)
            for atom in sorted(touched & after.ground.keys()):
                rows.append(
                    'STILL PROVED · ' + compact(atom) + ' · ' + after.ground[atom][0],
                )
        for atom in sorted(self.ground.keys() - after.ground.keys()):
            rows.append('NO LONGER DERIVED · ' + compact(atom))
        for atom in sorted(after.ground.keys() - self.ground.keys()):
            rows.append('ADDED · ' + compact(atom))
        for label in sorted(self.claims.keys() | after.claims.keys()):
            old = self.claims.get(label, 'NEW')
            new = after.claims.get(label, 'REMOVED')
            if old != new or number:
                rows.append(f'{old} → {new} · {label}')
        return rows


def conflict_report(
    text,
    path,
    error,
    active,
):
    """
    Check which single retractions would make the entire proposed edit valid.
    """
    from .certificates import checked

    lines = ['Rejected edit · ' + str(error)]
    current = {(n, body) for _, n, body in assumptions(active)}
    for _, number, body in assumptions(text):
        if (number, body) not in current:
            continue
        try:
            Snapshot.build(checked(without(active, number), path))
            Snapshot.build(checked(without(text, number), path))
        except (ValueError, OSError, RecursionError):
            continue
        lines.append(
            f'Removing assumption {number} would allow this edit. Preview with :impact {number}.',
        )
    return '\n'.join(lines)
