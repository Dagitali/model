"""
:mod:`modellang_core.math.sequences` module.

Generate candidate recurrences and polynomial predictions from finite samples.

Notes
-----
A match supports a conjecture. Induction checks it against a declared rule.
"""

from collections.abc import Iterator
from fractions import Fraction
from itertools import pairwise
from typing import Any, TypedDict

# SECTION: CONSTANTS


METHODS = {'differences', 'recurrence', 'polynomial'}


# !SECTION


# SECTION: CLASSES


class SequenceConfig(TypedDict):
    """Pair observed terms with the selected discovery methods."""

    values: list[int]
    methods: list[str]


# !SECTION


# SECTION: FUNCTIONS


def patterns(
    name: str,
    config: SequenceConfig,
) -> Iterator[dict[str, Any]]:
    """
    Generate candidate patterns and predictions for a sequence.

    Parameters
    ----------
    name : str
        Name of the sequence under consideration.
    config : dict
        Options governing the declaration.

    Yields
    ------
    dict
        One proposed sequence pattern with its prediction.
    """
    values = config['values']
    methods = config['methods']

    def row(
        method: str,
        statement: str,
        prediction: object,
    ) -> dict[str, Any]:
        """
        Describe a sequence pattern and its prediction.

        Parameters
        ----------
        method : str
            Operation selected by the caller.
        statement : str
            Native statement text.
        prediction : object
            Predicted continuation of the sequence.

        Returns
        -------
        dict
            Candidate description and next predicted value.
        """
        return dict(
            kind=method,
            name=name,
            statement=statement,
            english=f'{name} fits {statement} on the supplied terms.',
            status='SUPPORTED',
            support=len(values),
            observations=values,
            prediction=str(prediction),
            attempt='finite observations only',
        )

    if 'recurrence' in methods:
        if len(values) >= 3 and values[0]:
            ratio = Fraction(values[1], values[0])
            if all(b == a * ratio for a, b in pairwise(values)):
                yield row('recurrence', f'a(n) = {ratio} * a(n-1)', ratio * values[-1])
        if (
            len(values) >= 5
            and any(values[:2])
            and all(
                values[i] == values[i - 1] + values[i - 2]
                for i in range(2, len(values))
            )
        ):
            yield row('recurrence', 'a(n) = a(n-1) + a(n-2)', sum(values[-2:]))

    differences = values
    coefficients: list[int] = []
    while len(differences) >= 2 and len(coefficients) <= 6:
        coefficients.append(differences[0])
        if len(set(differences)) == 1:
            break
        differences = [b - a for a, b in pairwise(differences)]
    else:
        return

    degree = len(coefficients) - 1
    import sympy as sp

    n = sp.Symbol('n')
    poly = sp.factor(
        sum(
            sp.binomial(n - 1, i).expand(func=True) * c
            for i, c in enumerate(coefficients)
        ),
    )
    prediction = poly.subs(n, len(values) + 1)
    if 'differences' in methods:
        yield row('differences', f'Δ^{degree} a(n) = {coefficients[-1]}', prediction)
    if 'recurrence' in methods and degree:
        delta = sp.factor(poly - poly.subs(n, n - 1))
        yield row('recurrence', f'a(n) = a(n-1) + ({delta})', prediction)
    if 'polynomial' in methods:
        yield row('polynomial', f'a(n) = {poly}', prediction)


# !SECTION
