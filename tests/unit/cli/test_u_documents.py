"""
:mod:`tests.unit.cli.test_u_documents` module.

Check document command output streams.
"""

from typing import Self
from unittest.mock import patch

import pytest

from modellang_core.cli.documents import command

# SECTION: TESTS


class TestDocumentCli:
    """Check document command output streams."""

    def test_build(
        self: Self,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        """
        Keep review warnings out of generated MODEL.

        Parameters
        ----------
        capsys : pytest.CaptureFixture
            Captured terminal output.
        """
        result = {'model': 'ontology: Sample\n', 'held': ['s0001']}
        with patch('modellang_core.cli.documents.build_document', return_value=result):
            assert command(['build', 'sample.txt']) == 0
        captured = capsys.readouterr()
        assert captured.out == result['model']
        assert captured.err == 'Held for review — s0001\n'


# !SECTION
