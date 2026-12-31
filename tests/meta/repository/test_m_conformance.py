"""
:mod:`tests.meta.repository.test_m_conformance` module.

Test language, compatibility, and release contracts.

Notes
-----
Run the shared cases and check format headers and grammar productions.
"""

import json
import re
import subprocess
import tomllib
from collections.abc import Callable
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Self

import pytest

from modellang_core import v1
from modellang_core.language.loading import STANDARD_LEVELS
from modellang_core.language.syntax import parse
from tests.support.cli import cli_error, cli_output, invoke, invoke_json
from tests.support.headers import compatibility_header
from tests.support.subtests import SubtestSuite
from tools import conformance
from tools.check_roadmap import validate

from . import ROOT

# SECTION: TESTS


class TestConformance(SubtestSuite):
    """Exercise language, compatibility, and release contracts."""

    def test_cli(self: Self) -> None:
        """Run the conformance interface."""
        assert invoke_json(dict, 'self-test', '--json')['ok']
        assert 'usage:' in cli_output('self-test', '--help')
        cli_error('help', 'self-test')

    def test_compatibility_headers(self: Self) -> None:
        """Accept both header spellings without listing them as releases."""
        for level in range(2, 28):
            for suffix in ('', '.0'):
                header = compatibility_header(level) + suffix
                with self.subtests.test(header=header):
                    result = v1.check(source=f'ontology: Test\n{header}\n')
                    assert result['valid']
                    assert result['ontology'] == 'Test'

    def test_continuation(self: Self) -> None:
        """Check continuation of a logical statement."""
        for op, status in [('1', 'PROVED'), ('2', 'REFUTED')]:
            src = f'ontology: Coins\nversion: 1\nprove:\n  - {op} =\n      probability(A) + probability(not A)\n'
            facts = parse(src)[1]
            assert hasattr(facts, 'schema')
            r = facts.schema['probability']['Coins']['proofs']
            assert [i['status'] for i in r] == [status]

    def test_contract(self: Self) -> None:
        """Run the shared language contract cases."""
        run_case: Callable[[dict[str, object]], None] = conformance.run_case
        cases = json.loads((ROOT / 'spec/conformance.json').read_text(encoding='utf8'))
        assert len(cases) == len({case['name'] for case in cases})
        for case in cases:
            with self.subtests.test(case=case['name']):
                run_case(case)

    def test_format_version(self: Self) -> None:
        """
        Keep old inputs readable and require explicit implicit declarations.
        """
        for version in ('1', '0.1.0'):
            assert parse(f'ontology: Test\nversion: {version}\n')[0] == 'Test'
        body = 'instances:\n  a: Shape\n'
        source = 'ontology: Test\nversion: 1\n'
        with pytest.raises(ValueError):
            parse(source + body)
        assert set(parse(source + 'declarations: implicit\n' + body)[1]) == set(
            parse('ontology: Test\n' + body)[1],
        )
        for header in ('version: 2', 'version: 1\nversion: 1'):
            with pytest.raises(ValueError):
                parse(f'ontology Test.\n{header}\n')

    def test_grammar(self: Self) -> None:
        """Validate productions and reject malformed grammars."""
        grammar: Callable[[str], int] = conformance.grammar
        assert grammar((ROOT / 'spec/model.ebnf').read_text(encoding='utf8')) > 250
        for broken in [
            'source = missing ;',
            "source = id ; id = 'x'; id = id ;",
            'source = "a" ; unused = "b" ;',
            'source = [ "x" ;',
        ]:
            with pytest.raises(ValueError):
                grammar(broken)

    def test_migration(self: Self) -> None:
        """Convert period-terminated statements to native syntax."""
        old = ROOT / 'examples/legacy/geometry.model'
        code, text, err = invoke('format', str(old))
        assert (code, err) == (0, '')
        assert 'version: 1' in text
        with TemporaryDirectory() as folder:
            new = Path(folder) / 'geometry.model'
            new.write_text(text, encoding='utf8')
            assert v1.check(file=old) == v1.check(file=new)
            for path in (old, new):
                code, out, err = invoke('prove', str(path))
                assert (code, err, out.count('PROVED ')) == (0, '', 2)

    def test_public_headers(self: Self) -> None:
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
        assert paths
        for path in paths:
            lines = path.read_text(encoding='utf8').splitlines()
            headers = [
                line for line in lines if line.partition(':')[0].strip() == 'version'
            ]
            assert headers == ['version: 1'], str(path)

    def test_rc_order(self: Self) -> None:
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
            with pytest.raises(ValueError):
                validate(invalid, '0.1.0rc2')

    def test_roadmap(self: Self) -> None:
        """Check the documented mechanics milestone."""
        text = (ROOT / 'ROADMAP.md').read_text(encoding='utf-8')
        with (ROOT / 'pyproject.toml').open('rb') as project:
            version = tomllib.load(project)['project']['version']
        validate(text, version)
        with pytest.raises(ValueError):
            validate(text, '0.0.0')
        with pytest.raises(ValueError):
            validate(
                text.replace(
                    '## Planned Releases',
                    f'## Planned Releases\n| {version} | duplicate | item |',
                ),
                version,
            )

    def test_standard_imports(self: Self) -> None:
        """Match bundled modules to the loader, grammar, and specification."""
        spec = ROOT / 'spec'
        grammar = (spec / 'model.ebnf').read_text(encoding='utf8')
        standard = re.search(r'(?m)^standard\s*=([^;]+);', grammar)
        assert standard
        names = re.findall(r'"([^"]+)"', standard[1])
        assert sorted(names) == sorted(STANDARD_LEVELS)

        library = ROOT / 'modellang_core/stdlib'
        bundled = []
        for path in library.glob('*.model'):
            text = path.read_text(encoding='utf8')
            namespace = re.search(r'(?m)^namespace: (\w+)$', text)
            assert namespace, path
            bundled.append((f'std.{path.stem}', namespace[1]))
        assert sorted(name for name, _ in bundled) == sorted(names)

        reference = (spec / 'SPEC.md').read_text(encoding='utf8')
        rows = re.findall(r'(?m)^\| (std\.\w+) \| (\w+) \|', reference)
        assert sorted(rows) == sorted(bundled)

    def test_unscheduled_milestone(self: Self) -> None:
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
            with self.subtests.test(invalid=invalid), pytest.raises(ValueError):
                validate(history + invalid, '0.1.0')


# !SECTION
