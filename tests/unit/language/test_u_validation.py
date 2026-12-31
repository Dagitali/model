"""
:mod:`tests.unit.language.test_u_validation` module.

Check proof evidence, solver selection, and source preservation.
"""

from typing import Self
from unittest.mock import patch

import pytest

from modellang_core import verification_cli
from modellang_core.language.syntax import Facts, parse
from modellang_core.language.validation import checked, validate_theory

# SECTION: TESTS


class TestValidation:
    """Exercise the shared validation path for native and legacy sources."""

    def test_checked_source(self: Self) -> None:
        """Preserve source text for manifest hashing through both imports."""
        source = 'ontology: Demo\nversion: 1\n# Keep this comment.\n'
        assert verification_cli.checked is checked
        _, facts, _, _ = checked(source, None)
        assert isinstance(facts, Facts)
        assert facts.original == source

    def test_inconclusive(self: Self) -> None:
        """Propagate solver uncertainty before clients can use the theory."""
        with (
            patch(
                'modellang_core.language.validation.Prover.consistent',
                side_effect=ValueError('premise consistency inconclusive: timeout'),
            ),
            pytest.raises(ValueError, match='inconclusive: timeout'),
        ):
            checked('ontology: Demo\nversion: 1\n', None)

    def test_legacy_closure(self: Self) -> None:
        """Index inferred facts and preserve the proof without starting Z3."""
        _, facts, rules, _ = parse(
            'ontology Tiny.\nversion: 1\nA is a Square.\n'
            'rule shape: if ?x is a Square then ?x is a Shape.\n',
        )
        proof, index, prover = validate_theory(facts, rules)
        assert prover is None
        result = ('isa', 'A', 'Shape')
        assert result in index['isa']
        assert proof[result] == ('shape', (('isa', 'A', 'Square'),))


# !SECTION
