"""
:mod:`tests.integration.test_i_certificates` module.

Test proof certificates and source manifests.

Notes
-----
Replay witnesses independently and reject corrupted steps.
"""

import json
import subprocess
import sys
from pathlib import Path
from typing import Self

import pytest

from modellang_core import kernel
from modellang_core.certificates import checked
from modellang_core.kernel import digest, replay
from tests import EXAMPLES
from tests.support.cli import cli_error, cli_output
from tests.support.examples import certificate
from tests.support.headers import compatibility_header
from tests.support.workspace import WorkspaceSuite

# SECTION: CONSTANTS


PROOFS = EXAMPLES / 'proofs'
FILE = PROOFS / 'squares.model'
SRC = FILE.read_text(encoding='utf-8')
STRATEGIES = PROOFS / 'strategies.model'


# !SECTION


# SECTION: TESTS


class TestProof:
    """Exercise proof certificates and source manifests."""

    def test_direct_strategy(self: Self) -> None:
        """Check quantified lemmas and constant arithmetic conclusions."""
        source = """ontology: Logic
version: 1
classes:
  - A
lemmas:
  either: ∀ ?x. A(?x) ∨ ¬A(?x)
theorems:
  identity: ∀ ?x. A(?x) ⇒ A(?x)
  constant: ∀ ?n: Natural. 1 = 1
strategies:
  either: direct
  identity: direct
  constant: direct
"""
        report = cli_output('prove', '-', source=source)
        assert 'Take arbitrary ?x.' in report
        assert 'PROVED lemma Logic.either' in report
        assert 'PROVED theorem Logic.identity' in report
        assert 'PROVED theorem Logic.constant' in report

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
        """Restrict portable proofs to positive Horn goals."""
        source = STRATEGIES.read_text(encoding='utf-8').replace(
            'version: 1',
            compatibility_header(10),
        )
        error = cli_error('export', '-', '--format', 'lean', source=source)
        assert 'positive Horn goals only' in error

    def test_foundations(self: Self) -> None:
        """Check the foundational proof cases."""
        out = cli_output('prove', PROOFS / 'foundations.model')
        assert out.count('PROVED theorem') == 15

    def test_invalid_envelopes(self: Self) -> None:
        """Reject empty, malformed, and incomplete certificates."""
        assert 'Expecting value' in cli_error('verify', '-', source='')
        for invalid in ('null', '[]', '{"format":"MODEL-Horn/1"}'):
            assert 'malformed certificate' in cli_error('verify', '-', source=invalid)

    def test_methods(self: Self) -> None:
        """Check evidence for the supported methods."""
        out = cli_output('prove', STRATEGIES)
        assert out.count('PROVED theorem') == 7
        for method in ('cases', 'structural_induction'):
            src = f'ontology: Bad\nversion: 1\ntheorems:\n  bad: ∀ ?x: Natural. ?x = 0\nstrategies:\n  bad: {method}'
            result = cli_output('prove', '-', source=src, expected=1)
            assert 'REFUTED theorem Bad.bad' in result

    def test_script(self: Self) -> None:
        """Replay an explicit proof script."""
        cli_output('prove', FILE)

    def test_shared_variable(self: Self) -> None:
        """Preserve shared variable bindings."""
        src = """ontology: Chain
rules:
  step: ?x link ?y ∧ ?y link ?z ⇒ ?x link ?z
facts:
  - A link B
  - B link C
  - D link E
proofs:
  - A link C"""
        doc = certificate(checked(src, None))
        doc['payload']['claims'][0]['steps'][0][1][1] = 2
        doc['sha256'] = digest(doc['payload'])
        with pytest.raises(ValueError, match='inconsistent'):
            replay(doc)

    @pytest.mark.parametrize(
        ('original', 'replacement', 'diagnostic'),
        [
            ('      - qed', '', 'expected apply steps followed by qed'),
            (
                'apply: square_is_rectangle',
                'apply: rectangle_is_quadrilateral',
                'requires one new conclusion',
            ),
            ('      - apply: rectangle_is_quadrilateral', '', 'qed does not establish'),
            ('apply: square_is_rectangle', 'apply: absent', 'unknown proof rule'),
            ('version: 1', compatibility_header(9), 'expected given and prove'),
        ],
        ids=['missing-qed', 'wrong-order', 'missing-step', 'unknown-rule', 'header'],
    )
    def test_invalid_script(
        self: Self,
        original: str,
        replacement: str,
        diagnostic: str,
    ) -> None:
        """
        Reject an invalid proof script for the expected reason.

        Parameters
        ----------
        original, replacement : str
            Script fragment and its invalid substitute.
        diagnostic : str
            Expected rejection message.
        """
        assert original in SRC
        error = cli_error('prove', '-', source=SRC.replace(original, replacement))
        assert diagnostic in error


class TestStepReplay:
    """Check mutations independently against a fresh valid certificate."""

    @pytest.fixture(autouse=True)
    def prepare_certificate(self: Self) -> None:
        """Generate a valid proof before each corruption attempt."""
        self.document = certificate(checked(SRC, None))

    @pytest.mark.parametrize(
        ('field', 'value', 'diagnostic'),
        [
            (0, 'missing', 'unknown rule'),
            (1, [], 'wrong premise count'),
            (1, [1], 'forward or invalid reference'),
            (1, [-1], 'forward or invalid reference'),
            (1, [False], 'forward or invalid reference'),
            (2, ['isa', '?x', 'Shapes.Quadrilateral'], 'invalid conclusion'),
        ],
        ids=['rule', 'arity', 'forward', 'negative', 'boolean', 'conclusion'],
    )
    def test_invalid_step(
        self: Self,
        field: int,
        value: object,
        diagnostic: str,
    ) -> None:
        """
        Reject a corrupted proof step even with a matching checksum.

        Parameters
        ----------
        field, value : int, object
            Step position and replacement value.
        diagnostic : str
            Expected replay failure.
        """
        doc = self.document
        payload = doc['payload']
        payload['claims'][0]['steps'][0][field] = value
        doc['sha256'] = digest(payload)
        with pytest.raises(ValueError, match=diagnostic):
            replay(doc)

    def test_truncated_proof(self: Self) -> None:
        """Check integrity before checking whether the goal was derived."""
        doc = self.document
        doc['payload']['claims'][0]['steps'].pop()
        with pytest.raises(ValueError, match='checksum'):
            replay(doc)
        doc['sha256'] = digest(doc['payload'])
        with pytest.raises(ValueError, match='goal was not derived'):
            replay(doc)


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
        ('relative', 'count'),
        [
            ('construct/geometry.modelproof', 2),
            ('interop/geometry.modelproof', 2),
            ('proofs/squares.modelproof', 1),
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

    def test_standalone(self: Self) -> None:
        """Verify a proof with the standalone kernel."""
        path = self.root / 'sample.model'
        path.write_text(SRC, encoding='utf-8')
        cli_output('prove', path, '--certificate')
        proof = path.with_suffix('.modelproof')
        assert b'\r\n' not in proof.read_bytes()
        command = [sys.executable, '-IS', kernel.__file__, str(proof)]
        assert subprocess.check_output(command, text=True).startswith(
            'VERIFIED 1 claim',
        )
        args = ('verify', proof, '--against', path)
        cli_output(*args)
        path.write_text(SRC + '# changed\n', encoding='utf-8')
        cli_error(*args)


# !SECTION
