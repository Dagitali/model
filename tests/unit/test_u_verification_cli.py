"""
:mod:`tests.unit.test_u_verification_cli` module.

Check proof verification contracts.
"""

from argparse import Namespace
from typing import Self

import pytest

from modellang_core.verification_cli import dispatch

# SECTION: TESTS


class TestVerificationCLI:
    """Check dispatch before opening a source program."""

    def test_lock_requires_source(self: Self) -> None:
        """A module lock cannot verify its own source."""
        args = Namespace(action='verify', against=None)
        with pytest.raises(ValueError, match='lock requires matching --against source'):
            dispatch(args, '{"format":"MODEL-lock/1"}', None)


# !SECTION
