"""
:mod:`modellang_core.logic.proofs.prover` module.

Classical first-order entailment for MODEL using the Z3 Python bindings.
"""

from __future__ import annotations

from collections.abc import Sequence
from itertools import product
from math import prod
from typing import TYPE_CHECKING, Any, Literal, Self, cast

from ...language.source import source_level
from ...math import symbolic
from ...presentation.rendering import render
from ..horn import Atom, Rule, variables
from .solver import core_labels, countermodel, instantiate, open_universal

if TYPE_CHECKING:
    import z3  # type: ignore[import-untyped]

    from ...language.records import Facts
    from .strategies import Plan

# SECTION: CONSTANTS


SOLVER_TIMEOUT_MS = 5000


# !SECTION


# SECTION: CLASSES


class Prover:
    """Check consistency, entailment, and projected queries with Z3."""

    # SECTION: Magic Methods (Object Lifecycle)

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
                'First-order reasoning requires Z3. '
                'Install with python3 -m pip install z3-solver',
            ) from None
        self.z = z3
        self.has_math = hasattr(facts, 'math_values')
        self.math_values = getattr(facts, 'math_values', {})
        self.solver = z3.Solver()
        self.solver.set(timeout=SOLVER_TIMEOUT_MS)
        self.obj = z3.DeclareSort('Individual')
        self.names: dict[str, str] = {}
        self.origins: dict[str, str] = {}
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
        signatures = {k: (v.domain, v.range) for k, v in self.signatures.items()}
        signatures.update(facts.schema.get('predicate_types', {}))
        for name, types in signatures.items():
            args = [z3.Const(f'arg{i}', self.sort(t)) for i, t in enumerate(types)]
            requirements = []
            for arg, typ in zip(args, types, strict=True):
                if typ in ('Natural', 'PositiveInteger'):
                    requirements.append(arg >= (1 if typ == 'PositiveInteger' else 0))
                elif typ != 'Boolean':
                    requirements.append(self.classes[typ](arg))
            sig = self.signatures.get(name)
            if (
                sig is not None
                and source_level(facts.schema.get('version')) >= 17
                and sig.kind == 'attribute'
                and sig.maximum == 1
            ):
                x, y = args
                # Encode a partial function directly. An unasserted value is
                # unconstrained, and two distinct values cannot both hold.
                defined = z3.Function('defined:' + name, self.obj, z3.BoolSort())
                value = z3.Function('value:' + name, self.obj, y.sort())
                self.attributes[name] = (defined, value)
                spec = z3.substitute(z3.And(*requirements), (y, value(x)))
                self.add(
                    'signature ' + name,
                    z3.ForAll([x], z3.Implies(defined(x), spec)),
                )
                continue
            pred = z3.Function(
                'predicate:' + name,
                *(a.sort() for a in args),
                z3.BoolSort(),
            )
            self.roles[name] = pred
            if requirements:
                self.add(
                    'signature ' + name,
                    z3.ForAll(args, z3.Implies(pred(*args), z3.And(*requirements))),
                )
        locations = getattr(facts, 'premise_locations', {})
        for a, label in facts.items():
            self.add(label + ' ' + render(a), self.atom(a, {}), locations.get(label))
        for r in rules:
            self.add('rule ' + r.name, self.rule(r), locations.get(r.name))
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
                self.add(kind + ' ' + name, expr, locations.get(name))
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

    # !SECTION

    # SECTION: Instance Methods

    def add(
        self: Self,
        label: str,
        expr: z3.BoolRef,
        origin: str | None = None,
    ) -> None:
        """
        Assert a premise with a label for proof explanations.

        Parameters
        ----------
        label : str
            Name used to identify the statement in reports.
        expr : z3.ExprRef
            Solver expression for the current obligation.
        origin : str, optional
            Source location for conflict diagnostics.
        """
        key = f'track_{len(self.names)}'
        self.names[key] = label
        self.origins[key] = f'{label} at {origin}' if origin else label
        self.premises.append(expr)
        self.solver.assert_and_track(expr, key)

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

    def class_conflicts(
        self: Self,
        *,
        locations: bool = True,
    ) -> list[str]:
        """
        Test whether a consistent theory permits each class to have a member.

        Parameters
        ----------
        locations : bool, optional
            Include source paths in evidence for local diagnostics.

        Returns
        -------
        list of str
            Forced emptiness with supporting premises, or an inconclusive
            diagnostic if the solver cannot decide a membership probe.
        """
        messages = []
        for name, predicate in sorted(self.classes.items()):
            with self.solver:
                self.solver.add(predicate(self.z.FreshConst(self.obj)))
                result = self.solver.check()
                if result == self.z.unsat:
                    support = ', '.join(
                        core_labels(
                            self.solver,
                            self.origins if locations else self.names,
                        ),
                    )
                    messages.append(f'EMPTY {name}: {support}')
                elif result == self.z.unknown:
                    messages.append(
                        f'INCONCLUSIVE checking {name} for emptiness: '
                        f'{self.solver.reason_unknown()}',
                    )
                    break
        return messages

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
            support = core_labels(self.solver, self.origins)
            raise ValueError('inconsistent premises: ' + ', '.join(support))
        if result == self.z.unknown:
            raise ValueError(
                'premise consistency inconclusive: ' + self.solver.reason_unknown(),
            )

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
            return symbolic.formula(t, z)
        if op == 'math':
            from ...math.expressions.evaluation import evaluate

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
        if op == 'predicate':
            return self.roles[t[1]](*(self.term(v, env) for v in t[2:]))
        if op == 'atom':
            return self.atom(t[1:], env)
        if op in ('=', '≠'):
            eq = self.term(t[1], env) == self.term(t[2], env)
            return eq if op == '=' else z.Not(eq)

        # The parser expands ∃! as ∃w. ∀x. F(x) ⇔ x = w. Separate
        # existence from uniqueness to avoid alternating quantifiers.
        match t:
            case ('∃', (w,), ('∀', (x,), ('⇔', body, ('=', left, right)))) if (
                w != x and (left, right) == (x, w)
            ):
                first = z.Const(x, self.obj)
                second = z.Const(w, self.obj)
                predicate = self.formula(body, env | {x: first, w: second})

                # An explicit biconditional may also refer to w in F.
                if predicate.eq(z.substitute(predicate, (second, first))):
                    other = z.substitute(predicate, (first, second))
                    return z.And(
                        z.Exists([first], predicate),
                        z.ForAll(
                            [first, second],
                            z.Implies(z.And(predicate, other), first == second),
                        ),
                    )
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

    def instantiation(
        self: Self,
        goal: z3.BoolRef,
        labels: list[str],
    ) -> str:
        """
        Explain a supported universal implication at a ground conclusion.

        Parameters
        ----------
        goal : z3.BoolRef
            Established conclusion.
        labels : list of str
            Premises selected by the solver or replayed proof.

        Returns
        -------
        str
            Ground instance if its antecedents are present in the support.
        """
        selected = set(labels)
        premises = {
            name: expr
            for name, expr in zip(self.names.values(), self.premises, strict=True)
            if name in selected
        }
        for name, rule in premises.items():
            bindings: dict[str, str] = {}
            needs = instantiate(self.z, rule, goal, bindings=bindings)
            if needs is None or not all(
                any(item.eq(required) for item in premises.values())
                for required in needs
            ):
                continue
            substitutions = ', '.join(f'{k} = {v}' for k, v in bindings.items())
            instance = ' ⇒ '.join(
                filter(None, (' ∧ '.join(map(str, needs)), str(goal))),
            )
            for prefix in ('individual:', 'class:', 'predicate:'):
                instance = instance.replace(prefix, '')
            return f'Universal instantiation of {name} ({substitutions}): {instance}.'
        return ''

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

    def try_unsat(
        self: Self,
        expr: z3.BoolRef,
        *,
        negate: bool = False,
    ) -> tuple[bool | None, str]:
        """
        Check unsatisfiability and collect available support.

        Parameters
        ----------
        expr : z3.ExprRef
            Solver expression for the current obligation.
        negate : bool, optional
            Check the negated goal and collect explanatory evidence.

        Returns
        -------
        tuple
            Unsatisfiability flag and support, countermodel, or reason.
        """
        tested = open_universal(expr) if negate else expr
        with self.solver:
            self.solver.add(self.z.Not(tested) if negate else tested)
            result = self.solver.check()
            if result == self.z.unsat:
                support = self.support()
                if negate and self.z.is_app(expr):
                    labels = core_labels(self.solver, self.names)
                    if step := self.instantiation(expr, labels):
                        support += '\n  ' + step
                return True, support
            if result == self.z.unknown:
                reason = self.solver.reason_unknown()
                if reason in {'timeout', 'canceled', 'cancelled'}:
                    reason += f' (solver limit {SOLVER_TIMEOUT_MS} ms)'
                return None, reason
            detail = countermodel(self.solver.model(), tested) if negate else ''
            return False, detail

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
        proved, why = self.try_unsat(expr, negate=True)
        if proved is None:
            return 'INCONCLUSIVE', why
        if proved:
            return 'PROVED', why
        refuted, other = self.try_unsat(expr)
        if refuted:
            return 'REFUTED', other
        if refuted is None:
            return 'INCONCLUSIVE', other
        return 'UNKNOWN', why or 'Neither the claim nor its negation follows.'

    # !SECTION


# !SECTION
