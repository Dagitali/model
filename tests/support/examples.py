"""
:mod:`tests.support.examples` module.

Share checked examples and derived facts across integration tests.
"""

from pathlib import Path
from typing import Any, ClassVar, Self

import pytest

from modellang_core import parse
from modellang_core.certificates import checked
from modellang_core.logic import Program, Proof, close

# SECTION: CLASSES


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


# !SECTION
