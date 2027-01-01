"""
:mod:`modellang_core.math.distributions` module.

Read finite distributions and sum exact masses of weighted Boolean events.
"""

from __future__ import annotations

import re
from collections import defaultdict
from fractions import Fraction
from typing import Any, NamedTuple, NotRequired, Self, TypedDict

from ..kernel import require
from ..language.results import Evaluation
from ..language.source import Node
from ..lexical import ID
from ..logic.modal import Checker, parse_formula
from ..numeric_syntax import number

# SECTION: PROTECTED CLASSES


class _Mass(NamedTuple):
    """Cache an exact total alongside the worlds used to explain it."""

    total: Fraction
    worlds: dict[str, str]


# !SECTION


# SECTION: CLASSES


class Distribution:
    """Share exact finite distributions and weighted event evidence."""

    # SECTION: Magic Methods (Object Lifecycle)

    def __init__(
        self: Self,
        data: ProbabilityData,
        frame: dict[str, Any] | None,
    ) -> None:
        """
        Initialize event masses and caches for the selected frame.

        Parameters
        ----------
        data : ProbabilityData
            Linked probability models and distributions.
        frame : dict[str, object] or None
            Worlds, accessibility relations, and local assertions.

        Raises
        ------
        ValueError
            If weighted worlds lack a modal frame.
        """
        self.data = data
        self.frame = frame
        self.weights = {k: Fraction(v) for k, v in data['weights'].items()}
        if self.weights and frame is None:
            raise ValueError('weighted worlds require a frame')
        self.checker = Checker(frame) if frame is not None and self.weights else None
        self.cache: dict[tuple[Any, ...], _Mass] = {}
        self.trace: list[dict[str, object]] = []

    # !SECTION

    # SECTION: Class Methods

    @classmethod
    def from_schema(
        cls: type[Self],
        schema: dict[str, Any],
        scope: str,
    ) -> Self:
        """
        Load exact distributions for a schema scope.

        Parameters
        ----------
        schema : dict
            Linked declarations grouped by reasoning domain.
        scope : str
            Namespace or context that limits the operation.

        Returns
        -------
        Self
            Distributions for the selected namespace.

        Raises
        ------
        ValueError
            If the namespace lacks a probability model.
        """
        data = schema.get('probability', {}).get(scope)
        if data is None:
            raise ValueError('no probability model in ' + scope)
        return cls(data, schema.get('modal', {}).get(scope))

    # !SECTION

    # SECTION: Instance Methods

    def weighted_mass(
        self: Self,
        tree: tuple[Any, ...],
    ) -> Fraction:
        """
        Sum the masses of assignments satisfying an event.

        Parameters
        ----------
        tree : tuple
            Parsed expression with its operator and operands.

        Returns
        -------
        Fraction
            Total probability of the event.

        Raises
        ------
        ValueError
            If weights are missing, a positive-weight world leaves the
            event open, or the solver cannot decide it.
        """
        if self.checker is None:
            raise ValueError('probability evaluation requires weighted worlds')
        if tree not in self.cache:
            hits = {}
            total = Fraction(0)
            for w, p in self.weights.items():
                if not p:
                    continue
                check = self.checker.check(self.checker.eval(w, tree))
                if check['status'] == 'UNKNOWN':
                    if reason := check.get('reason'):
                        raise ValueError(f'event check inconclusive at {w}: {reason}')
                    raise ValueError(
                        f'event is undetermined at {w}. '
                        'Supply a fact or use valuation: complete',
                    )
                if check['status'] == 'PROVED':
                    hits[w] = str(p)
                    total += p
            self.cache[tree] = _Mass(total, hits)
        return self.cache[tree].total

    # !SECTION


class ProbabilityData(TypedDict):
    """Store exact model inputs and optional linked probability results."""

    weights: dict[str, str]
    variables: dict[str, dict[str, str]]
    bayesian: dict[str, dict[str, Any]]
    evaluations: NotRequired[dict[str, Evaluation]]
    proofs: NotRequired[list[Evaluation]]
    causal: NotRequired[dict[str, dict[str, Any]]]
    pairs: NotRequired[dict[str, dict[str, Any]]]
    claims: NotRequired[dict[str, dict[str, Any]]]


# !SECTION


# SECTION: FUNCTIONS


def collect(
    block: Node,
    data: ProbabilityData,
) -> None:
    """
    Register joint distributions and their exact marginals.

    Parameters
    ----------
    block : Node
        Root of the indented declarations to read.
    data : ProbabilityData
        Linked distributions to extend with the joint table and marginals.
    """
    pairs = data['pairs'] = {}
    for name, _, node in block.mapping():
        entries = list(node.mapping())
        node.check(
            re.fullmatch(ID, name) and len(entries) == 1,
            'expected one named joint distribution',
        )
        header, _, table = entries[0]
        match = re.fullmatch(
            rf'distribution\[([0-9]+)\]\{{({ID}),({ID}),probability\}}',
            header,
        )
        if not match or not table.children or int(match[1]) != len(table.children):
            table.fail('expected distribution[N]{X,Y,probability} with N rows')
        a, b = match[2], match[3]
        table.check(
            a != b and all(k not in data['variables'] for k in (a, b)),
            'joint variables require distinct unused names',
        )
        rows = {}
        left = defaultdict[Fraction, Fraction](Fraction)
        right = defaultdict[Fraction, Fraction](Fraction)
        for row in table.children:
            cols = row.leaf().split(',')
            row.check(len(cols) == 3, 'expected two numeric outcomes and a probability')
            with row.locate_errors():
                x, y, p = (number(c.strip(), i == 2) for i, c in enumerate(cols))
            row.check((x, y) not in rows, 'duplicate joint outcome')
            rows[x, y] = p
            left[x] += p
            right[y] += p
        total = sum(rows.values())
        if total != 1:
            table.fail(f'joint probabilities must sum to 1, found {total}')
        pairs[name] = dict(
            names=[a, b],
            rows=[[str(x), str(y), str(p)] for (x, y), p in rows.items()],
        )
        for key, dist in ((a, left), (b, right)):
            data['variables'][key] = {str(x): str(p) for x, p in dist.items()}


def distribution(
    node: Node,
) -> dict[str, str]:
    """
    Normalize a finite distribution by outcome.

    Parameters
    ----------
    node : Node
        Parsed declaration with its source location.

    Returns
    -------
    dict
        Exact weights indexed by outcome.
    """
    entries = list(node.mapping())
    node.check(len(entries) == 1, 'expected one distribution')
    header, _, table = entries[0]
    m = re.fullmatch(r'distribution\[([0-9]+)\]\{value,probability\}', header)
    table.check(
        m and int(m[1]) == len(table.children) > 0,
        'expected distribution[N]{value,probability} with N rows',
    )
    outcomes = {}
    for row in table.children:
        cols = row.leaf().split(',')
        row.check(len(cols) == 2, 'expected value, probability')
        with row.locate_errors():
            value = number(cols[0].strip())
        row.check(value not in outcomes, 'duplicate outcome')
        with row.locate_errors():
            outcomes[value] = number(cols[1].strip(), True)
    total = sum(outcomes.values())
    if total != 1:
        table.fail(f'distribution probabilities must sum to 1, found {total}')
    return {str(k): str(v) for k, v in outcomes.items()}


def event(
    text: str,
    names: set[str] | None = None,
) -> tuple[Any, ...]:
    """
    Parse a Boolean event expression.

    Parameters
    ----------
    text : str
        Source text to interpret.
    names : set of str, optional
        Accumulate the atomic events needed for symbolic enumeration.

    Returns
    -------
    tuple
        Logical tree for the event.
    """
    t = parse_formula(text)

    def check(
        a: tuple[Any, ...],
    ) -> None:
        """
        Validate a component of the event expression.

        Parameters
        ----------
        a : object
            Left operand or item under consideration.
        """
        if a[0] in ('atom', 'member'):
            if names is not None:
                names.add(Checker.key(a))
            return
        require(a[0] in ('¬', '∧', '∨', '⇒', '⇔'), 'expected a Boolean event')
        for child in a[1:]:
            check(child)

    check(t)
    return t


# !SECTION
