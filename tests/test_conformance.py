"""Contract, migration and packaging regressions for the 1.0 candidate."""

import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from modellang_core import v1
from modellang_core.syntax import parse
from tests.test_release import invoke
from tools.check_roadmap import validate
from tools.conformance import grammar, run_case

ROOT = Path(__file__).resolve().parents[1]


class CandidateTests(TestCase):
    def test_contract(self):
        cases = json.loads((ROOT / 'spec/conformance.json').read_text(encoding='utf8'))
        self.assertEqual(len(cases), len({case['name'] for case in cases}))
        for case in cases:
            with self.subTest(case=case['name']):
                run_case(case)

    def test_grammar(self):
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

    def test_rc_order(self):
        s = '## Delivered milestones\n| 1.0.0-rc.1 | A | B |\n## Planned releases\n| 1.0.0 | C | D |\n'
        validate(s, '1.0.0rc1')
        for invalid in (
            s.replace('## Planned releases', '### Planned Releases'),
            s.replace('## Delivered milestones', '## Delivered Milestones Archive'),
            s.replace('rc.1', 'rc.0'),
            s.replace('1.0.0 |', '1.0.0-rc.1 |'),
            s.replace('1.0.0 |', '0.9.0 |'),
        ):
            with self.assertRaises(ValueError):
                validate(invalid, '1.0.0rc1')

    def test_continuation(self):
        for op, status in [('1', 'PROVED'), ('2', 'REFUTED')]:
            src = f'ontology: Coins\nversion: 0.27\nprove:\n  - {op} =\n      probability(A) + probability(not A)\n'
            r = parse(src)[1].schema['probability']['Coins']['proofs']
            self.assertEqual([i['status'] for i in r], [status])

    def test_migration(self):
        old = ROOT / 'examples/legacy/geometry.model'
        code, text, err = invoke('format', str(old))
        self.assertEqual((code, err), (0, ''))
        self.assertIn('version: 0.2', text)
        with TemporaryDirectory() as folder:
            new = Path(folder) / 'geometry.model'
            new.write_text(text, encoding='utf8')
            self.assertEqual(v1.check(file=old), v1.check(file=new))
            for path in (old, new):
                code, out, err = invoke('prove', str(path))
                self.assertEqual((code, err, out.count('PROVED ')), (0, '', 2))

    def test_cli(self):
        code, out, err = invoke('self-test', '--json')
        self.assertEqual((code, err), (0, ''))
        self.assertTrue(json.loads(out)['ok'])
        self.assertIn('usage:', invoke('self-test', '--help')[1])
        self.assertEqual(invoke('help', 'self-test')[0], 2)
