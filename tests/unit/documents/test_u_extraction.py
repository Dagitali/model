"""
:mod:`tests.unit.documents.test_u_extraction` module.

Check sentence coordinates.
"""

from typing import Self

from modellang_core.documents.extraction import sentences

# SECTION: TESTS


class TestExtraction:
    """Check sentence coordinates."""

    def test_offsets(self: Self) -> None:
        """Count Unicode characters and both characters of each CRLF."""
        text = '# Café\r\n\r\nAlice is a teacher. Bob is a student.'
        assert list(sentences(text, 'md')) == [
            dict(
                paragraph=1,
                heading='Café',
                start=10,
                end=29,
                quote='Alice is a teacher.',
            ),
            dict(
                paragraph=1,
                heading='Café',
                start=30,
                end=47,
                quote='Bob is a student.',
            ),
        ]


# !SECTION
