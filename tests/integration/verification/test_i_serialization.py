"""
:mod:`tests.integration.verification.test_i_serialization` module.

Check generated artifacts against original and modified sources.
"""

import json
import subprocess
import sys
from pathlib import Path
from typing import Self

import pytest

from modellang_core import kernel
from tests import EXAMPLES
from tests.support.cli import cli_error, cli_output
from tests.support.workspace import WorkspaceSuite

# SECTION: CONSTANTS


PROOFS = EXAMPLES / 'proofs'
FILE = PROOFS / 'squares.model'


# !SECTION


# SECTION: TESTS


class TestProofFiles(WorkspaceSuite):
    """Verify generated evidence and detect stale source files."""

    def test_lock(self: Self) -> None:
        """Check the source lock against the proof."""
        dep = self.root / 'lib.model'
        library = 'ontology: Lib\nversion: 1\nclasses:\n  - Square'
        dep.write_text(library, encoding='utf8')
        path = self.root / 'app.model'
        path.write_text(
            'ontology: X\nversion: 1\nimports:\n  g: lib.model\ninstances:\n  S: g.Square',
        )
        cli_output('compile', path)
        assert json.loads(path.with_suffix('.modelir').read_bytes())['version'] == '1'
        args = ('verify', path.with_suffix('.modellock'), '--against', path)
        cli_output(*args)
        dep.write_text(library + '\n# changed', encoding='utf8')
        cli_error(*args)

    @pytest.mark.parametrize(
        ('example', 'count'),
        [
            (FILE, 1),
            (EXAMPLES / 'negation.model', 2),
            (EXAMPLES / 'logic/modus-tollens.model', 1),
            (EXAMPLES / 'logic/propositions.model', 5),
            (PROOFS / 'deductions.model', 4),
        ],
    )
    def test_standalone(
        self: Self,
        example: Path,
        count: int,
    ) -> None:
        """
        Replay generated claims independently and against the source.

        Parameters
        ----------
        example : Path
            Signed Horn or formula source.
        count : int
            Number of claims, excluding queries.
        """
        source = example.read_text(encoding='utf-8')
        path = self.root / 'sample.model'
        path.write_text(source, encoding='utf-8')
        cli_output('prove', path, '--certificate')
        proof = path.with_suffix('.modelproof')
        assert b'\r\n' not in proof.read_bytes()
        saved = example.with_suffix('.modelproof')
        if saved.is_file():
            assert json.loads(proof.read_bytes()) == json.loads(saved.read_bytes())
        command = [sys.executable, '-IS', kernel.__file__, str(proof)]
        assert subprocess.check_output(command, text=True).startswith(
            f'VERIFIED {count} claim(s)',
        )
        args = ('verify', proof, '--against', path)
        cli_output(*args)
        path.write_text(source + '# changed\n', encoding='utf-8')
        cli_error(*args)


# !SECTION
