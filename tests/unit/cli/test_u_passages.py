"""
:mod:`tests.unit.cli.test_u_passages` module.

Reject two standard input operands.
"""

from typing import Self

import pytest

from modellang_core.cli.passages import command

# SECTION: TESTS


class TestPassages:
    """Check the equivalent command adapter."""

    def test_stdin(
        self: Self,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        """
        Reject two standard input operands.

        Parameters
        ----------
        capsys : pytest.CaptureFixture
            Capture both terminal streams.
        """
        with pytest.raises(SystemExit) as error:
            command(['equivalent', '-', '-'])
        assert error.value.code == 2
        streams = capsys.readouterr()
        assert 'only one file may be stdin' in streams.err
        assert not streams.out


# !SECTION
