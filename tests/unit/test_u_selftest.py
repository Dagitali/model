"""
:mod:`tests.unit.test_u_selftest` module.

Test structured failure reports from installation checks.
"""

import json
from typing import Self
from unittest.mock import patch

import pytest

from modellang_core.selftest import command

# SECTION: TESTS


class TestInstallationChecks:
    """Exercise installation checks."""

    def test_failed_dependency(
        self: Self,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        """
        Report a failed dependency as a structured error on stderr.

        Parameters
        ----------
        capsys : pytest.CaptureFixture[str]
            Captured command output and diagnostics.
        """
        with patch(
            'modellang_core.selftest.check',
            side_effect=ImportError('missing dependency'),
        ):
            assert command(['--json']) == 1
        output, error = capsys.readouterr()
        assert output == ''
        assert json.loads(error) == {'ok': False, 'error': 'missing dependency'}


# !SECTION
