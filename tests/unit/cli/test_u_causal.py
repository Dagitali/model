"""
:mod:`tests.unit.cli.test_u_causal` module.

Forward graph and expression terms to causal evaluation.
"""

from typing import Self
from unittest.mock import patch

from modellang_core.cli.causal import command

# SECTION: TESTS


class TestCausal:
    """Forward graph and expression terms to causal evaluation."""

    def test_effect(self: Self) -> None:
        """Keep graph selection separate from the intervention expression."""
        with (
            patch('modellang_core.language.validation.checked_file') as read,
            patch(
                'modellang_core.cli.causal.engine.describe',
                return_value='1/5',
            ) as show,
        ):
            assert (
                command(['effect', 'shop.model', 'Shop', 'Promotion', 'on', 'Sale'])
                == 0
            )
            show.assert_called_once_with(
                read.return_value,
                ['effect', 'Shop', 'Promotion', 'on', 'Sale'],
            )


# !SECTION
