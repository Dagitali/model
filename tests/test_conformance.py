"""
:mod:`tests.test_conformance` module.

Test language, compatibility and release contracts.

Notes
-----
Run the shared cases and check format headers and grammar productions.
"""

import json
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from modellang_core import v1
from modellang_core.syntax import parse
from tests.support.headers import compatibility_header
from tests.test_release import invoke
from tools.check_roadmap import validate
from tools.conformance import grammar, run_case

# SECTION: CONSTANTS


ROOT = Path(__file__).resolve().parents[1]


# !SECTION


# SECTION: TESTS


class ConformanceTests(TestCase):
    """Exercise language, compatibility and release contracts."""

    def test_contract(self):
        """Run the shared language contract cases."""
        cases = json.loads((ROOT / 'spec/conformance.json').read_text(encoding='utf8'))
        self.assertEqual(len(cases), len({case['name'] for case in cases}))
        for case in cases:
            with self.subTest(case=case['name']):
                run_case(case)

    def test_compatibility_headers(self):
        """
        Accept both existing header spellings without advertising them as
        releases.
        """
        for level in range(2, 28):
            for suffix in ('', '.0'):
                header = compatibility_header(level) + suffix
                with self.subTest(header=header):
                    result = v1.check(source=f'ontology: Test\n{header}\n')
                    self.assertTrue(result['valid'])
                    self.assertEqual(result['ontology'], 'Test')

    def test_public_headers(self):
        """Keep runnable examples and packaged sources on the public header."""
        if (ROOT / '.git').exists():
            files = subprocess.check_output(
                ['git', 'ls-files', '-z', '--', '*.model'],
                cwd=ROOT,
                text=True,
            )
            paths = [ROOT / name for name in files.split('\0') if name]
        else:
            paths = [
                path
                for folder in ('examples', 'projects', 'modellang_core')
                for path in (ROOT / folder).rglob('*.model')
                if not any(
                    part.startswith('.') for part in path.relative_to(ROOT).parts
                )
            ]
        self.assertTrue(paths)
        for path in paths:
            lines = path.read_text(encoding='utf8').splitlines()
            headers = [
                line for line in lines if line.partition(':')[0].strip() == 'version'
            ]
            self.assertEqual(headers, ['version: 1'], str(path))

    def test_format_version(self):
        """
        Keep old inputs readable and require explicit implicit declarations.
        """
        for version in ('1', '0.1.0'):
            self.assertEqual(parse(f'ontology: Test\nversion: {version}\n')[0], 'Test')
        body = 'instances:\n  a: Shape\n'
        source = 'ontology: Test\nversion: 1\n'
        with self.assertRaises(ValueError):
            parse(source + body)
        self.assertEqual(
            set(parse(source + 'declarations: implicit\n' + body)[1]),
            set(parse('ontology: Test\n' + body)[1]),
        )
        for header in ('version: 2', 'version: 1\nversion: 1'):
            with self.assertRaises(ValueError):
                parse(f'ontology Test.\n{header}\n')

    def test_grammar(self):
        """Validate productions and reject malformed grammars."""
        self.assertGreater(
            grammar((ROOT / 'spec/model.ebnf').read_text(encoding='utf8')),
            250,
        )
        for broken in [
            'source = missing ;',
            "source = id ; id = 'x'; id = id ;",
            'source = "a" ; unused = "b" ;',
            'source = [ "x" ;',
        ]:
            with self.assertRaises(ValueError):
                grammar(broken)

    def test_unscheduled_milestone(self):
        """Require a focus and an acceptance example for an unnumbered plan."""
        history = (
            '## Delivered Milestones\n| 0.1.0 | Release | Guide |\n'
            '## Planned Releases\n'
        )
        row = '| Unscheduled | Compatibility | Verify the SDK |'
        validate(history + row, '0.1.0')
        for invalid in (
            '',
            row.replace('Compatibility', ''),
            row.replace('Verify the SDK', ''),
            '## Other Work\n' + row,
            row + '\n| 0.1.0 | Duplicate | Guide |',
        ):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                validate(history + invalid, '0.1.0')

    def test_rc_order(self):
        """Order prerelease identifiers numerically."""
        s = '## Delivered milestones\n| 0.1.0-rc.2 | A | B |\n## Planned releases\n| 0.1.0 | C | D |\n'
        validate(s, '0.1.0rc2')
        for invalid in (
            s.replace('## Planned releases', '### Planned Releases'),
            s.replace('## Delivered milestones', '## Delivered Milestones Archive'),
            s.replace('rc.2', 'rc.0'),
            s.replace('0.1.0 |', '0.1.0-rc.2 |'),
            s.replace('0.1.0 |', '0.0.0 |'),
        ):
            with self.assertRaises(ValueError):
                validate(invalid, '0.1.0rc2')

    def test_continuation(self):
        """Check continuation of a logical statement."""
        for op, status in [('1', 'PROVED'), ('2', 'REFUTED')]:
            src = f'ontology: Coins\nversion: 1\nprove:\n  - {op} =\n      probability(A) + probability(not A)\n'
            r = parse(src)[1].schema['probability']['Coins']['proofs']
            self.assertEqual([i['status'] for i in r], [status])

    def test_migration(self):
        """Convert period-terminated statements to native syntax."""
        old = ROOT / 'examples/legacy/geometry.model'
        code, text, err = invoke('format', str(old))
        self.assertEqual((code, err), (0, ''))
        self.assertIn('version: 1', text)
        with TemporaryDirectory() as folder:
            new = Path(folder) / 'geometry.model'
            new.write_text(text, encoding='utf8')
            self.assertEqual(v1.check(file=old), v1.check(file=new))
            for path in (old, new):
                code, out, err = invoke('prove', str(path))
                self.assertEqual((code, err, out.count('PROVED ')), (0, '', 2))

    def test_cli(self):
        """Run the conformance interface."""
        code, out, err = invoke('self-test', '--json')
        self.assertEqual((code, err), (0, ''))
        self.assertTrue(json.loads(out)['ok'])
        self.assertIn('usage:', invoke('self-test', '--help')[1])
        self.assertEqual(invoke('help', 'self-test')[0], 2)


# !SECTION
