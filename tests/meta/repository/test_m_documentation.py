"""
:mod:`tests.meta.repository.test_m_documentation` module.

Check Markdown headers and navigation.

Notes
-----
Compare contents labels with visible headings and account for duplicate
anchors.
"""

import re
import subprocess
from collections.abc import Iterable
from importlib.util import find_spec
from pathlib import Path
from typing import Self
from urllib.parse import unquote

import pytest

from tests.support.subtests import SubtestSuite
from tools.release_policy import read_version
from tools.release_records import render_records

from . import ROOT

# SECTION: FUNCTIONS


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
    """Check heading anchors, link targets, and contents entries."""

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

    def test_domain_inventory(self: Self) -> None:
        """Match each domain row and its links to the sorted package files."""
        text = (ROOT / 'docs/source-inventory.md').read_text(encoding='utf-8')
        section = text.split('### Domain Implementations\n', 1)[1].split('\n## ', 1)[0]
        rows = [line for line in section.splitlines() if line.startswith('| ')][2:]
        definitions = re.findall(r'(?m)^\[([^\]]+)\]:\s+(\S+)', text)
        packages = sorted((ROOT / 'modellang_core').glob('*/__init__.py'))
        assert len(rows) == len(packages)
        for row, init in zip(rows, packages, strict=True):
            domain = init.parent.name
            label = f'{domain} package'
            files = sorted(path for path in init.parent.glob('*.py') if path != init)
            links = ', '.join(f'[{path.name}]' for path in files)
            assert row == f'| [`modellang_core.{domain}`][{label}] | {links} |'
            for path in [init, *files]:
                name = label if path == init else path.name
                target = path.relative_to(ROOT).as_posix()
                links_for_name = [url for key, url in definitions if key == name]
                assert links_for_name == [f'../{target}'], name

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


# !SECTION
