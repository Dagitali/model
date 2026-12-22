"""Context-local propositional and integer proof obligations."""

import re

from .logic import ID


def bullets(
    node,
):
    for item in node.children:
        item.check(item.leaf().startswith('- '), 'expected a list item')
        yield item.text[2:].strip()


def collect(
    blocks,
):
    contexts = {}
    if 'contexts' in blocks:
        for name, _, node in blocks['contexts'].mapping():
            data = {k: (v, n) for k, v, n in node.mapping()}
            node.check(
                re.fullmatch(ID, name) and data.keys() <= {'extends', 'assumes'},
                'invalid context',
            )
            parent = data['extends'][0] if 'extends' in data else None
            if parent is not None:
                node.check(re.fullmatch(ID, parent), 'expected one parent context')
            items = list(bullets(data['assumes'][1])) if 'assumes' in data else []
            if 'assumes' in data:
                node.check(items, 'empty assumptions')
            contexts[name] = dict(parent=parent, assumes=items, goals=[])
    if 'prove' in blocks:
        for name, _, node in blocks['prove'].mapping():
            if 'worlds' in blocks and name not in contexts:
                continue
            node.check(name in contexts and node.children, 'unknown context ' + name)
            contexts[name]['goals'] = list(bullets(node))
    return contexts


def evaluate(
    contexts,
):
    import z3 as z

    results = []
    for name, data in contexts.items():
        path = []
        current = name
        while current:
            if current not in contexts:
                raise ValueError('unknown parent context ' + current)
            if current in path:
                raise ValueError('cyclic context inheritance at ' + current)
            path.append(current)
            current = contexts[current]['parent']
        types = {}

        def symbol(
            s,
            kind,
            types=types,
            name=name,
        ):
            if types.setdefault(s, kind) != kind:
                raise ValueError(f'{name}: incompatible type for {s}')
            return kind('ctx:' + s)

        def atom(
            text,
            name=name,
        ):
            if m := re.fullmatch(rf'(¬?)({ID})', text):
                var = symbol(m[2], z.Bool)
                return z.Not(var) if m[1] else var
            if m := re.fullmatch(rf'({ID}) (=|>|<|≥|≤|≠) (-?[0-9]+)', text):
                x = symbol(m[1], z.Int)
                n = int(m[3])
                return {
                    '=': x == n,
                    '>': x > n,
                    '<': x < n,
                    '≥': x >= n,
                    '≤': x <= n,
                    '≠': x != n,
                }[m[2]]
            raise ValueError(f'{name}: invalid contextual expression {text}')

        def expr(
            text,
        ):
            if '⇒' not in text:
                return atom(text)
            left, right = text.split('⇒', 1)
            return z.Implies(
                z.And(*(atom(a.strip()) for a in left.split('∧'))),
                atom(right.strip()),
            )

        solver = z.Solver()
        solver.set(timeout=3000)
        labels = {}
        for owner in reversed(path):
            for statement in contexts[owner]['assumes']:
                key = f'assumption_{len(labels)}'
                labels[key] = f'{owner} [{statement}]'
                solver.assert_and_track(expr(statement), key)

        def support(
            labels=labels,
            solver=solver,
        ):
            return sorted(
                labels[str(k)] for k in solver.unsat_core() if str(k) in labels
            )

        if solver.check() != z.sat:
            raise ValueError(
                f'{name}: inconsistent or inconclusive assumptions '
                + ', '.join(support()),
            )
        for goal in data['goals']:
            g = expr(goal)
            solver.push()
            solver.add(z.Not(g))
            outcome = solver.check()
            reasons = support() if outcome == z.unsat else []
            solver.pop()
            if outcome == z.unsat:
                status = 'PROVED'
            else:
                solver.push()
                solver.add(g)
                if solver.check() == z.unsat:
                    status = 'REFUTED'
                    reasons = support()
                else:
                    status = 'UNKNOWN'
                solver.pop()
            results.append((status, f'{name} / {goal}', reasons))
    return results
