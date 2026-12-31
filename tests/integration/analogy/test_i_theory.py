"""
:mod:`tests.integration.analogy.test_i_theory` module.

Check first-order theory loading and consistency requirements.
"""

from typing import Self

import pytest

from modellang_core.analogy import (
    suggest_analogies,
    verify_analogy,
)
from tests.support.analogy import (
    ECOLOGY,
    EDUCATION,
    MAPPING,
    TARGET,
    AnalogySuite,
)
from tests.support.headers import compatibility_header

# SECTION: TESTS


class TestTheory(AnalogySuite):
    """Exercise structural mappings between theories."""

    def test_contradiction(self: Self) -> None:
        """Detect contradictory assumptions."""
        source = TARGET + 'axioms:\n  deny: ¬Student(Ada)\n'
        self.path.write_text(source, encoding='utf-8')
        with pytest.raises(ValueError, match='inconsistent premises'):
            verify_analogy(ECOLOGY, self.path, MAPPING)

    def test_first_order_requirement(self: Self) -> None:
        """Reject an endpoint without first-order formula support."""
        self.path.write_text(
            f'ontology: Simple\n{compatibility_header(3)}\nclasses:\n  - A\n',
            encoding='utf-8',
        )
        with pytest.raises(ValueError, match='requires a first-order ontology'):
            suggest_analogies(self.path, EDUCATION)

    def test_same_file(self: Self) -> None:
        """Check mappings within one file."""
        with pytest.raises(ValueError, match='independent ontology files'):
            suggest_analogies(ECOLOGY, ECOLOGY)


# !SECTION
