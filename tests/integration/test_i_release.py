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
from typing import Self

import pytest

from modellang_core.cli import main
from modellang_core.cli.help import ACTIONS
from modellang_core.cli.registry import SUBCOMMANDS
from modellang_core.distribution.packages import COMMANDS
from modellang_core.editor.server import Server
from modellang_core.language.syntax import dump_ir, parse, serialize
from tests import EXAMPLES, ROOT
from tests.support.cli import cli_error, cli_output, invoke_json
from tests.support.workspace import WorkspaceSuite
from tools.release_policy import read_version

# SECTION: CONSTANTS


HELP_COMMANDS = {
    'astronomy': 'report orbit light-time convert',
    'biology': 'lineage parts containers',
    'category': 'report table compose',
    'causal': 'report query adjusted effect',
    'computer-science': 'report trace',
    'fuzzy': 'report degree cut',
    'geology': 'scale time compare date report',
    'information': 'entropy joint-entropy conditional-entropy mutual-information information-gain',
    'meteorology': 'report compare',
    'physics': 'check symbols laws',
    'si': 'convert check add subtract dimension list',
}


# !SECTION


# SECTION: TESTS


class TestHelp:
    """Verify the interactive and command-line help topics."""

    @pytest.mark.parametrize(
        'topic',
        [
            '',
            *ACTIONS,
            *SUBCOMMANDS,
            *COMMANDS,
            'lsp',
            'db query',
            'analogy verify',
            'document build',
            'modal encode',
            'probability encode',
            *[
                f'{group} {op}'
                for group, commands in HELP_COMMANDS.items()
                for op in commands.split()
            ],
        ],
    )
    def test_help_options(
        self: Self,
        topic: str,
    ) -> None:
        """
        Check both help options for every command and selected subcommands.

        Parameters
        ----------
        topic : str
            Command path, or an empty string for top-level help.
        """
        args = topic.split()
        output = cli_output(*args, '--help')
        assert f'usage: model {topic}'.rstrip() in output
        assert cli_output(*args, '-h') == output

    def test_specific(self: Self) -> None:
        """Display help for a specific topic."""
        out = cli_output('prove', '--help')
        assert '--certificate' in out
        assert '--adapter' not in out
        assert ':alias' in cli_output('repl', '-h')


class TestRelease:
    """Exercise the CLI contract and bundled vocabulary."""

    def test_bad_indent(self: Self) -> None:
        """Locate invalid indentation."""
        text = 'ontology: X\nclasses:\n   - A\n'
        item = invoke_json(list, 'lint', '-', '--json', source=text, expected=2)[0]
        assert (item['line'], item['column']) == (3, 4)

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
        version = read_version(ROOT)
        with pytest.raises(SystemExit) as exit_:
            main(['--version'])
        assert exit_.value.code == 0
        assert capsys.readouterr() == (f'MODEL {version}\n', '')
        assert main(['--help']) == 0
        assert capsys.readouterr().out.startswith(f'MODEL {version} —')
        response = Server(lambda _: None).handle('initialize', {})
        assert isinstance(response, dict)
        assert response['serverInfo'] == {'name': 'MODEL', 'version': version}

    def test_english_formats(self: Self) -> None:
        """Round-trip a fact through line-oriented and concept syntax."""
        fact = 'Tile is a Square.'
        legacy = cli_output('encode', '-', '--legacy', source=fact)
        assert legacy.startswith('ontology Example.')
        assert cli_output('decode', '-', source=legacy).strip() == fact
        concepts = cli_output('encode', '-', '--concepts', source=fact)
        assert concepts.startswith('ontology: Example')
        assert cli_output('decode', '-', source=concepts).splitlines() == [
            'Square is a class.',
            fact,
        ]

    @pytest.mark.parametrize(
        ('block', 'reason'),
        [
            ('prove:\n  - degree(Quiet, Home) = 1', 'unlisted fuzzy member Home'),
            ('prove:\n  - 1 =\n      degree(Missing, 24)', 'unknown fuzzy set Missing'),
            ('prove:\n  - probability(Warm given Absent) = 1', 'zero-probability'),
            ('evaluate:\n  bad: probability(Warm given Absent)', 'zero-probability'),
        ],
    )
    def test_evaluator_diagnostic(
        self: Self,
        block: str,
        reason: str,
    ) -> None:
        """
        Locate rejected calculations and proofs at their declarations.

        Parameters
        ----------
        block : str
            Invalid evaluation or proof, possibly continued on another line.
        reason : str
            Expected evaluator diagnostic.
        """
        source = (EXAMPLES / 'math/fuzzy.model').read_text(encoding='utf8')
        prefix = source.partition('evaluate:')[0]
        (error,) = invoke_json(
            list,
            'lint',
            '-',
            '--json',
            source=prefix + block,
            expected=2,
        )
        assert error['code'] == 'E001'
        assert reason in error['message']
        assert (error['line'], error['column']) == (len(prefix.splitlines()) + 2, 3)
        assert error['source'] == block.splitlines()[1]

    def test_import_format(self: Self) -> None:
        """Require a known exchange format for imports."""
        assert 'unknown format' in cli_error('import', EXAMPLES / 'standard.model')

    def test_ir(self: Self) -> None:
        """Inspect the intermediate representation."""
        path = EXAMPLES / 'standard.model'
        program = parse(path.read_text(encoding='utf-8'), path)
        original = dump_ir(program)
        assert original == dump_ir(parse(serialize(program, True), path))
        assert len(json.loads(original)['namespaces']) == 6

    def test_lint_warnings(self: Self) -> None:
        """Report lint warnings."""
        text = 'ontology: X  \nis_a:\n  A: A\nfacts:\n  - x is_a A\n  - x is_a A\n'
        warnings = invoke_json(list, 'lint', '-', '--json', source=text, expected=1)
        assert [f['code'] for f in warnings] == ['W001', 'W003', 'W004']

    def test_missing_class(self: Self) -> None:
        """Report a missing class."""
        source = 'ontology: X\nversion: 1\ninstances:\n  S: Unknown\n'
        assert '<stdin>:4:6:' in cli_error('check', '-', source=source)

    def test_no_proof(self: Self) -> None:
        """Check behavior without a proof."""
        err = cli_error('prove', '-', source='ontology: T\nversion: 1')
        assert 'no proof obligations' in err

    def test_problem_matcher(self: Self) -> None:
        """Check diagnostics against the workflow problem matcher."""
        config = json.loads(
            (ROOT / 'editors/vscode/package.json').read_text(encoding='utf8'),
        )
        rx = config['contributes']['problemMatchers'][0]['pattern']['regexp']
        match = re.match(rx, 'C:/work/model.model:3:7: E001 unknown section')
        assert match is not None
        assert match.groups()[1:4] == ('3', '7', 'E001')

    def test_standard(self: Self) -> None:
        """Load the bundled vocabulary."""
        path = EXAMPLES / 'standard.model'
        assert cli_output('lint', path, '--json') == '[]\n'
        out = cli_output('prove', path)
        assert out.count('PROVED theorem') == 5
        assert 'squares =' not in out
        assert 'squares =' in cli_output('run', path)

    def test_unknown(self: Self) -> None:
        """Preserve an unresolved outcome."""
        path = EXAMPLES / 'legacy/unknown.model'
        assert 'UNKNOWN' in cli_output('prove', path, expected=1)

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

    @pytest.mark.parametrize(
        ('area', 'original', 'invalid', 'message'),
        [
            ('computer_science', '[2, 3,', '[a, 3,', 'comma-separated integers'),
            ('computer_science', '[3, 5]', '[x]', 'comma-separated integers'),
            ('meteorology', '2026-12-21', '2026-13-21', 'invalid observation time'),
            ('meteorology', 'humidity 85', 'humidity 105', 'relative humidity'),
            ('physics', 'vector N', 'vector invalid', 'unknown SI symbol'),
            ('geology', '155 ± 3 Ma', '155 kg', 'expected a, ka, Ma or Ga'),
        ],
    )
    def test_science_diagnostic(
        self: Self,
        tmp_path: Path,
        area: str,
        original: str,
        invalid: str,
        message: str,
    ) -> None:
        """
        Locate malformed science declarations in structured CLI diagnostics.

        Parameters
        ----------
        tmp_path : Path
            Directory for the modified example.
        area : str
            Science example to check.
        original, invalid : str
            Source fragment and its invalid replacement.
        message : str
            Expected explanation for the rejected value.
        """
        path = tmp_path / f'{area}.model'
        source = (EXAMPLES / 'sciences' / path.name).read_text(encoding='utf-8')
        assert original in source
        modified = source.replace(original, invalid, 1)
        path.write_text(modified, encoding='utf-8')
        (diagnostic,) = invoke_json(list, 'lint', path, '--json', expected=2)
        assert diagnostic['code'] == 'E001'
        assert message in diagnostic['message']
        assert invalid in diagnostic['source']
        assert diagnostic['source'] == modified.splitlines()[diagnostic['line'] - 1]


class TestImportDiagnostics(WorkspaceSuite):
    """Check lint diagnostics for local and standard imports."""

    def test_import_diagnostic(self: Self) -> None:
        """Locate errors in imported sources."""
        path = self.root / 'a.model'
        path.write_text(
            'ontology: X\nversion: 1\nimports:\n  b: b.model',
            encoding='utf8',
        )
        (self.root / 'b.model').write_text(
            'ontology: Y\nversion: 1\nclasses:\n   - C',
            encoding='utf8',
        )
        findings = invoke_json(list, 'lint', path, '--json', expected=2)
        assert findings[0]['path'].endswith('b.model')

    def test_unused_import(self: Self) -> None:
        """Identify unused imports."""
        path = self.root / 'a.model'
        path.write_text('ontology: X\nversion: 1\nimports:\n  g: std.geometry')
        assert 'W002' in cli_output('lint', path, expected=1)
        path.write_text(path.read_text().replace('std.geometry', 'std.unknown'))
        cli_error('lint', path)


# !SECTION
