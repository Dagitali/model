"""Check visible GitHub headings and contents labels alongside Popo's link checks."""

import subprocess
from importlib.util import find_spec
from unittest import TestCase, skipUnless

from . import ROOT


@skipUnless(find_spec('popo'), 'Heading checks require the quality group')
class DocumentationTests(TestCase):
    @skipUnless((ROOT / '.git').exists(), 'Tracked documents require a Git checkout')
    def test_contents_labels(self) -> None:
        """Compare opening contents links with the rendered section titles."""
        from markdown_it import MarkdownIt
        from markdown_it.token import Token

        def visible(
            token: Token,
        ) -> str:
            """Read label text without Markdown formatting or link destinations."""
            return ''.join(
                child.content
                for child in token.children or []
                if child.type in ('text', 'code_inline')
            )

        parser = MarkdownIt('commonmark')
        files = subprocess.check_output(
            ['git', 'ls-files', '-z', '--', '*.md'], cwd=ROOT, text=True
        )
        for name in filter(None, files.split('\0')):
            tokens = parser.parse((ROOT / name).read_text(encoding='utf8'))
            headings = {
                visible(tokens[i + 1])
                for i, token in enumerate(tokens)
                if token.type == 'heading_open'
            }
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
                    with self.subTest(file=name, target=target):
                        self.assertIn(visible(token), headings)

    def test_generated_github_headings(self) -> None:
        """Apply the Markdown title policy to headings GitHub builds from YAML."""
        import tomllib
        import yaml
        from popo.checks.docs_style import heading_errors

        config = tomllib.loads((ROOT / 'pyproject.toml').read_text(encoding='utf8'))
        brands = set(config['tool']['popo']['docs-style']['brands'])
        github = ROOT / '.github'
        release = github / 'release.yml'
        notes = yaml.load(release.read_text(encoding='utf8'), Loader=yaml.BaseLoader)
        for category in notes['changelog']['categories']:
            title = category['title']
            with self.subTest(file=release.name, title=title):
                self.assertEqual(heading_errors(f'## {title}', brands=brands), [])

        for path in (github / 'ISSUE_TEMPLATE').glob('*.yml'):
            if path.name == 'config.yml':
                continue
            form = yaml.load(path.read_text(encoding='utf8'), Loader=yaml.BaseLoader)
            for field in form['body']:
                if field['type'] == 'markdown':
                    continue
                label = field['attributes']['label']
                with self.subTest(file=path.name, label=label):
                    self.assertEqual(heading_errors(f'### {label}', brands=brands), [])
