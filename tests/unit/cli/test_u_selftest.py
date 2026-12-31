"""
:mod:`tests.unit.cli.test_u_selftest` module.

Test structured failure reports from installation checks.
"""

import json
from collections.abc import Callable
from types import SimpleNamespace
from typing import Self
from unittest.mock import patch

import pytest

from modellang_core.cli import selftest
from modellang_core.science.si import Unit

# SECTION: TESTS


class TestInstallationChecks:
    """Exercise installation checks."""

    @pytest.mark.parametrize(
        ('target', 'responses', 'message'),
        [
            (
                'cli.selftest.check',
                [ImportError('missing dependency')],
                'missing dependency',
            ),
            (
                'reasoning.execution.execute',
                [SimpleNamespace(status='UNKNOWN')],
                'geometry import did not prove class inclusion',
            ),
            (
                'science.si.parse_unit',
                [Unit((1,)), Unit((0,))],
                'inconsistent installed SI definitions',
            ),
            ('v1.infer', [{'status': 'REFUTED'}], 'symbolic probability check failed'),
        ],
        ids=['dependency', 'geometry', 'dimensions', 'probability'],
    )
    def test_failed_check(
        self: Self,
        target: str,
        responses: list[object],
        message: str,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        """
        Report missing dependencies and failed checks as JSON on stderr.

        Parameters
        ----------
        target : str
            Component operation to replace.
        responses : list
            Results or exceptions in call order.
        message : str
            Diagnostic identifying the failed check.
        capsys : pytest.CaptureFixture[str]
            Captured command output and diagnostics.
        """
        command: Callable[[list[str]], int] = selftest.command
        with patch(f'modellang_core.{target}', side_effect=responses):
            assert command(['--json']) == 1
        output, error = capsys.readouterr()
        assert output == ''
        assert json.loads(error) == {'ok': False, 'error': message}


# !SECTION
