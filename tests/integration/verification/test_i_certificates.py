"""
:mod:`tests.integration.verification.test_i_certificates` module.

Check proof commands and replay saved envelopes in isolation.
"""

import subprocess
import sys
from pathlib import Path
from typing import Self

import pytest

from modellang_core import kernel
from tests import EXAMPLES
from tests.support.cli import cli_error, cli_output
from tests.support.headers import compatibility_header
from tests.support.workspace import WorkspaceSuite

# SECTION: CONSTANTS


PROOFS = EXAMPLES / 'proofs'
FILE = PROOFS / 'squares.model'
STRATEGIES = PROOFS / 'strategies.model'


# !SECTION


# SECTION: TESTS


class TestProof:
    """Exercise proof certificates and source manifests."""

    def test_equivalent_tokens(self: Self) -> None:
        """Compare equivalent token spellings."""
        src = 'ontology: X\nversion: 1\ntheorems:\n  a: '
        for expr, sym in [
            ('2 divides 6', '2 ∣ 6'),
            ('true equivalent false', 'true ≡ false'),
            ('2 element_of {2}', '2 ∈ {2}'),
            ('{1} subset_of {1,2}', '{1} ⊆ {1,2}'),
            ('{1} intersection {2} = {}', '{1} ∩ {2} = {}'),
        ]:
            expected = cli_output('ir', '-', source=src + expr)
            assert cli_output('ir', '-', source=src + sym) == expected

    def test_explain(self: Self) -> None:
        """Render a readable proof explanation."""
        assert 'Every square is a rectangle' in cli_output('explain', FILE)
        formal = cli_output('explain', FILE, '--level', 'formal')
        assert 'Shapes.Rectangle(?x)' in formal
        assert r'\end{document}' in cli_output('explain', FILE, '--format', 'latex')

    def test_export_limit(self: Self) -> None:
        """Keep legacy Lean export restricted to signed Horn goals."""
        source = STRATEGIES.read_text(encoding='utf-8').replace(
            'version: 1',
            compatibility_header(10),
        )
        error = cli_error('export', '-', '--format', 'lean', source=source)
        assert 'signed Horn goals only' in error

    def test_invalid_envelopes(self: Self) -> None:
        """Reject empty, malformed, and incomplete certificates."""
        assert 'Expecting value' in cli_error('verify', '-', source='')
        for invalid in ('null', '[]', '{"format":"MODEL-Horn/1"}'):
            assert 'malformed certificate' in cli_error('verify', '-', source=invalid)


class TestProofFiles(WorkspaceSuite):
    """Verify generated evidence and detect stale source files."""

    @pytest.mark.parametrize(
        ('relative', 'count'),
        [
            ('construct/geometry.modelproof', 2),
            ('interop/geometry.modelproof', 2),
            ('proofs/squares.modelproof', 1),
            ('proofs/deductions.modelproof', 4),
        ],
    )
    def test_saved_certificate(
        self: Self,
        relative: str,
        count: int,
    ) -> None:
        """
        Replay checked-in artifacts with only the standalone Python file.

        Parameters
        ----------
        relative : str
            Certificate path under examples.
        count : int
            Expected number of independently verified claims.
        """
        verifier = self.root / 'kernel.py'
        verifier.write_bytes(Path(kernel.__file__).read_bytes())
        output = subprocess.check_output(
            [sys.executable, '-IS', verifier, EXAMPLES / relative],
            cwd=self.root,
            text=True,
        )
        assert output.strip() == f'VERIFIED {count} claim(s) under embedded premises'


# !SECTION
