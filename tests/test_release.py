"""CLI contract, diagnostic locations and bundled vocabulary smoke tests."""

import io
import json
import re
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from modellang_core.cli import main
from modellang_core.syntax import dump_ir, parse, serialize
from tools.release_policy import read_version


def invoke(*args, source=''):
    out, err = io.StringIO(), io.StringIO()
    with (
        patch('sys.argv', ['model', *args]),
        patch('sys.stdin', io.StringIO(source)),
        redirect_stdout(out),
        redirect_stderr(err),
    ):
        code = main()
    return code, out.getvalue(), err.getvalue()


class ReleaseTests(TestCase):
    def test_cli_version(self):
        """Match the CLI version to the public package version."""
        version = read_version(Path(__file__).resolve().parents[1])
        with (
            redirect_stdout(io.StringIO()) as out,
            self.assertRaises(SystemExit) as exit_,
        ):
            main(['--version'])
        self.assertEqual(exit_.exception.code, 0)
        self.assertEqual(out.getvalue(), f'MODEL {version}\n')

    def test_standard(self):
        path = Path('examples/standard.model')
        self.assertEqual(invoke('lint', str(path), '--json'), (0, '[]\n', ''))
        code, out, err = invoke('prove', str(path))
        self.assertEqual((code, err), (0, ''))
        self.assertEqual(out.count('PROVED theorem'), 5)
        self.assertNotIn('squares =', out)
        self.assertIn('squares =', invoke('run', str(path))[1])

    def test_ir(self):
        path = Path('examples/standard.model')
        p = parse(path.read_text(), path)
        self.assertEqual(dump_ir(p), dump_ir(parse(serialize(p, True), path)))
        self.assertEqual(len(json.loads(dump_ir(p))['namespaces']), 6)

    def test_no_proof(self):
        code, _, err = invoke('prove', '-', source='ontology: T\nversion: 1')
        self.assertEqual(code, 2)
        self.assertIn('no proof obligations', err)

    def test_unknown(self):
        code, out, _ = invoke('prove', 'examples/legacy/unknown.model')
        self.assertEqual(code, 1)
        self.assertIn('UNKNOWN', out)

    def test_lint_warnings(self):
        text = 'ontology: X  \nis_a:\n  A: A\nfacts:\n  - x is_a A\n  - x is_a A\n'
        code, out, _ = invoke('lint', '-', '--json', source=text)
        self.assertEqual(code, 1)
        self.assertEqual([f['code'] for f in json.loads(out)], ['W001', 'W003', 'W004'])

    def test_bad_indent(self):
        code, out, _ = invoke(
            'lint',
            '-',
            '--json',
            source='ontology: X\nclasses:\n   - A\n',
        )
        self.assertEqual(code, 2)
        item = json.loads(out)[0]
        self.assertEqual((item['line'], item['column']), (3, 4))

    def test_missing_class(self):
        code, _, err = invoke(
            'check',
            '-',
            source='ontology: X\nversion: 1\ninstances:\n  S: Unknown\n',
        )
        self.assertEqual(code, 2)
        self.assertIn('<stdin>:4:6:', err)

    def test_import_diagnostic(self):
        with TemporaryDirectory() as folder:
            path = Path(folder) / 'a.model'
            path.write_text('ontology: X\nversion: 1\nimports:\n  b: b.model')
            (path.parent / 'b.model').write_text(
                'ontology: Y\nversion: 1\nclasses:\n   - C',
            )
            code, out, _ = invoke('lint', str(path), '--json')
            self.assertEqual(code, 2)
            self.assertTrue(json.loads(out)[0]['path'].endswith('b.model'))

    def test_unused_import(self):
        with TemporaryDirectory() as folder:
            path = Path(folder) / 'a.model'
            path.write_text('ontology: X\nversion: 1\nimports:\n  g: std.geometry')
            self.assertIn('W002', invoke('lint', str(path))[1])
            path.write_text(path.read_text().replace('std.geometry', 'std.unknown'))
            self.assertEqual(invoke('lint', str(path))[0], 2)

    def test_problem_matcher(self):
        config = json.loads(Path('editors/vscode/package.json').read_text())
        rx = config['contributes']['problemMatchers'][0]['pattern']['regexp']
        match = re.match(rx, 'C:/work/model.model:3:7: E001 unknown section')
        self.assertEqual(match.groups()[1:4], ('3', '7', 'E001'))
