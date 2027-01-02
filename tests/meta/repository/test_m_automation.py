"""
:mod:`tests.meta.repository.test_m_automation` module.

Check local hooks and hosted quality gates.

Notes
-----
Inspect configuration and documentation without executing workflows.
"""

import re
from importlib.util import find_spec
from typing import Self

import pytest

from tests.support.subtests import SubtestSuite

from . import ROOT

# SECTION: PROTECTED FUNCTIONS


def _check_hook_pins(source: str) -> None:
    """
    Require full Git commit IDs for remote pre-commit repositories.

    Parameters
    ----------
    source : str
        Pre-commit configuration in YAML.

    Raises
    ------
    AssertionError
        If a remote revision is missing or is not a full commit ID.
    """
    import yaml  # type: ignore[import-untyped]

    for entry in yaml.safe_load(source)['repos']:
        repo = entry['repo']
        if repo in ('local', 'meta'):
            continue
        revision = entry.get('rev')
        assert isinstance(revision, str) and re.fullmatch('[0-9a-f]{40}', revision), (
            f'{repo} requires a full 40-character commit SHA, got {revision!r}'
        )


# !SECTION


# SECTION: TESTS


class TestAutomation(SubtestSuite):
    """Check local hooks and hosted quality gates."""

    @pytest.mark.skipif(not find_spec('yaml'), reason='Requires PyYAML')
    def test_hook_pins(self: Self) -> None:
        """Check every active remote hook without contacting its upstream."""
        _check_hook_pins((ROOT / '.pre-commit-config.yaml').read_text(encoding='utf8'))

    @pytest.mark.skipif(not find_spec('yaml'), reason='Requires PyYAML')
    @pytest.mark.parametrize('revision', ['main', 'v1.2.3', 'abcdef1', 'g' * 40, None])
    def test_mutable_hook_revisions(
        self: Self,
        revision: str | None,
    ) -> None:
        """
        Reject tags, branches, abbreviated hashes, and missing revisions.

        Parameters
        ----------
        revision : str or None
            Invalid reference or an omitted revision.
        """
        config = 'repos:\n  - repo: local\n  - repo: meta\n  - repo: example/hook\n'
        if revision is not None:
            config += f'    rev: {revision}  # frozen: v1.2.3\n'
        with pytest.raises(AssertionError, match='example/hook requires a full'):
            _check_hook_pins(config)

    def test_pre_commit(self: Self) -> None:
        """Check the configured hooks and repository guardrails."""
        hooks = (ROOT / '.pre-commit-config.yaml').read_text(encoding='utf8')
        for target in (
            'check-hook-pins',
            'guardrails',
            'check-pre-commit',
            'check-pre-push',
        ):
            assert 'entry: make ' + target + '\n' in hooks

    @pytest.mark.skipif(
        not find_spec('yaml'),
        reason='Hook configuration checks require the quality group',
    )
    def test_protected_branch_hook(self: Self) -> None:
        """Keep direct commits off the two integration branches."""
        import yaml  # type: ignore[import-untyped]

        config = yaml.safe_load(
            (ROOT / '.pre-commit-config.yaml').read_text(encoding='utf8'),
        )
        (hook,) = (
            hook
            for repo in config['repos']
            for hook in repo['hooks']
            if hook['id'] == 'no-commit-to-branch'
        )
        assert hook['args'] == ['--branch', 'develop', '--branch', 'main']
        assert 'pre-commit' in hook.get('stages', config['default_stages'])

    def test_public_documentation(self: Self) -> None:
        """
        Verify the public guides and their links in the documentation index.
        """
        index = (ROOT / 'docs/README.md').read_text(encoding='utf8')
        guides = ('api/README.md', 'tutorials/README.md', 'python-style.md')
        for name in guides:
            assert (ROOT / 'docs' / name).is_file()

        if find_spec('markdown_it') is None:
            # Runtime-only environments lack the quality group's Markdown parser.
            for name in guides:
                assert f']({name})' in index or f']: {name}\n' in index, name
            return

        from markdown_it import MarkdownIt

        targets = {
            child.attrGet('href')
            for token in MarkdownIt('commonmark').enable('table').parse(index)
            for child in token.children or []
            if child.type == 'link_open'
        }
        for name in guides:
            assert name in targets

    @pytest.mark.skipif(
        not find_spec('yaml'),
        reason='Issue templates require the quality group',
    )
    def test_security_reporting(self: Self) -> None:
        """Route sensitive reports to the security policy from each form."""
        import yaml

        forms = ROOT / '.github/ISSUE_TEMPLATE'
        config = yaml.safe_load((forms / 'config.yml').read_text(encoding='utf8'))
        policy = 'https://github.com/Dagitali/model/security/policy'
        assert policy in [link['url'] for link in config['contact_links']]
        for name in ('bug.yml', 'feature.yml'):
            with self.subtests.test(form=name):
                form = yaml.safe_load((forms / name).read_text(encoding='utf8'))
                assert policy in form['body'][0]['attributes']['value']

    def test_workflows(self: Self) -> None:
        """Check workflow commands against the local quality gates."""
        workflows = ROOT / '.github/workflows'
        for workflow in ('pr', 'ci'):
            text = (workflows / f'{workflow}.yml').read_text(encoding='utf8')
            assert 'make guardrails' in text
            assert 'make typecheck' in text
            assert 'secrets: inherit' not in text
        for workflow in ('ci', 'cd', 'deployment-test'):
            text = (workflows / f'{workflow}.yml').read_text(encoding='utf8')
            assert 'tools/test_dist.py dist' in text
            for job in text.split('\n    steps:'):
                if 'tools/test_dist.py' in job:
                    before_install = job.split('tools/test_dist.py', 1)[0]
                    assert re.search(
                        r'uvx twine@[\d.]+ check --strict ',
                        before_install,
                    )
            if workflow == 'ci':
                assert 'tools/test_dist.py dist --check-types' in text


# !SECTION
