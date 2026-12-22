"""Verify the local and hosted quality gates without executing workflows."""

from importlib.util import find_spec
from unittest import TestCase, skipUnless

from . import ROOT


class AutomationTests(TestCase):
    @skipUnless(find_spec('popo'), 'Generated heading checks require the quality group')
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

    def test_pre_commit(self) -> None:
        hooks = (ROOT / '.pre-commit-config.yaml').read_text(encoding='utf8')
        for target in ('guardrails', 'check-pre-commit', 'check-pre-push'):
            self.assertIn('entry: make ' + target + '\n', hooks)

    def test_workflows(self) -> None:
        workflows = ROOT / '.github/workflows'
        for workflow in ('pr', 'ci'):
            text = (workflows / f'{workflow}.yml').read_text(encoding='utf8')
            self.assertIn('make guardrails', text)
            self.assertIn('make typecheck', text)
            self.assertNotIn('secrets: inherit', text)
        for workflow in ('ci', 'cd', 'deployment-test'):
            text = (workflows / f'{workflow}.yml').read_text(encoding='utf8')
            self.assertIn('python tools/test_dist.py dist', text)
            for job in text.split('\n    steps:'):
                if 'tools/test_dist.py' in job:
                    before_install = job.split('tools/test_dist.py', 1)[0]
                    self.assertRegex(
                        before_install, r'uvx twine@[\d.]+ check --strict '
                    )
            if workflow == 'ci':
                self.assertIn('tools/test_dist.py dist --check-types', text)

    def test_public_documentation(self) -> None:
        index = (ROOT / 'docs/README.md').read_text(encoding='utf8')
        for name in ('api/README.md', 'tutorials/README.md', 'python-style.md'):
            self.assertIn(f']({name})', index)
            self.assertTrue((ROOT / 'docs' / name).is_file())
