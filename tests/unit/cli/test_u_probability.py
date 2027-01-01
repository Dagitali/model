"""
:mod:`tests.unit.cli.test_u_probability` module.

Check probability explain output.
"""

from typing import Self

import pytest

from modellang_core.cli.probability import command

# SECTION: TESTS


class TestProbability:
    """Check the probability command adapter."""

    def test_explain(
        self: Self,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        """
        Check probability explain output.

        Parameters
        ----------
        capsys : pytest.CaptureFixture
            Capture both terminal streams.
        """
        assert (
            command(
                [
                    'explain',
                    'examples/probability/manufacturing.model',
                    'posterior(Manufacturing)',
                    '--digits',
                    '6',
                ],
            )
            == 0
        )
        streams = capsys.readouterr()
        assert '19/68' in streams.out
        assert not streams.err


# !SECTION
