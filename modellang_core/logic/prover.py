"""
:mod:`modellang_core.logic.prover` module.

Classical first-order entailment for MODEL using the Z3 Python bindings.
"""

from __future__ import annotations

from collections.abc import Sequence
from itertools import product
from math import prod
from typing import TYPE_CHECKING, Any, Literal, Self, cast

from ..syntax import source_level
from .horn import Atom, Rule, render, variables

if TYPE_CHECKING:
    import z3

    from ..syntax import Facts
    from .strategies import Plan

# SECTION: FUNCTIONS


def check_claim(
    solver: z3.Solver,
    labels: dict[str, str],
    claim: z3.BoolRef,
) -> tuple[str, list[str]]:
    """
    Test both polarities without retaining temporary assumptions.

    Parameters
    ----------
    solver : z3.Solver
        Solver with consistent premises.
    labels : dict
        Source labels indexed by tracking symbol.
    claim : z3.BoolRef
        Proposition to decide.

    Returns
    -------
    tuple
        Verdict and supporting premises. Only an unsatisfiable check
        establishes a proof or refutation.
    """
    import z3

    for condition, status in ((z3.Not(claim), 'PROVED'), (claim, 'REFUTED')):
        with solver:
            solver.add(condition)
            if solver.check() == z3.unsat:
                return status, core_labels(solver, labels)
    return 'UNKNOWN', []


def core_labels(
    solver: z3.Solver,
    labels: dict[str, str],
) -> list[str]:
    """
    Recover source labels for the last unsatisfiable check.

    Parameters
    ----------
    solver : z3.Solver
        Solver still in the scope of the check.
    labels : dict
        Source labels indexed by tracking symbol.

    Returns
    -------
    list of str
        Supporting premises in stable order.
    """
    return sorted(labels[str(key)] for key in solver.unsat_core())


# !SECTION


# SECTION: CLASSES


class Prover:
    """Check consistency, entailment, and projected queries with Z3."""

    def __init__(
        self: Self,
        facts: dict[Atom, str],
        rules: list[Rule],
    ) -> None:
        """
        Build the solver vocabulary and assert the theory's premises.

        Parameters
        ----------
        facts : dict[Atom, str]
            Ground assertions and associated schema metadata.
        rules : list[Rule]
            Horn clauses available for inference.

        Raises
        ------
        ValueError
            If the solver is unavailable or the theory cannot be encoded.
        """
        try:
            import z3
        except ImportError:
            raise ValueError(
                'First-order reasoning requires Z3. Install with python3 -m pip install z3-solver',
            ) from None
        self.z = z3
        self.has_math = hasattr(facts, 'math_values')
        self.math_values = getattr(facts, 'math_values', {})
        self.solver = z3.Solver()
        self.solver.set(timeout=5000)
        self.obj = z3.DeclareSort('Individual')
        self.names: dict[str, str] = {}
        self.premises: list[z3.BoolRef] = []
        # Linked programs carry schema metadata beyond the plain Horn mapping.
        facts = cast('Facts', facts)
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
                source_level(facts.schema.get('version')) >= 17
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
        self.plans: dict[str, Plan | Literal['automatic']] = {}
        self.trees = {}
        for kind, name, tree in facts.schema['formulas']:
            expr = self.formula(tree, {})
            if kind in ('axiom', 'definition'):
                self.add(kind + ' ' + name, expr)
            else:
                self.goals.append((kind, name, expr))
                self.trees[name] = tree
                if plan := facts.schema.get('strategies', {}).get(name):
                    from . import strategies

                    self.plans[name] = (
                        'automatic'
                        if plan['method'] == 'automatic'
                        else strategies.build(self, tree, expr, plan)
                    )

    def sort(
        self: Self,
        target: str,
    ) -> z3.SortRef:
        """
        Select the solver sort for a MODEL type.

        Parameters
        ----------
        target : str
            Name of the declared type.

        Returns
        -------
        z3.SortRef
            Solver sort corresponding to the declared type.
        """
        if target == 'Boolean':
            return self.z.BoolSort()
        if target in ('Natural', 'PositiveInteger'):
            return self.z.IntSort()
        return self.obj

    def term(
        self: Self,
        t: str,
        env: dict[str, z3.ExprRef],
    ) -> z3.ExprRef:
        """
        Resolve a bound term or a declared constant.

        Parameters
        ----------
        t : str
            Variable name, literal, or declared constant.
        env : dict
            Current bindings for variables.

        Returns
        -------
        z3.ExprRef
            Solver representation of the term.
        """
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
        self: Self,
        a: Atom,
        env: dict[str, z3.ExprRef],
    ) -> z3.BoolRef:
        """
        Encode a signed ground or variable atom.

        Parameters
        ----------
        a : tuple
            Predicate, subject, and object of the assertion.
        env : dict
            Current bindings for variables.

        Returns
        -------
        z3.ExprRef
            Boolean predicate with the requested polarity.
        """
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
        self: Self,
        r: Rule,
    ) -> z3.BoolRef:
        """
        Quantify a Horn implication over its variables.

        Parameters
        ----------
        r : Rule
            Horn implication to encode.

        Returns
        -------
        z3.ExprRef
            Universally closed implication.
        """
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
        self: Self,
        t: tuple[Any, ...],
        env: dict[str, z3.ExprRef],
    ) -> z3.BoolRef:
        """
        Translate a typed formula under the current bindings.

        Parameters
        ----------
        t : tuple
            Parsed expression with its operator and operands.
        env : dict
            Current bindings for variables.

        Returns
        -------
        z3.ExprRef
            Solver expression for the formula.

        Raises
        ------
        ValueError
            If the formula cannot be translated to a solver proposition.
        """
        z = self.z
        op = t[0]
        if op == 'symbolic':
            from ..symbolic import formula

            return formula(t, z)
        if op == 'math':
            from ..math.expressions import evaluate

            result = evaluate(t[1], self.math_values, z=z)
            if isinstance(result, bool):
                return z.BoolVal(result)
            if not z.is_bool(result):
                raise ValueError('expected a mathematical proposition')
            return result
        if op == 'proposition':
            return z.Bool('proposition:' + t[1])
        if op == 'bool':
            return z.BoolVal(t[1])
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
        return {
            '∧': z.And,
            '∨': z.Or,
            '⊕': z.Xor,
            '⇒': z.Implies,
            '⇔': lambda x, y: x == y,
        }[op](a, b)

    def add(
        self: Self,
        label: str,
        expr: z3.BoolRef,
    ) -> None:
        """
        Assert a premise with a label for proof explanations.

        Parameters
        ----------
        label : str
            Name used to identify the statement in reports.
        expr : z3.ExprRef
            Solver expression for the current obligation.
        """
        key = f'track_{len(self.names)}'
        self.names[key] = label
        self.premises.append(expr)
        self.solver.assert_and_track(expr, key)

    def support(self: Self) -> str:
        """
        Format the labels in the most recent unsatisfiable core.

        Returns
        -------
        str
            Comma-separated labels of supporting premises.
        """
        return ', '.join(core_labels(self.solver, self.names)) or (
            'logic and mathematical definitions' if self.has_math else 'logic alone'
        )

    def consistent(self: Self) -> None:
        """
        Reject a theory with contradictory premises.

        Raises
        ------
        ValueError
            If the asserted premises are inconsistent.
        """
        result = self.solver.check()
        if result == self.z.unsat:
            raise ValueError('inconsistent premises: ' + self.support())
        if result == self.z.unknown:
            raise ValueError(
                'premise consistency inconclusive: ' + self.solver.reason_unknown(),
            )

    def query(
        self: Self,
        cols: tuple[str, ...],
        body: tuple[Atom, ...],
    ) -> set[tuple[str, ...]]:
        """
        Project entailed tuples with existentially bound hidden variables.

        Parameters
        ----------
        cols : tuple[str, ...]
            Variables in projection order.
        body : tuple[Atom, ...]
            Premises or expression forming the body.

        Returns
        -------
        set[tuple[str, ...]]
            Entailed rows in projection order.

        Raises
        ------
        ValueError
            If the candidate count exceeds the query limit.
        """
        z = self.z
        targets = {v: 'individual' for v in variables(body)}
        for p, _x, y in body:
            if p.removeprefix('¬') != 'isa' and y.startswith('?'):
                targets[y] = self.signatures[p.removeprefix('¬')].range

        def candidates(
            v: str,
        ) -> Sequence[str]:
            """
            Enumerate possible values for a projected variable.

            Parameters
            ----------
            v : str
                Projected query variable.

            Returns
            -------
            sequence
                Possible tokens for the projected variable.
            """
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
        self: Self,
        expr: z3.BoolRef,
    ) -> tuple[bool | None, str]:
        """
        Check unsatisfiability and collect available support.

        Parameters
        ----------
        expr : z3.ExprRef
            Solver expression for the current obligation.

        Returns
        -------
        tuple
            Unsatisfiability flag and supporting labels.
        """
        with self.solver:
            self.solver.add(expr)
            result = self.solver.check()
            if result == self.z.unsat:
                return True, self.support()
            if result == self.z.unknown:
                return None, self.solver.reason_unknown()
            return False, ''

    def verdict(
        self: Self,
        expr: z3.BoolRef,
    ) -> tuple[str, str]:
        """
        Check both polarities against the same consistent premises.

        Parameters
        ----------
        expr : z3.BoolRef
            Resolved claim to decide.

        Returns
        -------
        tuple of str
            Verdict and supporting labels or reason for uncertainty.
        """
        proved, why = self.try_unsat(self.z.Not(expr))
        if proved:
            return 'PROVED', why
        refuted, other = self.try_unsat(expr)
        if refuted:
            return 'REFUTED', other
        if proved is None or refuted is None:
            return 'INCONCLUSIVE', why or other
        return 'UNKNOWN', 'Neither the claim nor its negation follows.'

    def prove(
        self: Self,
        kind: str,
        label: str,
        expr: z3.BoolRef,
    ) -> bool:
        """
        Report the proof outcome and indicate whether the claim holds.

        Parameters
        ----------
        kind : str
            Category of declaration or operation.
        label : str
            Name used to identify the statement in reports.
        expr : z3.ExprRef
            Solver expression for the current obligation.

        Returns
        -------
        bool
            Whether the solver established the claim.
        """
        plan = self.plans.get(label)
        if plan == 'automatic':
            from ..search import display, solve

            report = solve(self, kind, label, expr)
            display(report)
            if report['status'] == 'PROVED' and kind in ('lemma', 'theorem'):
                self.add(kind + ' ' + label, expr)
            return report['status'] == 'PROVED'
        if plan is not None:
            from . import strategies

            return strategies.verify(self, kind, label, expr, plan)
        status, detail = self.verdict(expr)
        if status in ('PROVED', 'REFUTED'):
            if status == 'REFUTED' and kind == 'goal':
                status = 'DISPROVED'
            print(f'{status} {kind} {label}\n  support: {detail}')
            if status == 'PROVED' and kind == 'lemma':
                self.add('lemma ' + label, expr)
        elif status == 'INCONCLUSIVE':
            print(f'INCONCLUSIVE {kind} {label} ({detail})')
        else:
            print(f'UNKNOWN {kind} {label}')
        return status == 'PROVED'


# !SECTION
