"""
:mod:`tests.meta.repository.test_m_automation` module.

Check local hooks and hosted quality gates.

Notes
-----
Inspect configuration and documentation without executing workflows.
"""

from importlib.util import find_spec
from unittest import TestCase, skipUnless

from . import ROOT

# SECTION: TESTS


class AutomationTests(TestCase):
    """Check local hooks and hosted quality gates."""

    def test_pre_commit(self) -> None:
        """Check the configured hooks and repository guardrails."""
        hooks = (ROOT / '.pre-commit-config.yaml').read_text(encoding='utf8')
        for target in ('guardrails', 'check-pre-commit', 'check-pre-push'):
            self.assertIn('entry: make ' + target + '\n', hooks)

    @skipUnless(
        find_spec('yaml'),
        'Hook configuration checks require the quality group',
    )
    def test_protected_branch_hook(self) -> None:
        """Keep direct commits off the two integration branches."""
        import yaml

        config = yaml.safe_load(
            (ROOT / '.pre-commit-config.yaml').read_text(encoding='utf8'),
        )
        (hook,) = (
            hook
            for repo in config['repos']
            for hook in repo['hooks']
            if hook['id'] == 'no-commit-to-branch'
        )
        self.assertEqual(hook['args'], ['--branch', 'develop', '--branch', 'main'])
        self.assertIn('pre-commit', hook.get('stages', config['default_stages']))

    @skipUnless(find_spec('yaml'), 'Issue templates require the quality group')
    def test_security_reporting(self) -> None:
        """Route sensitive reports to the security policy from each form."""
        import yaml

        forms = ROOT / '.github/ISSUE_TEMPLATE'
        config = yaml.safe_load((forms / 'config.yml').read_text(encoding='utf8'))
        policy = 'https://github.com/Dagitali/model/security/policy'
        self.assertIn(policy, [link['url'] for link in config['contact_links']])
        for name in ('bug.yml', 'feature.yml'):
            with self.subTest(form=name):
                form = yaml.safe_load((forms / name).read_text(encoding='utf8'))
                self.assertIn(policy, form['body'][0]['attributes']['value'])

    def test_workflows(self) -> None:
        """Check workflow commands against the local quality gates."""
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
                        before_install,
                        r'uvx twine@[\d.]+ check --strict ',
                    )
            if workflow == 'ci':
                self.assertIn('tools/test_dist.py dist --check-types', text)

    def test_public_documentation(self) -> None:
        """
        Verify the public guides and their links in the documentation index.
        """
        index = (ROOT / 'docs/README.md').read_text(encoding='utf8')
        guides = ('api/README.md', 'tutorials/README.md', 'python-style.md')
        for name in guides:
            self.assertTrue((ROOT / 'docs' / name).is_file())

        if find_spec('markdown_it') is None:
            # Runtime-only environments lack the quality group's Markdown parser.
            for name in guides:
                self.assertTrue(f']({name})' in index or f']: {name}\n' in index, name)
            return

        from markdown_it import MarkdownIt

        targets = {
            child.attrGet('href')
            for token in MarkdownIt('commonmark').enable('table').parse(index)
            for child in token.children or []
            if child.type == 'link_open'
        }
        for name in guides:
            self.assertIn(name, targets)


# !SECTION
