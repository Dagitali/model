"""
:mod:`tests.integration.test_i_release` module.

Test the CLI contract and bundled vocabulary.

Notes
-----
Check the advertised version and diagnostic locations for invalid input.
"""

import json
import re
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Self

import pytest

from modellang_core.cli import main
from modellang_core.syntax import dump_ir, parse, serialize
from tests.support.cli import invoke
from tools.release_policy import read_version

# SECTION: TESTS


class TestRelease:
    """Exercise the CLI contract and bundled vocabulary."""

    def test_cli_version(
        self: Self,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        """
        Match the CLI version to the public package version.

        Parameters
        ----------
        capsys : pytest.CaptureFixture[str]
            Capture the CLI output and diagnostics.
        """
        version = read_version(Path(__file__).resolve().parents[2])
        with pytest.raises(SystemExit) as exit_:
            main(['--version'])
        assert exit_.value.code == 0
        assert capsys.readouterr() == (f'MODEL {version}\n', '')

    @pytest.mark.parametrize(
        ('arguments', 'message'),
        [
            ('run - --advanced', '--advanced requires'),
            ('run - --concepts', '--concepts requires'),
            ('run - --semantic', '--semantic requires'),
            ('review -', 'review requires --accept'),
            ('run - --certificate', '--certificate requires prove'),
            ('run - --against other', '--against requires verify'),
            ('run - --level formal', '--level requires explain'),
            ('explain - --format lean', 'explain supports text or latex'),
            ('export - --format lean --project', 'Lean requires export'),
            ('diff -', 'require a second file'),
            ('run - --format text', '--format requires'),
            ('run - --project', '--project requires'),
            ('run - --lang es', '--lang requires'),
            ('run - --vocab dict', '--vocab requires'),
            ('translate -', 'translate requires --to'),
            ('suggest -', 'suggest requires --adapter'),
            ('encode - --legacy --lang en', '--legacy cannot be used'),
            ('run - --json', '--json requires lint'),
            ('encode - --legacy --table', '--legacy requires encode'),
            ('run - --table', '--table requires'),
        ],
    )
    def test_invalid_options(
        self: Self,
        arguments: str,
        message: str,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        """
        Reject incompatible command options before reading standard input.

        Parameters
        ----------
        arguments : str
            Command and operands separated by spaces.
        message : str
            Diagnostic specific to the rejected combination.
        capsys : pytest.CaptureFixture[str]
            Capture usage errors separately from normal output.
        """
        with pytest.raises(SystemExit) as failure:
            main(arguments.split())
        assert failure.value.code == 2
        output, error = capsys.readouterr()
        assert not output
        assert message in error

    def test_standard(self: Self) -> None:
        """Load the bundled vocabulary."""
        path = Path('examples/standard.model')
        assert invoke('lint', str(path), '--json') == (0, '[]\n', '')
        code, out, err = invoke('prove', str(path))
        assert (code, err) == (0, '')
        assert out.count('PROVED theorem') == 5
        assert 'squares =' not in out
        assert 'squares =' in invoke('run', str(path))[1]

    def test_ir(self: Self) -> None:
        """Inspect the intermediate representation."""
        path = Path('examples/standard.model')
        p = parse(path.read_text(), path)
        assert dump_ir(p) == dump_ir(parse(serialize(p, True), path))
        assert len(json.loads(dump_ir(p))['namespaces']) == 6

    def test_no_proof(self: Self) -> None:
        """Check behavior without a proof."""
        code, _, err = invoke('prove', '-', source='ontology: T\nversion: 1')
        assert code == 2
        assert 'no proof obligations' in err

    def test_unknown(self: Self) -> None:
        """Preserve an unresolved outcome."""
        code, out, _ = invoke('prove', 'examples/legacy/unknown.model')
        assert code == 1
        assert 'UNKNOWN' in out

    def test_lint_warnings(self: Self) -> None:
        """Report lint warnings."""
        text = 'ontology: X  \nis_a:\n  A: A\nfacts:\n  - x is_a A\n  - x is_a A\n'
        code, out, _ = invoke('lint', '-', '--json', source=text)
        assert code == 1
        assert [f['code'] for f in json.loads(out)] == ['W001', 'W003', 'W004']

    def test_bad_indent(self: Self) -> None:
        """Locate invalid indentation."""
        code, out, _ = invoke(
            'lint',
            '-',
            '--json',
            source='ontology: X\nclasses:\n   - A\n',
        )
        assert code == 2
        item = json.loads(out)[0]
        assert (item['line'], item['column']) == (3, 4)

    def test_missing_class(self: Self) -> None:
        """Report a missing class."""
        code, _, err = invoke(
            'check',
            '-',
            source='ontology: X\nversion: 1\ninstances:\n  S: Unknown\n',
        )
        assert code == 2
        assert '<stdin>:4:6:' in err

    def test_import_diagnostic(self: Self) -> None:
        """Locate errors in imported sources."""
        with TemporaryDirectory() as folder:
            path = Path(folder) / 'a.model'
            path.write_text('ontology: X\nversion: 1\nimports:\n  b: b.model')
            (path.parent / 'b.model').write_text(
                'ontology: Y\nversion: 1\nclasses:\n   - C',
            )
            code, out, _ = invoke('lint', str(path), '--json')
            assert code == 2
            assert json.loads(out)[0]['path'].endswith('b.model')

    def test_unused_import(self: Self) -> None:
        """Identify unused imports."""
        with TemporaryDirectory() as folder:
            path = Path(folder) / 'a.model'
            path.write_text('ontology: X\nversion: 1\nimports:\n  g: std.geometry')
            assert 'W002' in invoke('lint', str(path))[1]
            path.write_text(path.read_text().replace('std.geometry', 'std.unknown'))
            assert invoke('lint', str(path))[0] == 2

    def test_problem_matcher(self: Self) -> None:
        """Check diagnostics against the workflow problem matcher."""
        config = json.loads(Path('editors/vscode/package.json').read_text())
        rx = config['contributes']['problemMatchers'][0]['pattern']['regexp']
        match = re.match(rx, 'C:/work/model.model:3:7: E001 unknown section')
        assert match.groups()[1:4] == ('3', '7', 'E001')


# !SECTION
