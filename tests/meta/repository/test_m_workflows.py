"""Check GitHub Actions job boundaries without executing workflow steps."""

from importlib.util import find_spec
from typing import Any
from unittest import TestCase, skipUnless

from . import ROOT


def workflow(
    name: str,
) -> dict[str, Any]:
    """Read a workflow while preserving keys like on and string-valued inputs."""
    import yaml

    path = ROOT / '.github/workflows' / f'{name}.yml'
    return yaml.load(path.read_text(encoding='utf8'), Loader=yaml.BaseLoader)


@skipUnless(find_spec('yaml'), 'Workflow checks require the quality group')
class WorkflowTests(TestCase):
    def test_gitflow_triggers(self) -> None:
        """Keep PR and queue coverage aligned with the GitFlow push checks."""
        gates = workflow('pr')
        branches = gates['on']['push']['branches']
        for prefix in ('feature', 'bugfix', 'release', 'hotfix', 'chore', 'ci', 'docs'):
            self.assertIn(f'**/{prefix}/**', branches)
        self.assertTrue({'main', 'develop'} <= set(branches))
        for document in (gates, workflow('ci')):
            for event in ('pull_request', 'merge_group'):
                self.assertCountEqual(
                    document['on'][event]['branches'], ['main', 'develop']
                )
        self.assertIn('edited', gates['on']['pull_request']['types'])
        guard = gates['jobs']['guard']
        self.assertEqual(guard['permissions'], {})
        for step in guard['steps']:
            self.assertNotIn('actions/checkout@', step.get('uses', ''))
        for job in ('release-records', 'check'):
            self.assertEqual(gates['jobs'][job]['permissions'], {'contents': 'read'})

    def test_disposable_installation(self) -> None:
        """Keep manual installation coverage aligned with the CI platform matrix."""
        document = workflow('deployment-test')
        self.assertEqual(set(document['on']), {'workflow_dispatch'})
        self.assertEqual(document['permissions'], {})
        job = document['jobs']['install-test']
        self.assertEqual(job['permissions'], {'contents': 'read'})
        matrix = job['strategy']['matrix']
        self.assertEqual(matrix, workflow('ci')['jobs']['test']['strategy']['matrix'])
        self.assertCountEqual(
            matrix['os'], ['ubuntu-latest', 'macos-latest', 'windows-latest']
        )
        self.assertCountEqual(matrix['python-version'], ['3.10', '3.13', '3.14'])
        self.assertIn(
            'python tools/test_dist.py dist', [s.get('run') for s in job['steps']]
        )

    def test_delivery_permissions(self) -> None:
        """Reserve release creation and index uploads for separate environments."""
        document = workflow('cd')
        self.assertEqual(document['permissions'], {})
        inputs = document['on']['workflow_dispatch']['inputs']
        self.assertEqual(inputs['publish']['default'], 'false')
        self.assertEqual(inputs['release_tag']['required'], 'true')
        jobs = document['jobs']
        self.assertIn('release', jobs['pypi']['needs'])
        self.assertIn("needs.release.result == 'success'", jobs['pypi']['if'])
        expected = {
            'release': {'contents': 'write'},
            'testpypi': {'id-token': 'write'},
            'pypi': {'contents': 'read', 'id-token': 'write'},
        }
        for name, permissions in expected.items():
            with self.subTest(job=name):
                job = jobs[name]
                self.assertEqual(job['permissions'], permissions)
                environment = job['environment']
                if isinstance(environment, dict):
                    environment = environment['name']
                self.assertEqual(environment, name)
                self.assertIn('build', job['needs'])
        self.assertEqual(jobs['verify-index']['permissions'], {})
        for name in ('select-release', 'build'):
            self.assertEqual(jobs[name]['permissions'], {'contents': 'read'})
