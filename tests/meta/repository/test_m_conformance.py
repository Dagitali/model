"""
:mod:`tests.meta.repository.test_m_conformance` module.

Test language, compatibility and release contracts.

Notes
-----
Run the shared cases and check format headers and grammar productions.
"""

import json
import subprocess
import tomllib
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Self

import pytest

from modellang_core import v1
from modellang_core.syntax import parse
from tests.support.cli import invoke
from tests.support.headers import compatibility_header
from tools.check_roadmap import validate
from tools.conformance import grammar, run_case

# SECTION: CONSTANTS


ROOT = Path(__file__).resolve().parents[3]


# !SECTION


# SECTION: TESTS


class TestConformance:
    """Exercise language, compatibility and release contracts."""

    def test_contract(
        self: Self,
        subtests: pytest.Subtests,
    ) -> None:
        """
        Run the shared language contract cases.

        Parameters
        ----------
        subtests : pytest.Subtests
            Report each case independently.
        """
        cases = json.loads((ROOT / 'spec/conformance.json').read_text(encoding='utf8'))
        assert len(cases) == len({case['name'] for case in cases})
        for case in cases:
            with subtests.test(case=case['name']):
                run_case(case)

    def test_compatibility_headers(
        self: Self,
        subtests: pytest.Subtests,
    ) -> None:
        """
        Accept both existing header spellings without advertising them as
        releases.

        Parameters
        ----------
        subtests : pytest.Subtests
            Report each case independently.
        """
        for level in range(2, 28):
            for suffix in ('', '.0'):
                header = compatibility_header(level) + suffix
                with subtests.test(header=header):
                    result = v1.check(source=f'ontology: Test\n{header}\n')
                    assert result['valid']
                    assert result['ontology'] == 'Test'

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
        assert grammar((ROOT / 'spec/model.ebnf').read_text(encoding='utf8')) > 250
        for broken in [
            'source = missing ;',
            "source = id ; id = 'x'; id = id ;",
            'source = "a" ; unused = "b" ;',
            'source = [ "x" ;',
        ]:
            with pytest.raises(ValueError):
                grammar(broken)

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

    def test_unscheduled_milestone(
        self: Self,
        subtests: pytest.Subtests,
    ) -> None:
        """
        Require a focus and an acceptance example for an unnumbered plan.

        Parameters
        ----------
        subtests : pytest.Subtests
            Report each case independently.
        """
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
            with subtests.test(invalid=invalid), pytest.raises(ValueError):
                validate(history + invalid, '0.1.0')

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

    def test_continuation(self: Self) -> None:
        """Check continuation of a logical statement."""
        for op, status in [('1', 'PROVED'), ('2', 'REFUTED')]:
            src = f'ontology: Coins\nversion: 1\nprove:\n  - {op} =\n      probability(A) + probability(not A)\n'
            r = parse(src)[1].schema['probability']['Coins']['proofs']
            assert [i['status'] for i in r] == [status]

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

    def test_cli(self: Self) -> None:
        """Run the conformance interface."""
        code, out, err = invoke('self-test', '--json')
        assert (code, err) == (0, '')
        assert json.loads(out)['ok']
        assert 'usage:' in invoke('self-test', '--help')[1]
        assert invoke('help', 'self-test')[0] == 2


# !SECTION
