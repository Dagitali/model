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
            (2, ['¬isa', '?x', 'Shapes.Rectangle'], 'invalid conclusion'),
        ],
        ids=['rule', 'arity', 'forward', 'negative', 'boolean', 'conclusion', 'sign'],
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

    @pytest.mark.parametrize(
        'rule',
        [
            'modus_ponens',
            'and_intro',
            'resolution',
            'eq_trans',
            'eq_symm',
            'set_subset',
            'set_ext',
        ],
    )
    def test_altered_inference(
        self: Self,
        rule: str,
    ) -> None:
        """
        Reject a false premise citation even after replacing the checksum.

        Parameters
        ----------
        rule : str
            Inference whose first reference is replaced.
        """
        doc = json.loads((PROOFS / 'deductions.modelproof').read_text(encoding='utf8'))
        payload = doc['payload']
        step = next(
            step
            for claim in payload['claims']
            for step in claim['steps']
            if step[0] == rule
        )
        step[1][0] = 1 if step[1][0] == 0 else 0
        doc['sha256'] = digest(payload)
        path = self.root / 'altered.modelproof'
        path.write_text(json.dumps(doc), encoding='utf8')
        assert 'invalid inference' in cli_error('verify', path)
        result = subprocess.run(
            [sys.executable, '-IS', kernel.__file__, path],
            cwd=self.root,
            text=True,
            capture_output=True,
            check=False,
        )
        assert result.returncode == 1
        assert 'invalid inference' in result.stderr

    def test_deduction_example(self: Self) -> None:
        """Keep source, independent fixture, and selected rules in sync."""
        path = PROOFS / 'deductions.model'
        doc = certificate(checked(path.read_text(encoding='utf8'), path))
        assert doc == json.loads(
            path.with_suffix('.modelproof').read_text(encoding='utf8'),
        )
        assert doc['format'] == 'MODEL-Deduction/1'
        assert [claim['steps'][-1][0] for claim in doc['payload']['claims']] == [
            'and_intro',
            'resolution',
            'eq_trans',
            'set_ext',
        ]

    def test_incomplete_deduction(self: Self) -> None:
        """An open conclusion must not produce a partial certificate."""
        path = self.root / 'open.model'
        source = (EXAMPLES / 'logic/affirming-the-consequent.model').read_text(
            encoding='utf8',
        )
        path.write_text(
            source.replace('  converse:', '  given: Q\n  converse:'),
            encoding='utf8',
        )
        assert 'no portable deduction' in cli_error('prove', path, '--certificate')
        assert not path.with_suffix('.modelproof').exists()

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
        command = [sys.executable, '-IS', kernel.__file__, str(proof)]
        assert subprocess.check_output(command, text=True).startswith(
            f'VERIFIED {count} claim(s)',
        )
        args = ('verify', proof, '--against', path)
        cli_output(*args)
        path.write_text(source + '# changed\n', encoding='utf-8')
        cli_error(*args)


# !SECTION
