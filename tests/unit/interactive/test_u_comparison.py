"""
:mod:`tests.unit.interactive.test_u_comparison` module.

Distinguish changes in entailment from edits to goals or individual proofs.
"""

from typing import Self
from unittest.mock import patch

import pytest

from modellang_core.interactive.comparison import compare_versions
from modellang_core.language.validation import prepare

# SECTION: CONSTANTS


SOURCE = """ontology: Birds
version: 1
classes:
  - Bird
  - Animal
  - Mammal
instances:
  Pip: Bird
rules:
  living: ?x is_a Bird ⇒ ?x is_a Animal
theorems:
  claim: Animal(Pip)
"""


# !SECTION


# SECTION: TESTS


class TestComparison:
    """Check proof stability and uncertainty across independent theories."""

    def test_alternative(self: Self) -> None:
        """Keep a conclusion supported through an independent axiom."""
        other = SOURCE.replace('rules:', 'axioms:').replace(
            '?x is_a Bird ⇒ ?x is_a Animal',
            '∀ ?x. Bird(?x) ⇒ Animal(?x)',
        )
        report = compare_versions(prepare(SOURCE, None), prepare(other, None))
        assert not report['changes']
        assert not report['after']['emptyClasses']
        assert not report['before']['redundantRules']

    def test_inconclusive(self: Self) -> None:
        """Keep a timeout distinct from missing support and refutation."""
        snapshot = prepare(SOURCE, None)
        with patch(
            'modellang_core.interactive.comparison.check_claim',
            side_effect=[('PROVED', []), ('INCONCLUSIVE', ['timeout'])],
        ):
            (change,) = compare_versions(snapshot, snapshot)['changes']
        assert change['after'] == 'INCONCLUSIVE'
        assert not change['lostSupport']
        assert not change['missingPremises']
        assert not change['currentEvidence']
        assert change['diagnostics'] == ['timeout']

    def test_moved_fact(self: Self) -> None:
        """A line-number change does not remove a supporting fact."""
        other = SOURCE.replace('instances:', '\ninstances:').replace(
            'Bird ⇒ ?x',
            'Mammal ⇒ ?x',
        )
        report = compare_versions(prepare(SOURCE, None), prepare(other, None))
        assert report['changes']
        for change in report['changes']:
            assert change['missingPremises'] == ['rule Birds.living']

    def test_namespaces(self: Self) -> None:
        """Reject unrelated entry namespaces."""
        with pytest.raises(ValueError, match='same entry namespace'):
            compare_versions(
                prepare(SOURCE, None),
                prepare(SOURCE.replace('Birds', 'Fish'), None),
            )

    def test_refutation(self: Self) -> None:
        """Require explicit support for the opposite conclusion."""
        other = SOURCE.replace('rules:', 'axioms:').replace(
            '?x is_a Bird ⇒ ?x is_a Animal',
            '¬Animal(Pip)',
        )
        report = compare_versions(prepare(SOURCE, None), prepare(other, None))
        assert all(
            row['after'] == 'REFUTED' and row['lostSupport']
            for row in report['changes']
        )
        assert len(report['changes']) == 2

    def test_revision(self: Self) -> None:
        """A changed claim with the same name is a different statement."""
        other = SOURCE.replace('claim: Animal', 'claim: Mammal')
        (change,) = compare_versions(prepare(SOURCE, None), prepare(other, None))[
            'changes'
        ]
        assert change['revised']
        assert not change['lostSupport']


# !SECTION
