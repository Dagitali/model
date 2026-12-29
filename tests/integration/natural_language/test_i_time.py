"""
:mod:`tests.integration.natural_language.test_i_time` module.

Check the time adapter through public imports and CLI commands.
"""

from typing import Self

from modellang_core import compile_time, decode_time
from tests import EXAMPLES
from tests.support import checked_field
from tests.support.cli import cli_error, cli_output

# SECTION: TESTS


class TestTimeLanguage:
    """Preserve controlled wording and formal meaning across interfaces."""

    def test_cli(self: Self) -> None:
        """Run temporal commands."""
        out = cli_output(
            'understand',
            EXAMPLES / 'temporal' / 'alice.txt',
            '--name',
            'AliceHistory',
        )
        assert out == (EXAMPLES / 'temporal' / 'alice.model').read_text(encoding='utf8')
        cli_output('roundtrip', '-', source=out)

    def test_invalid_sentence(self: Self) -> None:
        """Preserve the sentence number through temporal CLI dispatch."""
        text = 'Alice was a teacher in 2020. Alice was a teacher in 2020-02-30.'
        error = cli_error('understand', '-', '--temporal', source=text)
        assert 'sentence 2: unsupported temporal statement' in error

    def test_roundtrip(self: Self) -> None:
        """Round-trip dated roles through controlled English."""
        for text in (
            'Alice was a student in 2020.',
            'Alice became a teacher in 2024.',
            'Alice was a student before becoming a teacher.',
            'Alice is currently a teacher.',
            'Alice was a teacher from 2020 until 2025.',
        ):
            s = checked_field(compile_time(text, today='2026-12-21'), 'model', str)
            assert compile_time(decode_time(s))['model'] == s
            if 'currently' in text:
                assert '2026-12-21' in s


# !SECTION
