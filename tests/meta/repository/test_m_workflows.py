"""
:mod:`tests.meta.repository.test_m_workflows` module.

Check GitHub Actions workflow boundaries.

Notes
-----
Inspect triggers, installation steps and publication permissions offline.
"""

import tomllib
from importlib.util import find_spec
from typing import Any
from unittest import TestCase, skipUnless

from . import ROOT

# SECTION: FUNCTIONS


def workflow(
    name: str,
) -> dict[str, Any]:
    """
    Read a workflow without coercing keys or identifiers.

    Parameters
    ----------
    name : str
        Identifier to look up or declare.

    Returns
    -------
    dict[str, Any]
        Parsed workflow with preserved key spelling.
    """
    import yaml

    path = ROOT / '.github/workflows' / f'{name}.yml'
    return yaml.load(path.read_text(encoding='utf8'), Loader=yaml.BaseLoader)


# !SECTION


# SECTION: TESTS


@skipUnless(find_spec('yaml'), 'Workflow checks require the quality group')
class WorkflowTests(TestCase):
    """Check GitHub Actions workflow boundaries."""

    def test_contributor_permissions(self) -> None:
        """Keep contributor jobs read-only and free of deployment access."""
        for path in (ROOT / '.github/workflows').glob('*.yml'):
            document = workflow(path.stem)
            if not {'pull_request', 'merge_group'}.intersection(document['on']):
                continue
            with self.subTest(workflow=path.name):
                self.assertEqual(document['permissions'], {})
                self.assertNotRegex(
                    str(document),
                    r'(?i)\bsecrets\s*[.\[]',
                )
            for name, job in document['jobs'].items():
                with self.subTest(workflow=path.name, job=name):
                    self.assertIn(
                        job.get('permissions', {}),
                        ({}, {'contents': 'read'}),
                    )
                    self.assertNotIn('environment', job)
                    self.assertNotIn('secrets', job)
                    for step in job.get('steps', []):
                        if step.get('uses', '').startswith('actions/checkout@'):
                            self.assertEqual(
                                step['with']['persist-credentials'],
                                'false',
                            )

    def test_delivery_permissions(self) -> None:
        """
        Reserve release creation and index uploads for separate environments.
        """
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

    def test_disposable_installation(self) -> None:
        """
        Keep manual installation coverage aligned with the CI platform matrix.
        """
        document = workflow('deployment-test')
        self.assertEqual(set(document['on']), {'workflow_dispatch'})
        self.assertEqual(document['permissions'], {})
        job = document['jobs']['install-test']
        self.assertEqual(job['permissions'], {'contents': 'read'})
        matrix = job['strategy']['matrix']
        jobs = workflow('ci')['jobs']
        self.assertEqual(matrix, jobs['test']['strategy']['matrix'])
        boundaries = jobs['test-dependency-boundaries']['strategy']['matrix']
        self.assertCountEqual(
            boundaries['python-version'],
            matrix['python-version'],
        )
        self.assertCountEqual(
            matrix['os'],
            ['ubuntu-latest', 'macos-latest', 'windows-latest'],
        )
        self.assertCountEqual(matrix['python-version'], ['3.13', '3.14'])
        self.assertIn(
            'python tools/test_dist.py dist',
            [s.get('run') for s in job['steps']],
        )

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
                    document['on'][event]['branches'],
                    ['main', 'develop'],
                )
        self.assertIn('edited', gates['on']['pull_request']['types'])
        guard = gates['jobs']['guard']
        self.assertEqual(guard['permissions'], {})
        for step in guard['steps']:
            self.assertNotIn('actions/checkout@', step.get('uses', ''))
        for job in ('release-records', 'check'):
            self.assertEqual(gates['jobs'][job]['permissions'], {'contents': 'read'})

    def test_hosted_policy(self) -> None:
        """Keep the opt-in GitHub audit aligned with the PR gate matrix."""
        config = tomllib.loads((ROOT / 'pyproject.toml').read_text(encoding='utf8'))
        (policy,) = config['tool']['popo']['hosted']['repositories']
        self.assertEqual(policy['name'], 'Dagitali/model')
        self.assertTrue(policy['codeowners'])
        self.assertEqual(
            policy['settings'],
            {
                'private-vulnerability-reporting': True,
                'secret-scanning': True,
                'secret-scanning-push-protection': True,
            },
        )
        jobs = workflow('pr')['jobs']
        check = jobs['check']
        contexts = [jobs['guard']['name'], jobs['release-records']['name']]
        for version in check['strategy']['matrix']['python-version']:
            contexts.append(
                check['name'].replace('${{ matrix.python-version }}', version),
            )
        self.assertEqual(set(policy['branches']), {'main', 'develop'})
        for branch, required in policy['branches'].items():
            with self.subTest(branch=branch):
                self.assertCountEqual(required, contexts)

    def test_publication_inputs(self) -> None:
        """Validate the complete bundle before publication and index checks."""
        jobs = workflow('cd')['jobs']
        for name in ('release', 'testpypi', 'pypi', 'verify-index'):
            with self.subTest(job=name):
                download, verify, *remaining = jobs[name]['steps']
                self.assertTrue(
                    download['uses'].startswith('actions/download-artifact@'),
                )
                self.assertEqual(verify['working-directory'], download['with']['path'])
                self.assertEqual(
                    verify['env']['DIGEST'],
                    '${{ needs.build.outputs.digest }}',
                )
                self.assertEqual(
                    verify['env']['VERSION'],
                    '${{ needs.build.outputs.version }}',
                )
                command = verify['run']
                self.assertIn('echo "$DIGEST  SHA256SUMS" | sha256sum -c -', command)
                self.assertEqual(
                    verify['env']['MODE'],
                    '${{ needs.select-release.outputs.mode }}',
                )
                self.assertIn('sha256sum "${files[@]}" | cmp - SHA256SUMS', command)
                self.assertIn(
                    'test "${#entries[@]}" -eq "$((${#files[@]} + 1))"',
                    command,
                )
                self.assertIn(
                    'release) files+=("./model-language-$VERSION.vsix" "./dagitali-model-$VERSION.tgz")',
                    command,
                )
                self.assertIn('modellang_core-$VERSION-py3-none-any.whl', command)
                self.assertIn('modellang_core-$VERSION.tar.gz', command)
                if name in ('testpypi', 'pypi'):
                    self.assertEqual(
                        remaining[0]['run'].splitlines(),
                        [
                            'mkdir packages',
                            'cp -- "dist/modellang_core-$VERSION-py3-none-any.whl" '
                            '"dist/modellang_core-$VERSION.tar.gz" packages/',
                        ],
                    )
                    self.assertEqual(remaining[-1]['with']['packages-dir'], 'packages/')

    def test_publication_routes(self) -> None:
        """
        Keep development pushes and production uploads on separate indexes.
        """
        jobs = workflow('cd')['jobs']
        development = jobs['testpypi']
        self.assertCountEqual(development['needs'], ['select-release', 'build'])
        self.assertEqual(
            development['if'],
            "github.event_name == 'push' && github.ref == 'refs/heads/develop' && "
            "needs.select-release.outputs.mode == 'develop'",
        )
        self.assertIn(
            "needs.select-release.outputs.mode == 'release'",
            jobs['pypi']['if'],
        )
        for job, host in (('testpypi', 'test.pypi.org'), ('pypi', 'upload.pypi.org')):
            with self.subTest(job=job):
                upload = jobs[job]['steps'][-1]
                self.assertEqual(
                    upload['with']['repository-url'],
                    f'https://{host}/legacy/',
                )

    def test_quality_setup(self) -> None:
        """Require verified quality tools before source checks and builds."""
        for name, job, command in (
            ('pr', 'check', 'make lint'),
            ('ci', 'guardrails', 'make guardrails'),
            ('ci', 'artifacts', 'make build'),
            ('cd', 'build', 'make check'),
        ):
            with self.subTest(workflow=name, job=job):
                steps = workflow(name)['jobs'][job]['steps']
                commands = [
                    step['run']
                    for step in steps
                    if 'run' in step
                    and 'if' not in step
                    and 'continue-on-error' not in step
                ]
                self.assertLess(commands.index('make setup'), commands.index(command))

    def test_release_bundle(self) -> None:
        """
        Check the wheel environment before inventory and limit upload scope.
        """
        steps = workflow('cd')['jobs']['build']['steps']
        upload = next(
            s for s in steps if s.get('uses', '').startswith('actions/upload-artifact@')
        )
        self.assertCountEqual(
            upload['with']['path'].splitlines(),
            [
                'dist/*.tar.gz',
                'dist/*.whl',
                'dist/*.vsix',
                'dist/*.tgz',
                'dist/python-sbom.json',
                'dist/SHA256SUMS',
            ],
        )
        commands = '\n'.join(s.get('run', '') for s in steps[: steps.index(upload)])
        runtime = '"$RUNNER_TEMP/runtime/bin/python"'
        install = commands.index(f'uv pip install --python {runtime} dist/*.whl')
        check = commands.index(f'uv pip check --python {runtime}')
        inventory = commands.index('cyclonedx-py environment')
        self.assertLess(install, check)
        self.assertLess(check, inventory)
        self.assertIn(runtime, commands[inventory:])
        self.assertIn(
            '--validate --output-file dist/python-sbom.json',
            commands[inventory:],
        )
        self.assertIn(
            'sha256sum ./*.whl ./*.tar.gz "${clients[@]}" ./python-sbom.json > SHA256SUMS',
            commands[inventory:],
        )

    def test_runtime_inventory(self) -> None:
        """Keep the SBOM generator outside the installed runtime."""
        document = workflow('sbom')
        for event in ('push', 'pull_request'):
            self.assertCountEqual(
                document['on'][event]['branches'],
                ['main', 'develop'],
            )
        self.assertIn('workflow_dispatch', document['on'])
        steps = document['jobs']['generate']['steps']
        setup = next(
            s
            for s in steps
            if s.get('uses') == './.github/actions/setup-python-project'
        )
        self.assertEqual(setup['with']['editable'], 'false')
        inventory = next(
            s['run'] for s in steps if 'cyclonedx-py environment' in s.get('run', '')
        )
        self.assertIn('uvx --from', inventory)
        self.assertIn('.venv/bin/python --pyproject pyproject.toml', inventory)
        self.assertIn('--validate', inventory)

    def test_source_checks_on_each_quality_python(self) -> None:
        """Keep the same source checks active on both quality interpreters."""
        job = workflow('pr')['jobs']['check']
        self.assertCountEqual(
            job['strategy']['matrix']['python-version'],
            ['3.13', '3.14'],
        )
        commands = {
            step['run']
            for step in job['steps']
            if 'run' in step and 'if' not in step and 'continue-on-error' not in step
        }
        for target in ('lint', 'guardrails', 'typecheck', 'conformance', 'coverage'):
            self.assertIn(f'make {target}', commands)

    def test_stable_client_artifacts(self) -> None:
        """Check client builds, smoke tests and GitHub release assets."""
        jobs = workflow('cd')['jobs']
        steps = jobs['build']['steps']
        build = next(s for s in steps if s.get('id') == 'distributions')
        bundle = next(s for s in steps if s.get('id') == 'bundle')
        for step in (build, bundle):
            self.assertEqual(
                step['env']['MODE'],
                '${{ needs.select-release.outputs.mode }}',
            )
            self.assertIn('if [[ "$MODE" == release ]]; then', step['run'])
        self.assertIn('make build', build['run'])
        self.assertIn('uv build', build['run'])
        self.assertIn('check --strict dist/*.whl dist/*.tar.gz', build['run'])
        smoke = next(s for s in steps if '@dagitali/model/v1' in s.get('run', ''))
        self.assertEqual(smoke['if'], "needs.select-release.outputs.mode == 'release'")
        self.assertLess(steps.index(build), steps.index(smoke))
        self.assertLess(steps.index(smoke), steps.index(bundle))
        self.assertIn('npm install --offline --ignore-scripts', smoke['run'])
        self.assertIn('clients=()', bundle['run'])
        self.assertIn(
            'clients=("./model-language-$VERSION.vsix" "./dagitali-model-$VERSION.tgz")',
            bundle['run'],
        )
        publish = jobs['release']['steps'][-1]['run'].split('gh release create', 1)[1]
        self.assertIn(
            './*.whl ./*.tar.gz ./*.vsix ./*.tgz python-sbom.json SHA256SUMS',
            publish,
        )


# !SECTION
