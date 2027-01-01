"""
:mod:`tests.unit.presentation.test_u_analogy` module.

Check analogy report ordering and transfer decisions.
"""

from typing import Self

import pytest

from modellang_core.presentation.analogy import display_analogy

# SECTION: TESTS


class TestAnalogy:
    """Check mapping evidence and blocked transfers."""

    def test_report(
        self: Self,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        """
        Print obligations before transfer decisions and their reasons.

        Parameters
        ----------
        capsys : pytest.CaptureFixture
            Captured terminal streams.
        """
        display_analogy(
            {
                'mapping_status': 'VERIFIED',
                'source': {'namespace': 'A'},
                'target': {'namespace': 'B'},
                'obligations': [
                    {'status': 'PROVED', 'kind': 'rule', 'translated': 'P'},
                ],
                'transfers': [
                    {
                        'status': 'BLOCKED',
                        'name': 'claim',
                        'translated': 'Q',
                        'reasons': ['missing premise', 'unknown goal'],
                    },
                ],
            },
        )
        assert capsys.readouterr().out == (
            'VERIFIED mapping A → B\n  PROVED rule P\nBLOCKED claim Q\n'
            '  missing premise, unknown goal\n'
        )


# !SECTION
