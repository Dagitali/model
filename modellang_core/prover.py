"""
Classical first-order entailment for MODEL 0.4 through 0.27 using the Z3 Python
bindings.
"""

from itertools import product
from math import prod

from .logic import Atom, Rule, render, variables


class Prover:
    def __init__(
        self,
        facts: dict[Atom, str],
        rules: list[Rule],
    ) -> None:
        try:
            import z3
        except ImportError:
            raise ValueError(
                'MODEL 0.4 through 0.27 require Z3. Install with python3 -m pip install z3-solver',
            ) from None
        self.z = z3
        self.has_math = hasattr(facts, 'math_values')
        self.math_values = getattr(facts, 'math_values', {})
        self.solver = z3.Solver()
        self.solver.set(timeout=5000)
        self.obj = z3.DeclareSort('Individual')
        self.names = {}
        self.premises = []
        self.signatures = facts.signatures
        self.constants = {
            s: z3.Const('individual:' + s, self.obj)
            for s in facts.schema['individuals']
        }
        self.classes = {
            s: z3.Function('class:' + s, self.obj, z3.BoolSort())
            for s in facts.declared
        }
        self.roles = {}
        self.attributes = {}
        for name, sig in self.signatures.items():
            target = self.sort(sig.range)
            x, y = z3.Const('subject', self.obj), z3.Const('object', target)
            requirements = [self.classes[sig.domain](x)]
            if sig.range in ('Natural', 'PositiveInteger'):
                requirements.append(y >= (1 if sig.range == 'PositiveInteger' else 0))
            elif sig.range != 'Boolean':
                requirements.append(self.classes[sig.range](y))
            if (
                facts.schema.get('version')
                in (
                    '0.17',
                    '0.18',
                    '0.19',
                    '0.20',
                    '0.21',
                    '0.22',
                    '0.23',
                    '0.24',
                    '0.25',
                    '0.26',
                    '0.27',
                )
                and sig.kind == 'attribute'
                and sig.maximum == 1
            ):
                # Encode a partial function directly. An unasserted value is
                # unconstrained, and two distinct values cannot both hold.
                defined = z3.Function('defined:' + name, self.obj, z3.BoolSort())
                value = z3.Function('value:' + name, self.obj, target)
                self.attributes[name] = (defined, value)
                spec = z3.substitute(z3.And(*requirements), (y, value(x)))
                self.add(
                    'signature ' + name,
                    z3.ForAll([x], z3.Implies(defined(x), spec)),
                )
                continue
            pred = z3.Function('predicate:' + name, self.obj, target, z3.BoolSort())
            self.roles[name] = pred
            self.add(
                'signature ' + name,
                z3.ForAll([x, y], z3.Implies(pred(x, y), z3.And(*requirements))),
            )
        for a, label in facts.items():
            self.add(label + ' ' + render(a), self.atom(a, {}))
        for r in rules:
            self.add('rule ' + r.name, self.rule(r))
        self.numerals = {v for a in facts for v in a if v.isdecimal()}
        for r in rules:
            self.numerals.update(
                v for a in (*r.body, r.head) for v in a if v.isdecimal()
            )
        self.goals = []
        self.plans = {}
        self.trees = {}
        for kind, name, tree in facts.schema['formulas']:
            expr = self.formula(tree, {})
            if kind in ('axiom', 'definition'):
                self.add(kind + ' ' + name, expr)
            else:
                self.goals.append((kind, name, expr))
                self.trees[name] = tree
                if name in facts.schema.get('strategies', {}):
                    from . import strategies

                    if facts.schema['strategies'][name]['method'] == 'automatic':
                        self.plans[name] = ('automatic',)
                        continue
                    self.plans[name] = strategies.build(
                        self,
                        tree,
                        expr,
                        facts.schema['strategies'][name],
                    )

    def sort(
        self,
        target,
    ):
        if target == 'Boolean':
            return self.z.BoolSort()
        if target in ('Natural', 'PositiveInteger'):
            return self.z.IntSort()
        return self.obj

    def term(
        self,
        t,
        env,
    ):
        if t.startswith('?'):
            return env[t]
        if t.isdecimal():
            if hasattr(self, 'numerals'):
                self.numerals.add(t)
            return self.z.IntVal(t)
        if t in ('true', 'false'):
            return self.z.BoolVal(t == 'true')
        return self.constants[t]

    def atom(
        self,
        a,
        env,
    ):
        p, x, y = a
        if p.startswith('¬'):
            return self.z.Not(self.atom((p[1:], x, y), env))
        subject = self.term(x, env)
        if p == 'isa':
            return self.classes[y](subject)
        if p in self.attributes:
            defined, value = self.attributes[p]
            return self.z.And(defined(subject), value(subject) == self.term(y, env))
        return self.roles[p](subject, self.term(y, env))

    def rule(
        self,
        r,
    ):
        z = self.z
        env = {v: z.Const(v, self.obj) for v in sorted(variables(r.body))}
        for p, _x, y in r.body:
            if p.removeprefix('¬') != 'isa' and y.startswith('?'):
                env[y] = z.Const(
                    y,
                    self.sort(self.signatures[p.removeprefix('¬')].range),
                )
        result = z.Implies(
            z.And(*(self.atom(a, env) for a in r.body)),
            self.atom(r.head, env),
        )
        return z.ForAll(list(env.values()), result) if env else result

    def formula(
        self,
        t,
        env,
    ):
        z = self.z
        op = t[0]
        if op == 'symbolic':
            from .symbolic import formula

            return formula(t, z)
        if op == 'math':
            from .mathematics import evaluate

            result = evaluate(t[1], self.math_values, z=z)
            if isinstance(result, bool):
                return z.BoolVal(result)
            if not z.is_bool(result):
                raise ValueError('expected a mathematical proposition')
            return result
        if op == 'atom':
            return self.atom(t[1:], env)
        if op in ('=', '≠'):
            eq = self.term(t[1], env) == self.term(t[2], env)
            return eq if op == '=' else z.Not(eq)
        if op in ('∀', '∃'):
            bound = {v: z.Const(v, self.obj) for v in t[1]}
            return (z.ForAll if op == '∀' else z.Exists)(
                list(bound.values()),
                self.formula(t[2], env | bound),
            )
        a = self.formula(t[1], env)
        if op == '¬':
            return z.Not(a)
        b = self.formula(t[2], env)
        return {'∧': z.And, '∨': z.Or, '⇒': z.Implies, '⇔': lambda x, y: x == y}[op](
            a,
            b,
        )

    def add(
        self,
        label,
        expr,
    ):
        key = f'track_{len(self.names)}'
        self.names[key] = label
        self.premises.append(expr)
        self.solver.assert_and_track(expr, key)

    def support(self):
        return ', '.join(self.names[str(k)] for k in self.solver.unsat_core()) or (
            'logic and mathematical definitions' if self.has_math else 'logic alone'
        )

    def consistent(self):
        result = self.solver.check()
        if result == self.z.unsat:
            raise ValueError('inconsistent premises: ' + self.support())
        if result == self.z.unknown:
            raise ValueError(
                'premise consistency inconclusive: ' + self.solver.reason_unknown(),
            )

    def query(
        self,
        cols: tuple[str, ...],
        body: tuple[Atom, ...],
    ) -> set[tuple[str, ...]]:
        """
        Entailed projected tuples. Hidden query variables are existential.
        """
        z = self.z
        targets = {v: 'individual' for v in variables(body)}
        for p, _x, y in body:
            if p.removeprefix('¬') != 'isa' and y.startswith('?'):
                targets[y] = self.signatures[p.removeprefix('¬')].range

        def candidates(
            v,
        ):
            t = targets[v]
            if t == 'Boolean':
                return ('false', 'true')
            if t in ('Natural', 'PositiveInteger'):
                return sorted(self.numerals)
            return sorted(self.constants)

        domains = list(map(candidates, cols))
        if prod(map(len, domains)) > 10000:
            raise ValueError(
                'query exceeds 10000 candidate tuples, narrow the projection',
            )
        hidden = {
            v: z.Const(v, self.sort(t)) for v, t in targets.items() if v not in cols
        }
        # One satisfying interpretation can refute many candidate entailments.
        # A true row in that model still needs the full logical check below.
        witness = None
        if (
            not hidden
            and prod(map(len, domains)) >= 32
            and self.solver.check() == z.sat
        ):
            witness = self.solver.model()
        rows = set()
        for row in product(*domains):
            env = hidden | {
                c: self.term(v, {}) for c, v in zip(cols, row, strict=False)
            }
            goal = z.And(*(self.atom(a, env) for a in body))
            if hidden:
                goal = z.Exists(list(hidden.values()), goal)
            if witness is not None and z.is_false(
                witness.eval(goal, model_completion=True),
            ):
                continue
            proven, reason = self.try_unsat(z.Not(goal))
            if proven is None:
                raise ValueError('query inconclusive: ' + reason)
            if proven:
                rows.add(row)
        return rows

    def try_unsat(
        self,
        expr,
    ):
        self.solver.push()
        try:
            self.solver.add(expr)
            result = self.solver.check()
            if result == self.z.unsat:
                return True, self.support()
            if result == self.z.unknown:
                return None, self.solver.reason_unknown()
            return False, ''
        finally:
            self.solver.pop()

    def prove(
        self,
        kind,
        label,
        expr,
    ):
        if self.plans.get(label) == ('automatic',):
            from .search import display, solve

            report = solve(self, kind, label, expr)
            display(report)
            if report['status'] == 'PROVED' and kind in ('lemma', 'theorem'):
                self.add(kind + ' ' + label, expr)
            return report['status'] == 'PROVED'
        if label in self.plans:
            from . import strategies

            return strategies.verify(self, kind, label, expr, self.plans[label])
        proved, why = self.try_unsat(self.z.Not(expr))
        if proved:
            print(f'PROVED {kind} {label}\n  support: {why}')
            if kind == 'lemma':
                self.add('lemma ' + label, expr)
            return True
        refuted, other = self.try_unsat(expr)
        if refuted:
            status = 'DISPROVED' if kind == 'goal' else 'REFUTED'
            print(f'{status} {kind} {label}\n  support: {other}')
        elif proved is None or refuted is None:
            print(f'INCONCLUSIVE {kind} {label} ({why or other})')
        else:
            print(f'UNKNOWN {kind} {label}')
        return False
