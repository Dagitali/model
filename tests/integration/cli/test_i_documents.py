"""
:mod:`tests.integration.cli.test_i_documents` module.

Verify document commands against the Python API and saved files.
"""

import json
from typing import Self

from modellang_core import (
    review_document,
    trace_document,
)
from tests.support.cli import invoke
from tests.support.documents import (
    DOCUMENTS,
    GEOMETRY,
    DocumentSuite,
)

# SECTION: TESTS


class TestDocumentCli(DocumentSuite):
    """Exercise review, build, and trace commands."""

    def test_cli(self: Self) -> None:
        """Keep strict failures and repeated exports from modifying files."""
        out = self.root / 'example.model'
        args = ('document', 'build', GEOMETRY, '-o', out)
        code, output, error = invoke(*args, '--strict')
        assert (code, output) == (1, '')
        assert 'unresolved sentences: s0009, s0010' in error
        assert not out.exists()
        code, output, warning = invoke(*args)
        assert (code, output) == (0, '')
        assert 'Held for review' in warning
        original = out.read_bytes()
        code, output, error = invoke(*args)
        assert (code, output) == (1, '')
        assert out.name in error
        assert out.read_bytes() == original

    def test_cli_review_and_trace(self: Self) -> None:
        """Verify the reviewed CLI export against its original document."""
        code, report, error = invoke('document', 'review', GEOMETRY)
        assert (code, error) == (0, '')
        assert json.loads(report) == review_document(GEOMETRY)
        out = self.root / 'reviewed.model'
        assert invoke(
            'document',
            'build',
            GEOMETRY,
            '--review',
            DOCUMENTS / 'geometry.decisions.json',
            '--strict',
            '-o',
            out,
        ) == (0, '', '')
        code, trace, error = invoke('document', 'trace', out, '--against', GEOMETRY)
        assert (code, error) == (0, '')
        assert json.loads(trace) == {
            **trace_document(out.read_text(encoding='utf8')),
            'verified': True,
        }


# !SECTION
