"""
:mod:`modellang_core.logic.modal` module.

Evaluate modal formulas on finite Kripke frames.

Notes
-----
World facts constrain valuations. Laws range over all admissible valuations.
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from functools import lru_cache
from types import ModuleType
from typing import TYPE_CHECKING, Any, Self

from ..kernel import require
from ..lexical import ID
from ..numeric_syntax import NUMERIC_NAMES
from ..parsing import COMPARISONS, MODAL_ALIASES, MODAL_PREFIX, TreeParser
from .frames import FormulaLocation, agent_relation, agent_snapshot
from .proofs.solver import core_labels

if TYPE_CHECKING:
    import z3

# SECTION: CONSTANTS


TOKEN = re.compile(rf'{ID}|-?[0-9]+|<->|<=>|->|=>|<>|\[\]|[□◇@¬∧∨⇒⇔⊆()!&|=><≥≤≠]')


# !SECTION


# SECTION: PROTECTED CLASSES


class _ModalParser(TreeParser):
    """Resolve modal prefixes, membership, and comparisons within a frame."""

    pattern = TOKEN
    token_aliases = MODAL_ALIASES
    invalid_token = 'invalid modal expression {text}'
    missing_token = 'incomplete modal expression {text}'
    trailing_token = 'unexpected token in {text}'

    def identifier(
        self: Self,
        token: str,
    ) -> str:
        """
        Validate an identifier in a modal expression.

        Parameters
        ----------
        token : str
            Candidate identifier.

        Returns
        -------
        str
            Validated symbol name.
        """
        require(
            re.fullmatch(ID, token) and token not in MODAL_PREFIX,
            'expected identifier in ' + self.text,
        )
        return token

    def primary(self: Self) -> tuple[Any, ...]:
        """
        Parse a single modal operand.

        Returns
        -------
        tuple
            Modal operation or atomic proposition.
        """
        token = self.take()
        if token == 'impossible':
            return '¬', ('◇', self.expr(5))
        if token in MODAL_PREFIX:
            return token, self.expr(5)
        if token == '(':
            body = self.expr()
            require(self.take() == ')', 'unclosed parentheses in ' + self.text)
            return body
        name = self.identifier(token)
        match self.peek():
            case 'knows' | 'believes':
                return self.take(), name, self.expr(5)
            case '(':
                require(
                    name not in NUMERIC_NAMES,
                    f'{name} is a numeric function, not a Boolean membership',
                )
                self.take()
                member = self.identifier(self.take())
                require(self.take() == ')', 'expected unary membership')
                return 'member', name, member
            case '⊆':
                self.take()
                return 'subset', name, self.identifier(self.take())
            case '=' | '<' | '>' | '≤' | '≥' | '≠':
                op, value = self.take(), self.take()
                require(re.fullmatch('-?[0-9]+', value), 'expected integer')
                return 'compare', name, op, int(value)
            case _:
                return 'atom', name


# !SECTION


# SECTION: CLASSES


class Checker:
    """
    Translate modal formulas at individual worlds into solver constraints.
    """

    # SECTION: Magic Methods (Object Lifecycle)

    def __init__(
        self: Self,
        frame: dict[str, Any],
        *,
        law: bool = False,
    ) -> None:
        """
        Initialize the solver cache for one frame and evaluation mode.

        Parameters
        ----------
        frame : dict
            Worlds, accessibility relations, and local assertions.
        law : bool, optional
            Whether to check the formula across all valuations.
        """
        import z3 as z

        self.z = z
        self.frame = frame
        self.law = law
        self.vars: dict[tuple[str, str], z3.ExprRef] = {}
        self.sorts: dict[str, bool] = {}
        self.cache: dict[tuple[str, tuple[Any, ...]], z3.BoolRef] = {}
        self.premises = []
        self.explicit = set()
        if not law:
            for w, items in frame['worlds'].items():
                for label, text in items:
                    tree = parse_formula(text)
                    if frame['valuation'] == 'complete':
                        self.explicit.add((w, self.key(_signed_atom(tree))))
                    self.premises.append(
                        (f'{w} / {label} / {text}', self.eval(w, tree)),
                    )

    # !SECTION

    # SECTION: Static Methods

    @staticmethod
    def key(
        t: tuple[Any, ...],
    ) -> str:
        """
        Identify a proposition or a comparison in the valuation.

        Parameters
        ----------
        t : object
            Term or expression subtree being processed.

        Returns
        -------
        str
            Name used to identify the valuation entry.
        """
        return t[1] if t[0] == 'atom' else f'{t[1]}({t[2]})'

    # !SECTION

    # SECTION: Instance Methods

    def check(
        self: Self,
        claim: z3.BoolRef,
        extra: Sequence[tuple[str, z3.BoolRef]] = (),
    ) -> dict[str, Any]:
        """
        Determine the verdict and extract support or a countermodel.

        Parameters
        ----------
        claim : z3.ExprRef
            Boolean condition to establish in the current frame.
        extra : sequence, optional
            Additional constraints for this check.

        Returns
        -------
        dict
            Proof support, countermodel, or reason for uncertainty.

        Raises
        ------
        ValueError
            If the modal premises are inconsistent.
        """
        z = self.z
        solver, labels = self.solver(extra)

        ok = solver.check()
        require(ok != z.unknown, 'inconclusive premise check')
        if ok == z.unsat:
            raise ValueError(
                'inconsistent modal premises: '
                + ', '.join(core_labels(solver, labels)),
            )
        with solver:
            solver.add(z.Not(claim))
            result = solver.check()
            if result == z.unsat:
                return dict(
                    status='PROVED',
                    support=core_labels(solver, labels)
                    or ['frame and logical definitions'],
                )
            if result == z.unknown:
                return dict(status='UNKNOWN', reason=solver.reason_unknown())
            model = solver.model()
        assignment: dict[str, dict[str, bool | int]] = {
            w: {} for w in self.frame['worlds']
        }
        for (w, p), var in sorted(self.vars.items()):
            value = model.eval(var, model_completion=True)
            assignment[w][p] = z.is_true(value) if z.is_bool(var) else value.as_long()
        answer: dict[str, Any] = dict(
            status='REFUTED',
            countermodel=dict(
                assignment=assignment,
                accessibility={
                    w: list(edges) for w, edges in self.frame['edges'].items()
                },
                **(
                    {'agents': agent_snapshot(self.frame)}
                    if 'agents' in self.frame
                    else {}
                ),
                actual=self.frame['actual'],
                domain=list(self.frame['domain']),
            ),
        )
        # One countermodel refutes a law. A local goal can still be undecided.
        if not self.law:
            with solver:
                solver.add(claim)
                result = solver.check()
                if result != z.unsat:
                    answer['status'] = 'UNKNOWN'
                if result == z.unknown:
                    answer['reason'] = solver.reason_unknown()
        return answer

    def eval(
        self: Self,
        w: str,
        t: tuple[Any, ...],
    ) -> z3.BoolRef:
        """
        Translate a formula at a world and cache the result.

        Parameters
        ----------
        w : str
            World in which to evaluate the formula.
        t : tuple
            Parsed expression with its operator and operands.

        Returns
        -------
        z3.ExprRef
            Constraint for the formula in this world.
        """
        self.validate_references(t)
        return self._translate(w, t)

    def solver(
        self: Self,
        extra: Sequence[tuple[str, z3.BoolRef]] = (),
    ) -> tuple[z3.Solver, dict[str, str]]:
        """
        Create a solver and the labels for its assumptions.

        Parameters
        ----------
        extra : sequence, optional
            Additional constraints for this check.

        Returns
        -------
        tuple
            Configured solver and premise labels.
        """
        z = self.z
        solver = z.Solver()
        solver.set(timeout=5000)
        constraints = self.premises + list(extra)
        if not self.law and self.frame['valuation'] == 'complete':
            constraints.extend(
                (f'{w} / absent {p}', z.Not(v))
                for (w, p), v in self.vars.items()
                if (w, p) not in self.explicit and z.is_bool(v)
            )
        labels = {}
        for i, (label, expr) in enumerate(constraints):
            labels[f'premise_{i}'] = label
            solver.assert_and_track(expr, f'premise_{i}')
        return solver, labels

    def validate_references(
        self: Self,
        t: tuple[Any, ...],
    ) -> None:
        """
        Check names and sorts even in branches with no accessible worlds.

        Parameters
        ----------
        t : tuple
            Parsed expression with its operator and operands.
        """
        op = t[0]
        if op in ('knows', 'believes'):
            agent_relation(self.frame, t[1], op)
        elif op == 'member' and self.frame['domain']:
            require(t[2] in self.frame['domain'], 'individual outside modal domain')
        elif op == 'subset':
            require(
                self.frame['domain'],
                'class inclusion needs a nonempty modal domain',
            )
        elif op in ('atom', 'compare'):
            integer = op == 'compare'
            require(
                self.sorts.setdefault(t[1], integer) == integer,
                'mixed Boolean and integer use of ' + t[1],
            )
        for child in t[1:]:
            if isinstance(child, tuple):
                self.validate_references(child)

    def var(
        self: Self,
        w: str,
        key: str,
        integer: bool = False,
    ) -> z3.ExprRef:
        """
        Allocate a typed solver variable for a world and symbol.

        Parameters
        ----------
        w : str
            World in which to evaluate the formula.
        key : str
            Lookup key in the current scope.
        integer : bool, optional
            Whether the symbol denotes an integer.

        Returns
        -------
        z3.ExprRef
            Cached variable of the requested sort.
        """
        if (w, key) not in self.vars:
            self.vars[w, key] = (self.z.Int if integer else self.z.Bool)(
                'modal:' + w + ':' + key,
            )
        return self.vars[w, key]

    # !SECTION

    # SECTION: PROTECTED INSTANCE METHODS

    def _translate(
        self: Self,
        w: str,
        t: tuple[Any, ...],
    ) -> z3.BoolRef:
        """
        Translate a validated formula at the worlds it reaches.

        Parameters
        ----------
        w : str
            World at which to interpret the formula.
        t : tuple
            Validated modal syntax tree.

        Returns
        -------
        z3.BoolRef
            Constraint for this world and formula.
        """
        if (w, t) in self.cache:
            return self.cache[w, t]
        z = self.z
        op = t[0]
        if op in ('atom', 'member'):
            result = self.var(w, self.key(t))
        elif op == 'subset':
            domain = self.frame['domain']
            result = z.And(
                *(
                    z.Implies(self.var(w, f'{t[1]}({x})'), self.var(w, f'{t[2]}({x})'))
                    for x in domain
                ),
            )
        elif op == 'compare':
            result = COMPARISONS[t[2]](self.var(w, t[1], True), t[3])
        elif op in ('knows', 'believes'):
            targets = agent_relation(self.frame, t[1], op)[w]
            result = z.And(*(self._translate(v, t[2]) for v in targets))
        elif op in ('□', '◇', 'contingent', 'impossible'):
            children = [self._translate(v, t[1]) for v in self.frame['edges'][w]]
            result = {
                '□': z.And(*children),
                '◇': z.Or(*children),
                'contingent': z.And(z.Or(*children), z.Not(z.And(*children))),
                'impossible': z.Not(z.Or(*children)),
            }[op]
        elif op == '@':
            result = self._translate(self.frame['actual'], t[1])
        elif op == '¬':
            result = z.Not(self._translate(w, t[1]))
        else:
            a, b = self._translate(w, t[1]), self._translate(w, t[2])
            result = {'∧': z.And, '∨': z.Or, '⇒': z.Implies, '⇔': lambda x, y: x == y}[
                op
            ](a, b)
        self.cache[w, t] = result
        return result

    # !SECTION


# !SECTION


# SECTION: PROTECTED FUNCTIONS


def _signed_atom(
    tree: tuple[Any, ...],
) -> tuple[Any, ...]:
    """
    Check a complete valuation premise and strip its optional negation.

    Parameters
    ----------
    tree : tuple
        Parsed world premise.

    Returns
    -------
    tuple
        Boolean atom or membership for the explicit valuation.
    """
    atom = tree[1] if tree[0] == '¬' else tree
    require(
        atom[0] in ('atom', 'member'),
        'complete worlds accept only signed Boolean facts',
    )
    return atom


# !SECTION


# SECTION: FUNCTIONS


def evaluate(
    frame: dict[str, Any],
    *,
    locations: Sequence[FormulaLocation] = (),
) -> list[dict[str, Any]]:
    """
    Evaluate the obligations attached to a frame.

    Parameters
    ----------
    frame : dict
        Worlds, accessibility relations, and local assertions.
    locations : sequence, optional
        Formula source rows collected during frame construction.

    Returns
    -------
    list
        Evaluation records for the requested obligations.
    """
    # References depend on the complete frame. Independent goals and laws
    # may assign different sorts to a name. Evaluation checks shared scopes.
    if locations:
        checker = Checker(frame, law=True)
        for row, text, complete in locations:
            checker.sorts.clear()
            with row.locate_errors():
                tree = parse_formula(text)
                if complete:
                    _signed_atom(tree)
                checker.validate_references(tree)
    results = []
    checker = Checker(frame)
    checker.check(checker.z.BoolVal(True))
    for w, text in frame['goals']:
        results.append(query(frame, w, text))
    for text in frame['laws']:
        law = Checker(frame, law=True)
        tree = parse_formula(text)
        for w in frame['worlds']:
            answer = law.check(law.eval(w, tree))
            if answer['status'] != 'PROVED':
                results.append(dict(world=w, formula=text, kind='law', **answer))
                break
        else:
            results.append(dict(world='all worlds', formula=text, kind='law', **answer))
    for label, s in frame['scenarios'].items():
        origin = s['origin']
        selected = s['select'] == 'accessible'
        targets = frame['edges'][origin] if selected else [origin]
        for goal in s['infer']:
            # A rule-only scenario has its own valuation and shares only the frame.
            c = Checker(
                frame
                if selected
                else dict(
                    frame,
                    valuation='open',
                    worlds={w: [] for w in frame['worlds']},
                ),
            )
            z = c.z

            def conjunction(
                w: str,
                c: Checker = c,
                s: dict[str, Any] = s,
                z: ModuleType = z,
            ) -> z3.BoolRef:
                """
                Conjoin the local clauses at a world.

                Parameters
                ----------
                w : str
                    World in which to evaluate the formula.
                c : Checker, optional
                    Evaluator bound to the current frame.
                s : object, optional
                    Local statements for the current world.
                z : module, optional
                    Solver bindings for symbolic operations.

                Returns
                -------
                z3.ExprRef
                    Combined constraint for the local statements.
                """
                return z.And(
                    *(c.eval(w, parse_formula(t)) for t in s['assuming'] + s['rules']),
                )

            pairs = [(conjunction(w), c.eval(w, parse_formula(goal))) for w in targets]
            require(pairs, 'no accessible world for ' + label)
            if selected:
                expr = z.And(*(z.Implies(a, b) for a, b in pairs))
                exists = z.Or(*(a for a, _ in pairs))
                solver, _ = c.solver()
                compatible = solver.check(exists)
                require(
                    compatible != z.unsat,
                    'no compatible accessible world for ' + label,
                )
                if compatible == z.unknown:
                    answer = dict(status='UNKNOWN', reason=solver.reason_unknown())
                else:
                    answer = c.check(
                        expr,
                        [(label + ' / compatible accessible worlds', exists)],
                    )
            else:
                answer = c.check(
                    pairs[0][1],
                    [
                        (label + ' / ' + t, c.eval(origin, parse_formula(t)))
                        for t in s['assuming'] + s['rules']
                    ],
                )
            results.append(
                dict(world=origin, formula=goal, kind='scenario ' + label, **answer),
            )
    return results


@lru_cache(maxsize=512)
def parse_formula(
    text: str,
) -> tuple[Any, ...]:
    """
    Parse a modal formula with nested operators.

    Parameters
    ----------
    text : str
        Source text to interpret.

    Returns
    -------
    tuple
        Tree of modal operations and operands.
    """
    return _ModalParser(text).parse()


def query(
    frame: dict[str, Any],
    world: str,
    text: str,
) -> dict[str, object]:
    """
    Check a formula at a particular world.

    Parameters
    ----------
    frame : dict[str, object]
        Worlds, accessibility relations, and local assertions.
    world : str
        World in which to evaluate the formula.
    text : str
        Source text to interpret.

    Returns
    -------
    dict[str, object]
        Verdict with independent snapshots of the trace and countermodel
        when available.
    """
    require(world in frame['worlds'], 'unknown world ' + world)
    checker = Checker(frame)
    tree = parse_formula(text)
    answer = checker.check(checker.eval(world, tree))
    if frame.get('agents'):
        # Traverse the question separately from premise evaluation. The solver
        # may have cached a subformula while processing the world's facts.
        steps = []
        visited = set()

        def walk(
            w: str,
            t: tuple[Any, ...],
        ) -> None:
            """
            Visit subformulas at the worlds needed for evaluation.

            Parameters
            ----------
            w : str
                World in which to evaluate the formula.
            t : tuple
                Parsed expression with its operator and operands.
            """
            if (w, t) in visited:
                return
            visited.add((w, t))
            op = t[0]
            if op in ('knows', 'believes'):
                alternatives = agent_relation(frame, t[1], op)[w]
                steps.append(
                    dict(world=w, agent=t[1], operator=op, worlds=list(alternatives)),
                )
                for v in alternatives:
                    walk(v, t[2])
            elif op in ('□', '◇', 'contingent', 'impossible'):
                for v in frame['edges'][w]:
                    walk(v, t[1])
            elif op == '@':
                walk(frame['actual'], t[1])
            else:
                for child in t[1:]:
                    if isinstance(child, tuple):
                        walk(w, child)

        walk(world, tree)
        if steps:
            answer['alternatives'] = steps
    return dict(world=world, formula=text, **answer)


# !SECTION
