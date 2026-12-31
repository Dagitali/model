"""
:mod:`tests.integration.analogy.test_i_transfer` module.

Check analogy transfer behavior across theories.
"""

from typing import Self

import pytest

from modellang_core.analogy import (
    transfer_analogy,
    verify_analogy,
)
from modellang_core.analogy.mapping import plan_text
from modellang_core.analogy.verification import read_plan
from tests.support import checked_field
from tests.support.analogy import (
    ANALOGY_DIR,
    IDENTITY,
    PLAN,
    AnalogySuite,
)
from tests.support.cli import cli_output, invoke_json

# SECTION: TESTS


class TestTransfer(AnalogySuite):
    """Exercise structural mappings between theories."""

    def test_boolean_transfer(self: Self) -> None:
        """Recheck XOR and Boolean literals after exporting a renamed claim."""
        a, b = self.pair('theorems:\n  flip: ∀ ?x. (A(?x) ⊕ true) ⇔ (¬A(?x) ∨ false)\n')
        mapping = {'A': 'B', 'B': 'A'}
        plan = plan_text(a, b, mapping, self.path)
        self.path.write_text(plan, encoding='utf-8')
        text = transfer_analogy(self.path)
        assert 'domain.B(?x) ⊕ true' in text
        assert '¬domain.B(?x) ∨ false' in text

    def test_boolean_transfer_blocked(self: Self) -> None:
        """Keep a refuted exclusive disjunction out of the export."""
        pair = self.pair('theorems:\n  wrong: ∀ ?x. A(?x) ⊕ A(?x)\n')
        report = verify_analogy(*pair, IDENTITY)
        assert report['status'] == 'BLOCKED'
        (claim,) = checked_field(report, 'transfers', list)
        assert claim['target_check']['status'] == 'REFUTED'

    def test_missing(self: Self) -> None:
        """Handle missing mapping entries."""
        partial = ANALOGY_DIR / 'partial.model'
        r, _ = read_plan(partial)
        args = ('analogy', 'verify', partial, '--json')
        assert invoke_json(dict, *args, expected=1) == r
        assert r['mapping_status'] == 'UNVERIFIED'
        assert [
            t['target_check']['status'] for t in checked_field(r, 'transfers', list)
        ] == ['UNKNOWN'] * 2
        with pytest.raises(ValueError, match='transfer blocked'):
            transfer_analogy(partial)

    def test_overlay(self: Self) -> None:
        """Compare the transfer overlay with the example."""
        assert (
            cli_output('analogy', 'transfer', PLAN)
            == transfer_analogy(PLAN)
            == (ANALOGY_DIR / 'translated.model').read_text(encoding='utf-8')
        )


# !SECTION
