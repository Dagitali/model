"""
:mod:`tests.unit.cli.test_u_registry` module.

Check which adapters receive their original verb.
"""

from typing import Self
from unittest.mock import patch

import pytest

from modellang_core.cli.registry import dispatch

# SECTION: TESTS


class TestRegistry:
    """Check which adapters receive their original verb."""

    @pytest.mark.parametrize(
        'verb',
        ['understand', 'equivalent', 'discover', 'conjecture', 'refute', 'infer'],
    )
    def test_forwarding(
        self: Self,
        verb: str,
    ) -> None:
        """
        Keep flags and argument order when handing off to an adapter.

        Parameters
        ----------
        verb : str
            Shared or single-command handler to exercise.
        """
        args = [verb, '--json', '--', '-']
        with patch('modellang_core.cli.registry.command_module') as load:
            handler = load.return_value.command
            handler.return_value = 2
            assert dispatch(args) == 2
            load.assert_called_once_with(verb)
            handler.assert_called_once_with(args[1:] if verb == 'infer' else args)


# !SECTION
