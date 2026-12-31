"""
:mod:`tests.integration.analogy.test_i_mapping` module.

Check analogy mapping behavior across theories.
"""

from typing import Self

import pytest

from modellang_core.analogy import verify_analogy
from modellang_core.analogy.verification import read_plan
from tests.support.analogy import (
    ECOLOGY,
    EDUCATION,
    IDENTITY,
    MAPPING,
    PLAN_TEXT,
    AnalogySuite,
)

# SECTION: TESTS


class TestMapping(AnalogySuite):
    """Exercise structural mappings between theories."""

    def test_attribute(self: Self) -> None:
        """Map attributes between theories."""
        sig = 'attributes:\n  size:\n    domain: A\n    range: PositiveInteger\n'
        a, b = self.pair(sig, sig.replace('PositiveInteger', 'Boolean'))
        with pytest.raises(ValueError, match='incompatible attribute types'):
            verify_analogy(a, b, IDENTITY | {'size': 'size'})

    def test_bad_mapping(self: Self) -> None:
        """Reject incompatible mappings."""
        for mapping, reason in [
            (MAPPING | {'Tree': 'School'}, 'injective'),
            (MAPPING | {'Tree': 'Ada'}, 'injective'),
            (MAPPING | {'Tree': 'Ada', 'Oak': 'Graduate'}, 'incompatible symbol kinds'),
            (MAPPING | {'Tree': 'Missing'}, 'unknown symbol Education.Missing'),
            (MAPPING | {'X': 'School'}, 'unknown symbol Ecology.X'),
            ({}, 'unmapped symbols'),
        ]:
            with self.subtests.test(mapping=mapping):
                with pytest.raises(ValueError) as error:
                    verify_analogy(ECOLOGY, EDUCATION, mapping)
                assert reason in str(error.value)

    def test_escape(self: Self) -> None:
        """Check path and identifier boundaries."""
        (self.root / ECOLOGY.name).symlink_to(ECOLOGY)
        self.path.write_text(PLAN_TEXT, encoding='utf-8')
        with pytest.raises(ValueError, match='inside the plan directory'):
            read_plan(self.path)


# !SECTION
