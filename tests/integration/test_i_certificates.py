"""
:mod:`tests.integration.test_i_certificates` module.

Test proof certificates and source manifests.

Notes
-----
Replay witnesses independently and reject corrupted steps.
"""

import copy
import json
import shutil
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Self

import pytest

from modellang_core.certificates import certificate, checked
from modellang_core.kernel import digest, replay
from tests.support.cli import invoke
from tests.support.headers import compatibility_header

# SECTION: CONSTANTS


FILE = 'examples/proofs/squares.model'
SRC = Path(FILE).read_text()


# !SECTION


# SECTION: TESTS


class TestProof:
    """Exercise proof certificates and source manifests."""

    def test_script(self: Self) -> None:
        """Replay an explicit proof script."""
        assert invoke('prove', FILE)[0] == 0
        for s in [
            SRC.replace('      - qed', ''),
            SRC.replace(
                'apply: square_is_rectangle',
                'apply: rectangle_is_quadrilateral',
            ),
            SRC.replace('      - apply: rectangle_is_quadrilateral', ''),
            SRC.replace('apply: square_is_rectangle', 'apply: absent'),
            SRC.replace('version: 1', compatibility_header(9)),
        ]:
            assert invoke('prove', '-', source=s)[0] == 2

    def test_standalone(self: Self) -> None:
        """Verify a proof with the standalone kernel."""
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / 'sample.model'
            path.write_text(SRC)
            assert invoke('prove', str(path), '--certificate')[0] == 0
            proof = str(path.with_suffix('.modelproof'))
            assert b'\r\n' not in Path(proof).read_bytes()
            command = [sys.executable, '-IS', 'modellang_core/kernel.py', proof]
            assert 'VERIFIED' in subprocess.check_output(command, text=True)
            assert invoke('verify', proof, '--against', str(path))[0] == 0
            path.write_text(SRC + '# changed\n')
            assert invoke('verify', proof, '--against', str(path))[0] == 2

    def test_negative_replay(self: Self) -> None:
        """Reject a corrupted replay."""
        good = certificate(checked(SRC, None))
        for key, val in [
            (0, 'missing'),
            (1, [1]),
            (1, [-1]),
            (1, [False]),
            (2, ['isa', '?x', 'Shapes.Quadrilateral']),
        ]:
            doc = copy.deepcopy(good)
            doc['payload']['claims'][0]['steps'][0][key] = val
            doc['sha256'] = digest(doc['payload'])
            with pytest.raises(ValueError):
                replay(doc)
        good['payload']['claims'][0]['steps'].pop()
        with pytest.raises(ValueError, match='checksum'):
            replay(good)
        good['sha256'] = digest(good['payload'])
        with pytest.raises(ValueError, match='goal'):
            replay(good)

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

    def test_lock(self: Self) -> None:
        """Check the source lock against the proof."""
        with TemporaryDirectory() as tmp:
            dep = Path(tmp) / 'lib.model'
            dep.write_text('ontology: Lib\nversion: 1\nclasses:\n  - Square')
            path = Path(tmp) / 'app.model'
            path.write_text(
                'ontology: X\nversion: 1\nimports:\n  g: lib.model\ninstances:\n  S: g.Square',
            )
            assert invoke('compile', str(path))[0] == 0
            assert (
                json.loads(path.with_suffix('.modelir').read_text())['version'] == '1'
            )
            args = (
                'verify',
                str(path.with_suffix('.modellock')),
                '--against',
                str(path),
            )
            assert invoke(*args)[0] == 0
            dep.write_text(dep.read_text() + '\n# changed')
            assert invoke(*args)[0] == 2

    def test_lean(self: Self) -> None:
        """Inspect generated Lean evidence."""
        for f in (FILE, 'examples/interop/geometry.model', 'examples/geometry.model'):
            code, out, err = invoke('export', f, '--format', 'lean')
            assert code == 0, err
            assert 'exact h' in out
            assert 'sorry' not in out

    @pytest.mark.skipif(not shutil.which('lean'), reason='optional Lean toolchain')
    def test_compile_lean(self: Self) -> None:
        """Compile the generated Lean proof."""
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / 'Proof.lean'
            for f in (
                FILE,
                'examples/interop/geometry.model',
                'examples/geometry.model',
            ):
                path.write_text(invoke('export', f, '--format', 'lean')[1])
                subprocess.run(
                    ['lean', str(path)],
                    check=True,
                    capture_output=True,
                    timeout=45,
                )

    def test_explain(self: Self) -> None:
        """Render a readable proof explanation."""
        assert 'Every square is a rectangle' in invoke('explain', FILE)[1]
        assert 'Shapes.Rectangle(?x)' in invoke('explain', FILE, '--level', 'formal')[1]
        assert r'\end{document}' in invoke('explain', FILE, '--format', 'latex')[1]

    def test_limits(self: Self) -> None:
        """Enforce proof size and language limits."""
        assert (
            invoke(
                'export',
                '-',
                '--format',
                'lean',
                source=Path('examples/proofs/strategies.model')
                .read_text()
                .replace('version: 1', compatibility_header(10)),
            )[0]
            == 2
        )
        for invalid in ('', 'null', '[]', '{"format":"MODEL-Horn/1"}'):
            assert invoke('verify', '-', source=invalid)[0] == 2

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
            a = invoke('ir', '-', source=src + expr)
            assert a[0] == 0, a
            assert a == invoke('ir', '-', source=src + sym)

    def test_methods(self: Self) -> None:
        """Check evidence for the supported methods."""
        path = 'examples/proofs/strategies.model'
        code, out, err = invoke('prove', path)
        assert code == 0, err
        assert out.count('PROVED theorem') == 7
        for method in ('cases', 'structural_induction'):
            src = f'ontology: Bad\nversion: 1\ntheorems:\n  bad: ∀ ?x: Natural. ?x = 0\nstrategies:\n  bad: {method}'
            assert invoke('prove', '-', source=src)[0] == 1

    def test_foundations(self: Self) -> None:
        """Check the foundational proof cases."""
        code, out, err = invoke('prove', 'examples/proofs/foundations.model')
        assert code == 0, err
        assert out.count('PROVED theorem') == 15

    def test_bad_distributions(self: Self) -> None:
        """Reject invalid distributions."""
        src = (
            Path('modellang_core/stdlib/probability.model')
            .read_text()
            .replace('1/6', '1/5')
        )
        assert (
            invoke('run', '-', source=src + 'evaluate:\n  p: probability(die,Even)')[0]
            == 2
        )


# !SECTION
