"""
:mod:`modellang_core.math.expressions.structures` module.

Represent natural functions, finite sets, and function and relation tables.
"""

from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction
from typing import Any, Self

from ...kernel import require

# SECTION: DATA CLASSES


@dataclass(frozen=True)
class NaturalFunction:
    """
    Represent a natural-number function by its argument and expression.

    Attributes
    ----------
    parameter : str
        Name bound to the function argument.
    body : tuple
        Parsed expression evaluated for the supplied argument.
    """

    parameter: str
    body: tuple[Any, ...]


@dataclass(frozen=True)
class Table:
    """
    Represent a finite relation or function as ordered pairs.

    Attributes
    ----------
    domain : frozenset
        Permitted input values.
    codomain : frozenset
        Permitted output values.
    graph : frozenset
        Ordered pairs belonging to the relation.
    function : bool
        Whether the relation must define a total function.
    """

    domain: frozenset[Any]
    codomain: frozenset[Any]
    graph: frozenset[tuple[Any, Any]]
    function: bool

    def lookup(
        self: Self,
        inputs: tuple[Any, ...],
    ) -> Any:
        """
        Apply a finite function or test membership in a relation.

        Parameters
        ----------
        inputs : tuple
            Evaluated arguments in source order.

        Returns
        -------
        object
            Function output or relation membership.

        Raises
        ------
        ValueError
            If the arguments are nonfinite or outside the table's domain.
        """
        require(all(map(finite, inputs)), 'table arguments must be finite')
        if self.function:
            require(
                len(inputs) == 1 and inputs[0] in self.domain,
                'function argument outside domain',
            )
            return dict(self.graph)[inputs[0]]
        require(
            len(inputs) == 2
            and inputs[0] in self.domain
            and inputs[1] in self.codomain,
            'invalid relation arguments',
        )
        return inputs in self.graph


# !SECTION


# SECTION: FUNCTIONS


def as_set(
    x: object,
) -> frozenset[Any]:
    """
    Require a finite set operand.

    Parameters
    ----------
    x : object
        Left operand or item under consideration.

    Returns
    -------
    frozenset
        Validated set operand.

    Raises
    ------
    ValueError
        If the operand is not a finite set.
    """
    if not isinstance(x, frozenset):
        raise ValueError('expected a finite set')
    return x


def finite(
    value: object,
) -> bool:
    """
    Check whether a value belongs to the finite calculation domain.

    Parameters
    ----------
    value : object
        Value to check or convert.

    Returns
    -------
    bool
        Whether the value is a supported finite operand.
    """
    return isinstance(value, Fraction) or (
        isinstance(value, (tuple, frozenset)) and all(map(finite, value))
    )


def order(
    v: object,
) -> tuple[int, Any]:
    """
    Construct a stable sorting key for heterogeneous values.

    Parameters
    ----------
    v : object
        Current value to inspect.

    Returns
    -------
    tuple
        Type rank and comparable representation.
    """
    if isinstance(v, Fraction):
        return (0, v)
    if isinstance(v, tuple):
        return (1, tuple(map(order, v)))
    return (2, show(v))


def show(
    x: object,
) -> str:
    """
    Format a mathematical value deterministically.

    Parameters
    ----------
    x : object
        Left operand or item under consideration.

    Returns
    -------
    str
        Canonical text for a value.
    """
    if isinstance(x, frozenset):
        return '{' + ', '.join(show(v) for v in sorted(x, key=order)) + '}'
    if isinstance(x, tuple):
        return '(' + ', '.join(map(show, x)) + ')'
    if isinstance(x, Table):
        return show(x.graph)
    return str(x).lower() if isinstance(x, bool) else str(x)


def table(
    domain: frozenset[Any],
    codomain: frozenset[Any],
    graph: frozenset[Any],
    function: bool,
) -> Table:
    """
    Check a relation or function against its domain and codomain.

    Parameters
    ----------
    domain : set
        Allowed input elements.
    codomain : set
        Allowed output elements.
    graph : set
        Ordered pairs defining the relation.
    function : bool
        Whether to require exactly one output per input.

    Returns
    -------
    Table
        Checked relation or total function.
    """
    as_set(domain)
    as_set(codomain)
    as_set(graph)
    for pair in graph:
        require(isinstance(pair, tuple) and len(pair) == 2, 'expected ordered pairs')
        require(
            pair[0] in domain and pair[1] in codomain,
            f'{show(pair)} outside domain × codomain',
        )
    if function:
        require(len(dict(graph)) == len(graph), 'multiple outputs for one input')
        require(set(dict(graph)) == domain, 'missing function output')
    return Table(domain, codomain, graph, function)


# !SECTION
