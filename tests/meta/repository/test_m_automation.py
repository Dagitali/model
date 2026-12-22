"""Verify the local and hosted quality gates without executing workflows."""

from unittest import TestCase

from . import ROOT


class AutomationTests(TestCase):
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
