"""
:mod:`tests.support.examples` module.

Share checked examples and derived facts across integration tests.
"""

from collections.abc import Callable, Hashable, Iterator, Sequence
from functools import partial
from itertools import combinations, product
from pathlib import Path
from typing import Any, ClassVar, Protocol, Self

import pytest

from modellang_core import certificates, parse
from modellang_core.certificates import checked
from modellang_core.contracts import Evaluation
from modellang_core.logic import Program, Proof, close
from modellang_core.probability import engine

# SECTION: CONSTANTS


certificate: Callable[[Program], dict[str, Any]] = certificates.certificate


# !SECTION


# SECTION: CLASSES


class ProbabilityCalculator(Protocol):
    """Share the calculator interface for probability and entropy tests."""

    data: dict[str, object]
    trace: list[dict[str, Any]]

    @property
    def result(self: Self) -> Callable[[str, bool], Evaluation]:
        """Compute an expression or check a claim with its trace."""
        ...

    @property
    def value(self: Self) -> Callable[[str], Any]:
        """Evaluate a fraction or symbolic expression."""
        ...


class InvalidDeclarationSuite:
    """Check targeted edits to a valid example against expected diagnostics."""

    cases = partial(pytest.mark.parametrize, ('original', 'replacement', 'diagnostic'))
    example: ClassVar[tuple[str, Path | None]]

    validate: Callable[[str, Path | None], Program] = staticmethod(checked)

    def test_invalid_declaration(
        self: Self,
        original: str,
        replacement: str,
        diagnostic: str,
    ) -> None:
        """
        Reject the edited declaration for the intended reason.

        Parameters
        ----------
        original, replacement : str
            Source fragment and its invalid replacement.
        diagnostic : str
            Expected text in the validation error.
        """
        source, path = self.example
        edited = source.replace(original, replacement)
        assert edited != source, (
            f'No change for {original!r} in {path or 'inline source'}'
        )
        with pytest.raises(ValueError) as error:
            self.validate(edited, path)
        assert diagnostic in str(error.value)


class InvalidParseSuite(InvalidDeclarationSuite):
    """Reject invalid declarations during parsing, before proof validation."""

    validate = staticmethod(parse)


class ExampleSuite:
    """Check a suite's source and derive its proof once per test class."""

    example: ClassVar[tuple[str, Path]]
    program: ClassVar[Program]
    proof: ClassVar[Proof]

    @pytest.fixture(scope='class', autouse=True)
    @classmethod
    def prepare_example(cls: type[Self]) -> None:
        """Resolve imports relative to source and share read-only facts."""
        cls.program = checked(*cls.example)
        cls.proof = close(*cls.program[1:3])[0]


# !SECTION


# SECTION: FUNCTIONS


def modal_frame(src: str) -> dict[str, Any]:
    """
    Extract the compiled frame from a modal example.

    Parameters
    ----------
    src : str
        Source text to interpret.

    Returns
    -------
    dict
        Worlds, agents and relations for the active namespace.
    """
    name, facts, _, _ = parse(src)
    assert hasattr(facts, 'schema')
    result = facts.schema['modal'][name]
    assert isinstance(result, dict)
    return result


def modal_results(source: str) -> list[dict[str, Any]]:
    """
    Read modal verdicts attached to compiled facts.

    Parameters
    ----------
    source : str
        Native source with modal claims.

    Returns
    -------
    list
        Verdicts in declaration order.
    """
    facts = parse(source)[1]
    assert hasattr(facts, 'modal_results')
    results = facts.modal_results
    assert isinstance(results, list)
    return results


def probability_engine(source: str) -> ProbabilityCalculator:
    """
    Select the probability engine for the compiled schema.

    Parameters
    ----------
    source : str
        Source text to interpret.

    Returns
    -------
    ProbabilityCalculator
        Calculator bound to the example schema.
    """
    name, facts, _, _ = parse(source)
    assert hasattr(facts, 'schema')
    return engine(facts.schema, name)


def relations[T: Hashable](
    worlds: Sequence[T],
) -> Iterator[tuple[dict[T, list[T]], bool, bool]]:
    """
    Enumerate every accessibility relation on a finite set of worlds.

    Parameters
    ----------
    worlds : sequence
        Distinct world identifiers in deterministic order.

    Yields
    ------
    tuple
        Successor lists, seriality and transitivity of each relation.
    """
    subsets = [row for n in range(len(worlds) + 1) for row in combinations(worlds, n)]
    for rows in product(subsets, repeat=len(worlds)):
        edges = {w: list(row) for w, row in zip(worlds, rows, strict=True)}
        transitive = all(set(edges[b]) <= set(row) for row in rows for b in row)
        yield edges, all(rows), transitive


# !SECTION
