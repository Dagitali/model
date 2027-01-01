"""
:mod:`tests.meta.repository.test_m_documentation` module.

Check Markdown headers, navigation, examples, and inventories.

Notes
-----
Compare contents labels with visible headings and account for duplicate
anchors.
"""

import ast
import json
import re
import shutil
import subprocess
import tomllib
from collections.abc import Iterable
from importlib.util import find_spec
from pathlib import Path
from typing import Self
from urllib.parse import unquote

import pytest

import modellang_core
from modellang_core import v1
from modellang_core.cli.help import HELP_TOPICS
from modellang_core.cli.registry import SUBCOMMANDS
from modellang_core.distribution import packages
from tests.support.cli import cli_output
from tests.support.subtests import SubtestSuite
from tools.release_policy import read_version
from tools.release_records import render_records
from tools.verify_distributions import GUIDES, ROOT_DOCUMENTS

from . import ROOT

# SECTION: FUNCTIONS


def check_domain_inventory(
    core: Path,
    text: str,
) -> None:
    """
    Compare domain rows and reference definitions with the source tree.

    Parameters
    ----------
    core : Path
        Root of the Python package.
    text : str
        Markdown source inventory.
    """
    section = text.partition('### Domain Implementations\n')[2]
    table = section.partition('| --- | --- |\n')[2].partition('\n\n')[0]
    paths = core.glob('*/**/*.py')
    directories = {
        parent for path in paths for parent in path.relative_to(core).parents
    }
    rows = []
    expected = []
    for relative in sorted(directories - {Path('.')}):
        directory = core / relative
        init = directory / '__init__.py'
        assert init.is_file(), f'Missing package initializer: {init}'
        domain = '.'.join(relative.parts)
        label = f'{domain} package'
        prefix = f'../{core.name}/{relative.as_posix()}'
        expected.append((label, f'{prefix}/__init__.py'))
        links = []
        for module in sorted(directory.glob('*.py')):
            if module == init:
                continue
            name = module.name
            # Qualify nested labels so sibling packages can reuse filenames.
            key = (
                f'{domain}.{name}'
                if len(relative.parts) > 1
                or domain
                in {
                    'cli',
                    'discovery',
                    'interactive',
                    'natural_language',
                    'presentation',
                    'reasoning',
                    'runtime',
                    'sdk',
                    'storage',
                    'verification',
                }
                else name
            )
            links.append(f'[{name}][{key}]' if key != name else f'[{name}]')
            expected.append((key, f'{prefix}/{name}'))
        files = ', '.join(links) or '—'
        rows.append(f'| [`{core.name}.{domain}`][{label}] | {files} |')
    assert table.splitlines() == rows, 'Domain inventory rows differ from package files'

    labels = {name.casefold() for name, _ in expected}
    definitions = re.findall(r'(?m)^\[([^\]]+)\]:[ \t]+(\S+)', text)
    actual = [
        (name, url)
        for name, url in definitions
        if name.casefold() in labels
        or re.fullmatch(r'\.\./modellang_core/[^/]+/.+\.py', url)
    ]
    assert sorted(actual) == sorted(expected), 'Domain reference definitions differ'


def heading_targets(
    titles: Iterable[str],
) -> dict[str, str]:
    """
    Map heading anchors to titles in document order.

    Parameters
    ----------
    titles : Iterable[str]
        Heading text in document order.

    Returns
    -------
    dict[str, str]
        Heading text indexed by its GitHub anchor.
    """
    targets: dict[str, str] = {}
    for title in titles:
        base = re.sub(r'[^\w -]', '', title.strip().lower()).replace(' ', '-')
        anchor = base
        suffix = 0
        while anchor in targets:
            suffix += 1
            anchor = f'{base}-{suffix}'
        targets[anchor] = title
    return targets


def tracked_markdown() -> list[Path]:
    """
    List tracked Markdown files outside generated directories.

    Returns
    -------
    list[Path]
        Repository-relative Markdown paths.
    """
    files = subprocess.check_output(
        ['git', 'ls-files', '-z', '--', '*.md'],
        cwd=ROOT,
        text=True,
    )
    return [Path(name) for name in files.split('\0') if name]


# !SECTION


# SECTION: TESTS


@pytest.mark.skipif(
    not ((ROOT / '.git').exists()),
    reason='Tracked documents require a Git checkout',
)
class TestMarkdownHeader(SubtestSuite):
    """Check the required metadata at the start of Markdown files."""

    def test_headers(self: Self) -> None:
        """
        Check maintained guides while preserving the file policy exceptions.
        """
        exceptions = {
            '.github/PULL_REQUEST_TEMPLATE.md',
            'editors/vscode/THIRD_PARTY.md',
            'examples/documents/geometry.md',
            'projects/artifacts/ontology.md',
        }
        for path in tracked_markdown():
            if path.as_posix() in exceptions:
                continue
            with self.subtests.test(file=path):
                text = (ROOT / path).read_text(encoding='utf8')
                if text.startswith('---\n'):
                    text = text.partition('\n---\n')[2].lstrip('\n')
                header, closing, _ = text.partition('\n-->')
                assert closing
                directory = (Path('model') / path.parent).as_posix()
                prefix = f'<!--\n{path.name}\n{directory}\n\n'
                assert header.startswith(prefix)
                assert re.search(
                    r'^Copyright © \d{4} Dagitali LLC\.  All rights reserved\.\n\n\S',
                    header.removeprefix(prefix),
                )
                assert re.search(r'\n\nMaintainer Notes\n- \S', header)


@pytest.mark.skipif(
    not find_spec('popo'),
    reason='Heading checks require the quality group',
)
class TestDocumentation(SubtestSuite):
    """Check navigation, release records, examples, and package inventories."""

    @pytest.mark.skipif(
        not (ROOT / '.git').exists(),
        reason='Tracked documents require a Git checkout',
    )
    def test_code_examples(self: Self) -> None:
        """Check code samples, MODEL commands, and pytest selectors safely."""
        from markdown_it import MarkdownIt

        parser = MarkdownIt('commonmark')
        commands = {*HELP_TOPICS, *SUBCOMMANDS, *packages.COMMANDS}
        invocation = re.compile(
            r'^(?:uv run )?(?:model|python3? (?:model\.py|-m modellang_core)) ([a-z][\w-]*)\b',
            re.MULTILINE,
        )
        for name in tracked_markdown():
            for token in parser.parse((ROOT / name).read_text(encoding='utf8')):
                if token.type != 'fence':
                    continue
                assert token.map is not None
                with self.subtests.test(file=name, line=token.map[0] + 1):
                    match token.info.strip():
                        case 'python':
                            ast.parse(token.content, filename=str(name))
                        case 'json':
                            json.loads(token.content)
                        case 'toml':
                            tomllib.loads(token.content)
                        case 'sh' | 'bash':
                            assert set(invocation.findall(token.content)) <= commands
                            for path, suite, method in re.findall(
                                r'\b(tests/[\w/]+\.py)::(\w+)::(test_\w+)',
                                token.content,
                            ):
                                tree = ast.parse((ROOT / path).read_bytes())
                                methods = {
                                    (cls.name, item.name)
                                    for cls in tree.body
                                    if isinstance(cls, ast.ClassDef)
                                    for item in cls.body
                                    if isinstance(
                                        item,
                                        ast.FunctionDef | ast.AsyncFunctionDef,
                                    )
                                }
                                assert (suite, method) in methods, path

    @pytest.mark.skipif(
        not ((ROOT / '.git').exists()),
        reason='Tracked documents require a Git checkout',
    )
    def test_contents_labels(self: Self) -> None:
        """Compare opening contents links with the rendered section titles."""
        from markdown_it import MarkdownIt
        from markdown_it.token import Token

        def visible(
            token: Token,
        ) -> str:
            """
            Extract visible label text from Markdown tokens.

            Parameters
            ----------
            token : Token
                Parsed Markdown token with inline children.

            Returns
            -------
            str
                Displayed label without markup.
            """
            return ''.join(
                child.content
                for child in token.children or []
                if child.type in ('text', 'code_inline')
            )

        # Popo resolves anchors for hash-prefixed headings. Disable underlined
        # headings so a YAML front matter delimiter cannot turn metadata into one.
        parser = MarkdownIt('commonmark').disable('lheading')
        for name in tracked_markdown():
            tokens = parser.parse((ROOT / name).read_text(encoding='utf8'))
            headings = heading_targets(
                visible(tokens[i + 1])
                for i, token in enumerate(tokens)
                if token.type == 'heading_open'
            )
            # MODEL places contents lists before the first section. Later
            # cross-references can use their own descriptive link text.
            for i, token in enumerate(tokens):
                if token.type == 'heading_open' and token.tag != 'h1':
                    break
                if (
                    token.type != 'inline'
                    or i < 2
                    or tokens[i - 2].type != 'list_item_open'
                ):
                    continue
                children = token.children or []
                if (
                    not children
                    or children[0].type != 'link_open'
                    or children[-1].type != 'link_close'
                ):
                    continue
                target = children[0].attrGet('href')
                if isinstance(target, str) and target.startswith('#'):
                    anchor = unquote(target[1:]).lower()
                    with self.subtests.test(file=name, target=target):
                        assert anchor in headings
                        assert visible(token) == headings[anchor]

    def test_domain_dependencies(self: Self) -> None:
        """Match documented dependencies to imports, including local ones."""
        from .test_m_architecture import targets

        files = {
            '.'.join(path.relative_to(ROOT).with_suffix('').parts).removesuffix(
                '.__init__',
            ): path
            for path in (ROOT / 'modellang_core').rglob('*.py')
        }
        modules = set(files)
        dependencies = {}
        for name, path in files.items():
            package = name if path.stem == '__init__' else name.rpartition('.')[0]
            dependencies[name] = {
                target
                for node in ast.walk(ast.parse(path.read_bytes()))
                if isinstance(node, (ast.Import, ast.ImportFrom))
                for target in targets(node, package, modules) & modules
            }

        guide = ROOT / 'docs/architecture/domain-subpackages.md'
        text = guide.read_text(encoding='utf8')
        table = text.partition('## Dependencies and Compatibility')[2]
        rows = table.partition('\n### ')[0].splitlines()
        entries = [
            row.split('|') for row in rows if row.startswith('| `modellang_core.')
        ]
        assert entries
        for _, module, _, direct, reverse, _ in entries:
            name = module.strip(' `')
            consumers = {
                source
                for source, imports in dependencies.items()
                if name in imports and source != 'modellang_core'
            }
            for cell, expected in ((direct, dependencies[name]), (reverse, consumers)):
                if cell == reverse and name in {
                    'modellang_core.logic.horn',
                    'modellang_core.logic.proofs.prover',
                }:
                    continue  # High-fan-in engines summarize consumers in prose.
                with self.subtests.test(module=name, column=cell):
                    documented = set()
                    for label in re.findall(r'`([\w.]+)`', cell):
                        matches = {m for m in modules if m.endswith('.' + label)}
                        if f'modellang_core.{label}' in matches:
                            matches = {f'modellang_core.{label}'}
                        assert len(matches) == 1, (label, matches)
                        documented.update(matches)
                    assert documented == expected

    def test_domain_guides(self: Self) -> None:
        """Index every guide once under its topic or Python subpackage."""
        docs = ROOT / 'docs'
        index = (docs / 'README.md').read_text(encoding='utf8')
        section = index.partition('## Domain and Subsystem Guides\n')[2]
        table = section.partition('\n## ')[0]
        rows = re.findall(r'^\| `(\w+)` \| (.+) \|$', table, re.MULTILINE)
        packages = (ROOT / 'modellang_core').glob('*/__init__.py')
        assert sorted(name for name, _ in rows) == sorted(
            path.parent.name for path in packages
        )
        links = {
            label.casefold(): docs / target
            for label, target in re.findall(
                r'^\[([^\]]+)\]: (\S+)$',
                index,
                re.MULTILINE,
            )
        }
        topics = re.findall(r'^\| ([A-Za-z]+) \| (\[.+) \|$', table, re.MULTILINE)
        indexed: list[str] = []
        for name, cell in [*topics, *rows]:
            folder = docs / name.casefold().replace('_', '-')
            guides = sorted(folder.rglob('*.md'))
            assert guides, folder
            labels = re.findall(r'\[([^\]]+)\]', cell)
            assert sorted(links[label.casefold()] for label in labels) == guides
            indexed.extend(path.relative_to(ROOT).as_posix() for path in guides)
        assert sorted(indexed) == sorted(GUIDES)

    def test_domain_inventory(self: Self) -> None:
        """Match each domain row and its links to the sorted package files."""
        check_domain_inventory(
            ROOT / 'modellang_core',
            (ROOT / 'docs/source-inventory.md').read_text(encoding='utf-8'),
        )

    def test_domain_suite_commands(self: Self) -> None:
        """Check that every package has a runnable test selection."""
        layout = (ROOT / 'tests/README.md').read_text(encoding='utf8')
        section = layout.partition('### Domain Suites\n')[2].partition('\n##')[0]
        rows = re.findall(
            r'^\| `(\w+)` \| [^|]+ \| `python -m pytest ([^`]+)` \|$',
            section,
            re.MULTILINE,
        )
        packages = (ROOT / 'modellang_core').glob('*/__init__.py')
        assert sorted(name for name, _ in rows) == sorted(
            path.parent.name for path in packages
        )
        for name, arguments in rows:
            selected = arguments.split()
            for path in selected:
                assert (ROOT / path).exists(), path
            for layer in ('unit', 'integration'):
                suite = f'tests/{layer}/{name}'
                if (ROOT / suite).is_dir():
                    assert suite in selected, suite

    def test_duplicate_heading_targets(self: Self) -> None:
        """Preserve punctuation in labels and skip occupied suffixes."""
        assert heading_targets(['CI/CD', 'CICD-1', 'CI/CD?', 'Build & Test']) == {
            'cicd': 'CI/CD',
            'cicd-1': 'CICD-1',
            'cicd-2': 'CI/CD?',
            'build--test': 'Build & Test',
        }

    def test_generated_github_headings(self: Self) -> None:
        """
        Apply the Markdown title policy to headings GitHub builds from YAML.
        """
        import tomllib

        import yaml  # type: ignore[import-untyped]
        from popo.checks.docs_style import heading_errors

        config = tomllib.loads((ROOT / 'pyproject.toml').read_text(encoding='utf8'))
        brands = set(config['tool']['popo']['docs-style']['brands'])
        github = ROOT / '.github'
        release = github / 'release.yml'
        notes = yaml.load(release.read_text(encoding='utf8'), Loader=yaml.BaseLoader)
        for category in notes['changelog']['categories']:
            title = category['title']
            with self.subtests.test(file=release.name, title=title):
                assert heading_errors(f'## {title}', brands=brands) == []

        for path in (github / 'ISSUE_TEMPLATE').glob('*.yml'):
            if path.name == 'config.yml':
                continue
            form = yaml.load(path.read_text(encoding='utf8'), Loader=yaml.BaseLoader)
            for field in form['body']:
                attributes = field['attributes']
                if field['type'] == 'markdown':
                    markdown = attributes['value']
                else:
                    markdown = f'### {attributes['label']}'
                with self.subtests.test(
                    file=path.name,
                    field=field.get('id', field['type']),
                ):
                    assert heading_errors(markdown, brands=brands) == []

    @pytest.mark.skipif(
        not (ROOT / '.git').exists(),
        reason='Tracked documents require a Git checkout',
    )
    def test_model_examples(
        self: Self,
        tmp_path: Path,
    ) -> None:
        """
        Validate complete MODEL examples with file-based import resolution.

        Parameters
        ----------
        tmp_path : Path
            Isolated directory for the examples.
        """
        from markdown_it import MarkdownIt

        parser = MarkdownIt('commonmark')
        for name in tracked_markdown():
            tokens = parser.parse((ROOT / name).read_text(encoding='utf8'))
            for token in tokens:
                if token.type != 'fence':
                    continue
                if token.info.strip() != 'model' and not re.search(
                    r'^ontology:',
                    token.content,
                    re.MULTILINE,
                ):
                    continue
                assert token.map is not None
                line = token.map[0] + 1
                with self.subtests.test(file=name, line=line):
                    assert token.info.strip() == 'model'
                    directory = tmp_path / name / str(line)
                    directory.mkdir(parents=True)
                    example = directory / 'example.model'
                    if name == Path('docs/analogy/README.md'):
                        for source in ('ecology.model', 'education.model'):
                            shutil.copy(ROOT / 'examples/analogy' / source, directory)
                    elif name == Path('docs/distribution/README.md'):
                        for project in ('base', 'geometry'):
                            path = Path('projects') / project
                            shutil.copytree(ROOT / path, directory / path)
                        workshop = directory / 'workshop'
                        example = workshop / 'src/main.model'
                        example.parent.mkdir(parents=True)
                        manifest = next(
                            item.content
                            for item in tokens
                            if item.type == 'fence'
                            and item.info.strip() == 'toml'
                            and item.content.startswith('[package]')
                        )
                        (workshop / 'model.toml').write_text(manifest, encoding='utf8')
                    example.write_text(token.content, encoding='utf8')
                    if name == Path('docs/distribution/README.md'):
                        cli_output('lock', directory / 'workshop', '--offline')
                    assert v1.check(file=example)['valid']
                    cli_output('run', example)

    def test_nested_domain_inventory(
        self: Self,
        tmp_path: Path,
    ) -> None:
        """
        Distinguish repeated filenames and reject stale nested references.

        Parameters
        ----------
        tmp_path : Path
            Isolated package tree.
        """
        core = tmp_path / 'modellang_core'
        nested = core / 'logic' / 'proofs'
        nested.mkdir(parents=True)
        for package in (nested.parent, nested):
            (package / '__init__.py').touch()
            (package / 'search.py').touch()
        text = """### Domain Implementations

| Package | Implementation files |
| --- | --- |
| [`modellang_core.logic`][logic package] | [search.py] |
| [`modellang_core.logic.proofs`][logic.proofs package] | [search.py][logic.proofs.search.py] |

[logic package]: ../modellang_core/logic/__init__.py
[logic.proofs package]: ../modellang_core/logic/proofs/__init__.py
[logic.proofs.search.py]: ../modellang_core/logic/proofs/search.py
[search.py]: ../modellang_core/logic/search.py
"""
        check_domain_inventory(core, text)
        for invalid in (
            text + '[old.py]: ../modellang_core/logic/old.py\n',
            text + '[search.py]: ../modellang_core/logic/search.py\n',
            text.replace('proofs/search.py', 'search.py'),
            text.replace('[logic.proofs package]:', '[missing]:'),
        ):
            with pytest.raises(AssertionError, match='reference definitions'):
                check_domain_inventory(core, invalid)
        (nested / 'solver.py').touch()
        with pytest.raises(AssertionError, match='inventory rows'):
            check_domain_inventory(core, text)
        (nested / '__init__.py').unlink()
        with pytest.raises(AssertionError, match='Missing package initializer'):
            check_domain_inventory(core, text)

    def test_package_exports(self: Self) -> None:
        """Match the API guide's export table to the Python package."""
        guide = (ROOT / 'docs/api/README.md').read_text(encoding='utf8')
        section = guide.partition('### Package Exports\n')[2].partition('\n### ')[0]
        names = [
            name
            for row in section.splitlines()
            if row.startswith('|')
            for name in re.findall(r'`(\w+)`', row)
        ]
        assert sorted(names) == sorted(modellang_core.__all__)

    def test_pypi_links(self: Self) -> None:
        """Resolve package links against files on the intended main branch."""
        from markdown_it import MarkdownIt

        text = (ROOT / 'docs/PYPI.md').read_text(encoding='utf8')
        targets = {
            str(child.attrGet('href' if child.type == 'link_open' else 'src'))
            for token in MarkdownIt().parse(text)
            for child in token.children or []
            if child.type in ('link_open', 'image')
        }
        prefix = 'https://github.com/Dagitali/model/blob/main/'
        assert prefix + 'MANUAL.md' in targets
        for target in targets:
            with self.subtests.test(target=target):
                assert target.startswith(prefix)
                path = unquote(target.removeprefix(prefix).partition('#')[0])
                assert (ROOT / path).is_file(), path

    def test_release_badge(self: Self) -> None:
        """Match the README badge to the first documented release."""
        readme = (ROOT / 'README.md').read_text(encoding='utf8')
        archive = (ROOT / 'docs/releases/README.md').read_text(encoding='utf8')
        latest = re.search(r'^- \[MODEL v([^\]]+)\]', archive, re.MULTILINE)
        assert latest is not None
        version = latest[1].replace('-', '--')
        assert '[![Release][release badge]][release notes archive]' in readme
        assert '[release notes archive]: docs/releases/README.md' in readme.splitlines()
        badge = f'https://img.shields.io/badge/release-{version}-blue.svg'
        assert f'[release badge]: {badge}' in readme.splitlines()

    def test_release_indexes(self: Self) -> None:
        """Check staged Markdown indexes against their dated release notes."""
        render_records(ROOT, read_version(ROOT), check=True)

    @pytest.mark.skipif(
        not (ROOT / '.git').exists(),
        reason='Tracked documents require a Git checkout',
    )
    def test_root_documents(self: Self) -> None:
        """Match root documents to the guide index and source archive."""
        tracked = sorted(p.name for p in tracked_markdown() if p.parent == Path('.'))
        assert tracked == sorted(ROOT_DOCUMENTS)
        index = (ROOT / 'docs/README.md').read_text(encoding='utf8')
        linked = re.findall(r'^\[.+?\]: \.\./([^/\s]+\.md)(?:#\S+)?$', index, re.M)
        assert sorted(set(linked)) == tracked

    def test_root_module_inventory(self: Self) -> None:
        """Account for each shared module once in the architecture map."""
        guide = ROOT / 'docs/architecture/domain-subpackages.md'
        section = guide.read_text(encoding='utf-8').partition(
            '## Modules That Stay at the Top Level\n',
        )[2]
        rows = section.partition('\n## ')[0].splitlines()
        stems = [
            stem
            for row in rows
            if row.startswith('| ')
            for stem in re.findall(r'`(\w+)`', row.split('|')[2])
        ]
        core = ROOT / 'modellang_core'
        assert sorted(stems) == sorted(path.stem for path in core.glob('*.py'))


# !SECTION
