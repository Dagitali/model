"""
:mod:`tests.meta.repository.test_m_workflows` module.

Check GitHub Actions workflow boundaries.

Notes
-----
Inspect triggers, installation steps, and publication permissions offline.
"""

import hashlib
import json
import os
import re
import shutil
import subprocess
import tomllib
from collections import Counter
from importlib.util import find_spec
from pathlib import Path
from typing import Any, Self

import pytest

from tests.support.subtests import SubtestSuite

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
    import yaml  # type: ignore[import-untyped]

    path = ROOT / '.github/workflows' / f'{name}.yml'
    document = yaml.load(path.read_text(encoding='utf8'), Loader=yaml.BaseLoader)
    assert isinstance(document, dict)
    return document


# !SECTION


# SECTION: TESTS


@pytest.mark.skipif(
    not find_spec('yaml'),
    reason='Workflow checks require the quality group',
)
class TestWorkflow(SubtestSuite):
    """Check GitHub Actions workflow boundaries."""

    @pytest.mark.skipif(
        not shutil.which('jq'),
        reason='Inventory verification requires jq',
    )
    def test_container_inventory(
        self: Self,
        tmp_path: Path,
    ) -> None:
        """
        Reject missing, extra, and stale Python inventory entries.

        Parameters
        ----------
        tmp_path : Path
            Temporary locked package list.
        """
        steps = workflow('security')['jobs']['container-audit']['steps']
        script = next(s['run'] for s in steps if 'convert_report' in s.get('run', ''))
        _, _, query = script.partition('expected.json" \'')
        check, _, _ = query.partition('\' "$RUNNER_TEMP/container-sbom.json"')
        expected = tmp_path / 'expected.json'
        model = {'name': 'modellang-core', 'version': '1.0.0'}
        lib = {'name': 'example', 'version': '2.0.0'}
        expected.write_text(json.dumps([model, lib]), encoding='utf8')
        components = [
            {'type': 'operating-system'},
            dict(model, purl='pkg:pypi/modellang-core@1.0.0'),
            dict(lib, purl='pkg:pypi/example@2.0.0'),
        ]
        for items, valid in (
            (components, True),
            (components[1:], False),
            (components[:-1], False),
            ([*components, components[-1]], False),
            ([*components[:-1], dict(components[-1], version='1.0.0')], False),
        ):
            result = subprocess.run(
                ['jq', '-e', '--slurpfile', 'expected', str(expected), check],
                input=json.dumps({'bomFormat': 'CycloneDX', 'components': items}),
                capture_output=True,
                text=True,
                check=False,
            )
            assert result.returncode == (0 if valid else 1), result.stderr

    def test_container_security(self: Self) -> None:
        """Check wheel locks, image pins, and report retention."""
        policy = workflow('security')
        for image in ('GITLEAKS', 'TRIVY'):
            assert re.fullmatch(r'[^@]+@sha256:[0-9a-f]{64}', policy['env'][image])
        recipe = (ROOT / 'examples/enterprise/Dockerfile').read_text(encoding='utf8')
        assert re.search(r'^FROM python:\S+@sha256:[0-9a-f]{64}$', recipe, re.M)
        assert 'apt-get' not in recipe
        assert '--only-binary=:all:' in recipe
        assert '--network=none' in recipe
        assert 'pip uninstall -y pip' in recipe
        assert '--require-hashes -r /runtime.txt' in recipe
        assert '--no-index --no-deps /wheels/' in recipe
        steps = policy['jobs']['container-audit']['steps']
        commands = '\n'.join(step.get('run', '') for step in steps)
        assert 'uv lock --check' in commands
        assert '--no-hashes' not in commands
        assert '--list-all-pkgs' in commands
        assert 'convert_report --format cyclonedx' in commands
        assert '--severity HIGH,CRITICAL --exit-code 1' in commands
        assert '--container' in commands
        assert 'always()' in steps[-2]['if']
        assert set(steps[-2]['with']['path'].splitlines()) == {
            '${{ runner.temp }}/container-audit.json',
            '${{ runner.temp }}/container-sbom.json',
        }

    def test_contributor_permissions(self: Self) -> None:
        """Keep contributor jobs read-only and free of deployment access."""
        for path in (ROOT / '.github/workflows').glob('*.yml'):
            document = workflow(path.stem)
            if not {'pull_request', 'merge_group'}.intersection(document['on']):
                continue
            with self.subtests.test(workflow=path.name):
                assert document['permissions'] == {}
                assert not re.search(r'(?i)\bsecrets\s*[.\[]', str(document))
            for name, job in document['jobs'].items():
                with self.subtests.test(workflow=path.name, job=name):
                    assert job.get('permissions', {}) in ({}, {'contents': 'read'})
                    assert 'environment' not in job
                    assert 'secrets' not in job
                    for step in job.get('steps', []):
                        if step.get('uses', '').startswith('actions/checkout@'):
                            assert step['with']['persist-credentials'] == 'false'

    def test_delivery_permissions(self: Self) -> None:
        """
        Reserve release creation and index uploads for separate environments.
        """
        document = workflow('cd')
        assert document['permissions'] == {}
        inputs = document['on']['workflow_dispatch']['inputs']
        assert inputs['publish']['default'] == 'false'
        assert inputs['release_tag']['required'] == 'true'
        jobs = document['jobs']
        assert 'release' in jobs['pypi']['needs']
        assert "needs.release.result == 'success'" in jobs['pypi']['if']
        expected = {
            'release': {'contents': 'write'},
            'testpypi': {'id-token': 'write'},
            'pypi': {'contents': 'read', 'id-token': 'write'},
        }
        for name, permissions in expected.items():
            with self.subtests.test(job=name):
                job = jobs[name]
                assert job['permissions'] == permissions
                environment = job['environment']
                if isinstance(environment, dict):
                    environment = environment['name']
                assert environment == name
                assert 'build' in job['needs']
        assert jobs['verify-index']['permissions'] == {}
        for name in ('select-release', 'build'):
            assert jobs[name]['permissions'] == {'contents': 'read'}

    def test_dependency_audits(self: Self) -> None:
        """Fail source checks if an audit fails on a PR or merge group."""
        jobs = workflow('pr')['jobs']
        audits = jobs['dependencies']
        assert audits['uses'] == './.github/workflows/security.yml'
        assert audits['if'] == "github.event_name != 'push'"
        checks = jobs['check']
        assert checks['needs'] == 'dependencies'
        assert checks['if'] == '${{ !cancelled() }}'
        assert checks['strategy']['fail-fast'] == 'false'
        assert 'continue-on-error' not in checks
        gate = checks['steps'][0]
        assert gate['if'] == (
            "always() && github.event_name != 'push' && needs.dependencies.result != 'success'"
        )
        assert 'continue-on-error' not in gate
        assert gate['run'] == 'exit 1'

        policy = workflow('security')
        assert {'workflow_call', 'schedule', 'workflow_dispatch'} <= policy['on'].keys()
        for job in ('audit', 'quality-audit'):
            steps = policy['jobs'][job]['steps']
            commands = '\n'.join(step.get('run', '') for step in steps)
            assert commands.index('uv lock --check') < commands.index('uv export')
            assert 'uv export --frozen' in commands
            assert '--no-deps --disable-pip --strict' in commands
        source = policy['jobs']['source-security']['steps']
        assert source[0]['with']['fetch-depth'] == '0'
        assert any('ruff check --isolated' in step.get('run', '') for step in source)
        for name in ('source-security', 'container-audit'):
            job = policy['jobs'][name]
            assert job['permissions'] == {'contents': 'read'}
            assert 'continue-on-error' not in job
            assert all('continue-on-error' not in step for step in job['steps'])
        for name, command in (
            ('audit', 'pip-audit@'),
            ('quality-audit', 'pip-audit@'),
            ('editor-audit', 'npm audit --package-lock-only --include=dev'),
            ('source-security', '--redact=100'),
        ):
            job = policy['jobs'][name]
            assert job['permissions'] == {'contents': 'read'}
            assert 'if' not in job and 'needs' not in job
            assert 'continue-on-error' not in job
            steps = job['steps']
            (audit,) = (s for s in steps if command in s.get('run', ''))
            assert 'if' not in audit and 'continue-on-error' not in audit
            assert 'always()' in steps[-1]['if']
            assert steps[-1]['uses'].startswith('actions/upload-artifact@')

    def test_dependency_pins(self: Self) -> None:
        """Keep runtime requirement ranges equal across manifests."""
        project = tomllib.loads((ROOT / 'pyproject.toml').read_text(encoding='utf8'))
        requirements = (ROOT / 'requirements.txt').read_text(encoding='utf8')
        assert requirements.splitlines() == project['project']['dependencies']

    def test_disposable_installation(self: Self) -> None:
        """
        Keep manual installation coverage aligned with the CI platform matrix.
        """
        document = workflow('deployment-test')
        assert set(document['on']) == {'workflow_dispatch'}
        assert document['permissions'] == {}
        job = document['jobs']['install-test']
        assert job['permissions'] == {'contents': 'read'}
        matrix = job['strategy']['matrix']
        jobs = workflow('ci')['jobs']
        assert matrix == jobs['test']['strategy']['matrix']
        boundaries = jobs['test-dependency-boundaries']['strategy']['matrix']
        assert Counter(boundaries['python-version']) == Counter(
            matrix['python-version'],
        )
        assert Counter(matrix['os']) == Counter(
            ['ubuntu-latest', 'macos-latest', 'windows-latest'],
        )
        assert Counter(matrix['python-version']) == Counter(['3.13', '3.14'])

    @pytest.mark.parametrize(
        ('name', 'job', 'command'),
        [
            (
                'cd',
                'build',
                '"$GITHUB_WORKSPACE/.venv/bin/python" tools/test_dist.py dist',
            ),
            (
                'ci',
                'artifacts',
                '.venv/bin/python tools/test_dist.py dist --check-types',
            ),
            (
                'ci',
                'test',
                'uv run --no-sync python tools/test_dist.py "$RUNNER_TEMP/dist"',
            ),
            (
                'deployment-test',
                'install-test',
                'uv run --no-sync python tools/test_dist.py dist',
            ),
        ],
    )
    def test_distribution_interpreter(
        self: Self,
        name: str,
        job: str,
        command: str,
    ) -> None:
        """
        Require project dependencies before comparing SDK installations.

        Parameters
        ----------
        name : str
            Workflow file stem.
        job : str
            Job that invokes the harness.
        command : str
            Invocation for this platform and working directory.
        """
        steps = workflow(name)['jobs'][job]['steps']
        (setup,) = (
            index
            for index, step in enumerate(steps)
            if step.get('uses') == './.github/actions/setup-python-project'
        )
        assert steps[setup]['with'].get('install', 'true') == 'true'
        runs = [
            (index, line.strip())
            for index, step in enumerate(steps)
            for line in step.get('run', '').splitlines()
            if 'tools/test_dist.py' in line
        ]
        (invocation,) = runs
        assert invocation[0] > setup
        assert invocation[1] == command

    def test_documentation_checks(self: Self) -> None:
        """Check docs on every PR target, including code-only changes."""
        document = workflow('docs')
        triggers = document['on']
        assert {'opened', 'synchronize', 'reopened'} <= set(
            triggers['pull_request']['types'],
        )
        for event in ('pull_request', 'merge_group'):
            assert set(triggers[event] or {}) <= {'types'}
        job = document['jobs']['docs']
        assert 'if' not in job and 'continue-on-error' not in job
        commands = [
            step['run']
            for step in job['steps']
            if 'run' in step and 'if' not in step and 'continue-on-error' not in step
        ]
        assert commands.index('make setup') < commands.index('make docs')

    def test_editor_audit_report(self: Self) -> None:
        """Keep the editor JSON report available after a failed npm audit."""
        policy = workflow('security')
        job = policy['jobs']['editor-audit']
        audit, upload = job['steps'][-2:]
        assert audit['working-directory'] == 'tools/client'
        assert '--json' in audit['run']
        assert audit['run'].index('npm ci --dry-run') < audit['run'].index('npm audit')
        assert 'always()' in upload['if']
        assert (
            upload['with']['path']
            == '${{ runner.temp }}/${{ env.EDITOR_AUDIT_FILENAME }}'
        )
        assert upload['with']['name'] == '${{ env.EDITOR_AUDIT_ARTIFACT_NAME }}'
        assert upload['with']['retention-days'] == '${{ env.ARTIFACT_RETENTION_DAYS }}'
        assert policy['env']['EDITOR_AUDIT_FILENAME'] == 'editor-audit.json'
        assert policy['env']['EDITOR_AUDIT_ARTIFACT_NAME'] == 'editor-audit'

    @pytest.mark.skipif(
        os.name == 'nt' or not all(map(shutil.which, ('bash', 'jq', 'sha256sum'))),
        reason='The release checksum step requires Bash, jq, and sha256sum',
    )
    def test_editor_inventory_checksums(
        self: Self,
        tmp_path: Path,
    ) -> None:
        """
        Block checksums for a different VSIX of the same version.

        Parameters
        ----------
        tmp_path : Path
            Isolated release assets and workflow output.
        """
        steps = workflow('cd')['jobs']['build']['steps']
        script = next(s['run'] for s in steps if s.get('id') == 'bundle')
        dist = tmp_path / 'dist'
        dist.mkdir()
        for name in ('a.whl', 'a.tar.gz', 'dagitali-model-1.0.tgz', 'python-sbom.json'):
            (dist / name).touch()
        vsix = dist / 'model-language-1.0.vsix'
        inventory = dist / 'editor-sbom.json'
        digest = hashlib.sha256(b'original').hexdigest()
        component = {
            'version': '1.0',
            'hashes': [{'alg': 'SHA-256', 'content': digest}],
        }
        inventory.write_text(
            json.dumps({'metadata': {'component': component}}),
            encoding='utf-8',
        )
        env = {
            **os.environ,
            'GITHUB_OUTPUT': str(tmp_path / 'output'),
            'MODE': 'release',
            'VERSION': '1.0',
            'ARTIFACT_NAME': 'test',
        }
        checksums = dist / 'SHA256SUMS'
        for data, expected in ((b'changed', 1), (b'original', 0)):
            vsix.write_bytes(data)
            result = subprocess.run(
                ['bash', '-eo', 'pipefail', '-c', script],
                cwd=tmp_path,
                env=env,
                check=False,
            )
            assert result.returncode == expected
            assert checksums.exists() == (expected == 0)
        for asset in (vsix, inventory):
            checksum = hashlib.sha256(asset.read_bytes()).hexdigest()
            assert f'{checksum}  ./{asset.name}' in checksums.read_text()

    def test_gitflow_triggers(self: Self) -> None:
        """Keep PR and queue coverage aligned with the GitFlow push checks."""
        gates = workflow('pr')
        branches = gates['on']['push']['branches']
        for prefix in ('feature', 'bugfix', 'release', 'hotfix', 'chore', 'ci', 'docs'):
            assert f'**/{prefix}/**' in branches
        assert {'main', 'develop'} <= set(branches)
        for document in (gates, workflow('ci')):
            for event in ('pull_request', 'merge_group'):
                assert Counter(document['on'][event]['branches']) == Counter(
                    ['main', 'develop'],
                )
        assert 'edited' in gates['on']['pull_request']['types']
        guard = gates['jobs']['guard']
        assert guard['permissions'] == {}
        for step in guard['steps']:
            assert 'actions/checkout@' not in step.get('uses', '')
        for job in ('release-records', 'check'):
            assert gates['jobs'][job]['permissions'] == {'contents': 'read'}

    def test_hosted_policy(self: Self) -> None:
        """Keep the opt-in GitHub audit aligned with the PR gate matrix."""
        config = tomllib.loads((ROOT / 'pyproject.toml').read_text(encoding='utf8'))
        (policy,) = config['tool']['popo']['hosted']['repositories']
        assert policy['name'] == 'Dagitali/model'
        assert policy['codeowners']
        assert policy['settings'] == {
            'private-vulnerability-reporting': True,
            'secret-scanning': True,
            'secret-scanning-push-protection': True,
        }
        jobs = workflow('pr')['jobs']
        check = jobs['check']
        contexts = [jobs['guard']['name'], jobs['release-records']['name']]
        for version in check['strategy']['matrix']['python-version']:
            contexts.append(
                check['name'].replace('${{ matrix.python-version }}', version),
            )
        assert set(policy['branches']) == {'main', 'develop'}
        for branch, required in policy['branches'].items():
            with self.subtests.test(branch=branch):
                assert Counter(required) == Counter(contexts)

    def test_publication_inputs(self: Self) -> None:
        """Validate the complete bundle before publication and index checks."""
        jobs = workflow('cd')['jobs']
        for name in ('release', 'testpypi', 'pypi', 'verify-index'):
            with self.subtests.test(job=name):
                download, verify, *remaining = jobs[name]['steps']
                assert download['uses'].startswith('actions/download-artifact@')
                assert verify['working-directory'] == download['with']['path']
                assert verify['env']['DIGEST'] == '${{ needs.build.outputs.digest }}'
                assert verify['env']['VERSION'] == '${{ needs.build.outputs.version }}'
                command = verify['run']
                assert 'echo "$DIGEST  SHA256SUMS" | sha256sum -c -' in command
                assert (
                    verify['env']['MODE'] == '${{ needs.select-release.outputs.mode }}'
                )
                assert 'sha256sum "${files[@]}" | cmp - SHA256SUMS' in command
                assert 'test "${#entries[@]}" -eq "$((${#files[@]} + 1))"' in command
                assert (
                    'release) files+=("./model-language-$VERSION.vsix" "./dagitali-model-$VERSION.tgz" ./editor-sbom.json)'
                    in command
                )
                assert 'modellang_core-$VERSION-py3-none-any.whl' in command
                assert 'modellang_core-$VERSION.tar.gz' in command
                if name in ('testpypi', 'pypi'):
                    assert remaining[0]['run'].splitlines() == [
                        'mkdir packages',
                        'cp -- "dist/modellang_core-$VERSION-py3-none-any.whl" '
                        '"dist/modellang_core-$VERSION.tar.gz" packages/',
                    ]
                    assert remaining[-1]['with']['packages-dir'] == 'packages/'

    def test_publication_routes(self: Self) -> None:
        """
        Keep development pushes and production uploads on separate indexes.
        """
        jobs = workflow('cd')['jobs']
        development = jobs['testpypi']
        assert Counter(development['needs']) == Counter(['select-release', 'build'])
        assert development['if'] == (
            "github.event_name == 'push' && github.ref == 'refs/heads/develop' && "
            "needs.select-release.outputs.mode == 'develop'"
        )
        assert "needs.select-release.outputs.mode == 'release'" in jobs['pypi']['if']
        for job, host in (('testpypi', 'test.pypi.org'), ('pypi', 'upload.pypi.org')):
            with self.subtests.test(job=job):
                upload = jobs[job]['steps'][-1]
                assert upload['with']['repository-url'] == f'https://{host}/legacy/'

    def test_pytest_environment(self: Self) -> None:
        """Keep the pytest runner available in both CI dependency modes."""
        jobs = workflow('ci')['jobs']
        matrix = [step.get('run', '') for step in jobs['test']['steps']]
        assert any('--group test' in cmd and '-m pytest' in cmd for cmd in matrix)
        steps = jobs['test-dependency-boundaries']['steps']
        commands = '\n'.join(step.get('run', '') for step in steps)
        runtime = '"$RUNNER_TEMP/runtime/bin/python"'
        export = commands.index('uv export --frozen --only-group test')
        install = commands.index(f'uv pip install --python {runtime}', export)
        run = commands.index(f'{runtime} -m pytest')
        assert export < install < run
        assert 'uv sync' not in commands[install:run]

    @pytest.mark.parametrize(
        'name, job, command',
        (
            ('pr', 'check', 'make lint'),
            ('ci', 'guardrails', 'make guardrails'),
            ('ci', 'artifacts', 'make build'),
            ('cd', 'build', 'make check'),
        ),
    )
    def test_quality_setup(
        self: Self,
        name: str,
        job: str,
        command: str,
    ) -> None:
        """
        Require verified quality tools before source checks and builds.

        Parameters
        ----------
        name, job, command : str
            Workflow, job identifier, and expected command.
        """
        steps = workflow(name)['jobs'][job]['steps']
        commands = [
            step['run']
            for step in steps
            if 'run' in step and 'if' not in step and 'continue-on-error' not in step
        ]
        assert commands.index('make setup') < commands.index(command)

    def test_release_bundle(self: Self) -> None:
        """
        Check the wheel environment before inventory and limit upload scope.
        """
        steps = workflow('cd')['jobs']['build']['steps']
        upload = next(
            s for s in steps if s.get('uses', '').startswith('actions/upload-artifact@')
        )
        work = '${{ steps.development.outputs.source || github.workspace }}'
        assert Counter(upload['with']['path'].splitlines()) == Counter(
            work + '/' + path
            for path in [
                'dist/*.tar.gz',
                'dist/*.whl',
                'dist/*.vsix',
                'dist/*.tgz',
                'dist/editor-sbom.json',
                'dist/python-sbom.json',
                'dist/SHA256SUMS',
            ]
        )
        commands = '\n'.join(s.get('run', '') for s in steps[: steps.index(upload)])
        runtime = '"$RUNNER_TEMP/runtime/bin/python"'
        install = commands.index(f'uv pip install --python {runtime} dist/*.whl')
        check = commands.index(f'uv pip check --python {runtime}')
        inventory = commands.index('cyclonedx-py environment')
        assert install < check
        assert check < inventory
        assert runtime in commands[inventory:]
        assert '--validate --output-file dist/python-sbom.json' in commands[inventory:]
        comparison = commands.index('diff -u "$RUNNER_TEMP/inventory.txt" -')
        audit = commands.index('pip-audit@')
        assert inventory < comparison < audit < commands.index('sha256sum ./*.whl')
        assert '--requirement "$RUNNER_TEMP/sbom.txt"' in commands[audit:]
        assert '--strict --disable-pip --no-deps' in commands[audit:]
        assert (
            'sha256sum ./*.whl ./*.tar.gz "${clients[@]}" ./python-sbom.json > SHA256SUMS'
            in commands[inventory:]
        )

    @pytest.mark.skipif(
        os.name == 'nt' or not all(map(shutil.which, ('bash', 'jq'))),
        reason='The delivery step requires POSIX Bash and jq',
    )
    @pytest.mark.parametrize(
        ('wheel', 'dependency', 'version', 'advisory', 'expected'),
        [
            pytest.param('1.0', '2.0', '1.0', False, 0, id='exact-pins'),
            pytest.param('1.0', '2.1', '1.0', False, 1, id='dependency-drift'),
            pytest.param('1.1', '2.0', '1.0', False, 1, id='wheel-drift'),
            pytest.param('1.0', '2.0', '1.1', False, 1, id='wrong-release'),
            pytest.param('1.0', '2.0', '1.0', True, 1, id='advisory'),
        ],
    )
    def test_release_dependency_audit(
        self: Self,
        tmp_path: Path,
        wheel: str,
        dependency: str,
        version: str,
        advisory: bool,
        expected: int,
    ) -> None:
        """
        Test the delivery gate with offline package and advisory data.

        Parameters
        ----------
        tmp_path : Path
            Isolated build directory.
        wheel : str
            MODEL version in the inventory.
        dependency : str
            Third-party version in the inventory.
        version : str
            Release version selected by the build.
        advisory : bool
            Simulate a finding from pip-audit.
        expected : int
            Required exit status of the complete gate.
        """
        cd = workflow('cd')
        steps = cd['jobs']['build']['steps']
        (step,) = (s for s in steps if 'pip-audit@' in s.get('run', ''))
        assert 'if' not in step and 'continue-on-error' not in step
        assert step['env']['VERSION'] == '${{ steps.distributions.outputs.version }}'
        dist = tmp_path / 'dist'
        dist.mkdir()
        components = [
            {'name': 'modellang-core', 'version': wheel},
            {'name': 'example', 'version': dependency},
        ]
        (dist / 'python-sbom.json').write_text(
            json.dumps({'components': components}),
            encoding='utf-8',
        )
        stubs = """
        uv() {
          echo '[{"name":"example","version":"2.0"},{"name":"modellang-core","version":"1.0"}]'
        }
        uvx() {
          cat "${!#}" > audited.txt
          return "$AUDIT_STATUS"
        }
        """
        result = subprocess.run(
            ['bash', '-c', stubs + step['run']],
            cwd=tmp_path,
            env={
                **os.environ,
                'RUNNER_TEMP': str(tmp_path),
                'VERSION': version,
                'PIP_AUDIT_VERSION': cd['env']['PIP_AUDIT_VERSION'],
                'AUDIT_STATUS': str(int(advisory)),
            },
            check=False,
        )
        assert result.returncode == expected
        audited = tmp_path / 'audited.txt'
        if advisory or expected == 0:
            assert audited.read_text(encoding='utf-8') == 'example==2.0\n'
        else:
            assert not audited.exists()

    def test_runtime_inventory(self: Self) -> None:
        """Keep the SBOM generator outside the installed runtime."""
        document = workflow('sbom')
        for event in ('push', 'pull_request'):
            assert Counter(document['on'][event]['branches']) == Counter(
                ['main', 'develop'],
            )
        assert 'workflow_dispatch' in document['on']
        steps = document['jobs']['generate']['steps']
        setup = next(
            s
            for s in steps
            if s.get('uses') == './.github/actions/setup-python-project'
        )
        assert setup['with']['editable'] == 'false'
        inventory = next(
            s['run'] for s in steps if 'cyclonedx-py environment' in s.get('run', '')
        )
        assert 'uvx --from' in inventory
        assert '.venv/bin/python --pyproject pyproject.toml' in inventory
        assert '--validate' in inventory

    @pytest.mark.skipif(
        os.name == 'nt' or not all(map(shutil.which, ('bash', 'jq'))),
        reason='Security workflow steps require Bash and jq',
    )
    @pytest.mark.parametrize(
        ('job', 'command', 'filename', 'case', 'expected'),
        [
            ('audit', 'uvx', 'audit.json', 'stale', 1),
            ('audit', 'uvx', 'audit.json', 'advisory', 1),
            ('quality-audit', 'uvx', 'quality-audit.json', 'platforms', 0),
            ('quality-audit', 'uvx', 'quality-audit.json', 'url', 2),
            ('editor-audit', 'npm audit', 'editor-audit.json', 'stale', 1),
            ('editor-audit', 'npm audit', 'editor-audit.json', 'advisory', 1),
            ('source-security', 'docker run', 'gitleaks.log', 'findings', 10),
            ('source-security', 'docker run', 'gitleaks.log', 'error', 2),
            ('source-security', 'ruff check', 'security.json', 'S102', 1),
            ('source-security', 'ruff check', 'security.json', 'S101', 0),
        ],
    )
    def test_security_reports(
        self: Self,
        tmp_path: Path,
        job: str,
        command: str,
        filename: str,
        case: str,
        expected: int,
    ) -> None:
        """
        Exercise failure propagation and report filtering with offline tools.

        Parameters
        ----------
        tmp_path : Path
            Isolated runner directory.
        job, command, filename : str
            Workflow job, command selector, and retained report.
        case : str
            Simulated scanner outcome.
        expected : int
            Required exit status.
        """
        policy = workflow('security')
        definition = policy['jobs'][job]
        (script,) = (
            step['run']
            for step in definition['steps']
            if command in step.get('run', '')
        )
        stubs = """
        docker() {
          echo PRIVATE_SAMPLE >&2
          echo PRIVATE_SAMPLE
          if [[ $CASE == findings ]]; then return 10; else return 2; fi
        }
        uv() {
          echo PRIVATE_SAMPLE >&2
          case "$1" in
            lock) [[ $CASE != stale ]] ;;
            export)
              if [[ $CASE == url ]]; then echo 'pkg @ https://PRIVATE_SAMPLE'; return; fi
              echo 'pkg==2 ; sys_platform == "win32"'
              echo 'pkg==1 ; sys_platform == "linux"'
              ;;
            run)
              jq -n --arg code "$CASE" '[{code:$code,count:1,message:"PRIVATE_SAMPLE"}]' > counts.json
              ;;
          esac
        }
        uvx() {
          echo PRIVATE_SAMPLE >&2
          if [[ $CASE == advisory ]]; then
            echo '{"dependencies":[{"name":"pkg","version":"1","vulns":[{"id":"example","description":"PRIVATE_SAMPLE"}]}]}' > raw.json
            return 1
          fi
          echo '{"dependencies":[{"name":"pkg","version":"1","vulns":[]},{"name":"pkg","version":"2","vulns":[]}]}' > raw.json
        }
        npm() {
          echo PRIVATE_SAMPLE >&2
          if [[ $1 == ci ]]; then [[ $CASE != stale ]]; return; fi
          echo '{"metadata":{"vulnerabilities":{"total":1}},"vulnerabilities":{"pkg":{"name":"pkg","title":"PRIVATE_SAMPLE"}}}'
          return 1
        }
        """
        result = subprocess.run(
            ['bash', '-eo', 'pipefail', '-c', stubs + script],
            cwd=tmp_path,
            env=os.environ
            | policy['env']
            | definition.get('env', {})
            | {
                'CASE': case,
                'RUNNER_TEMP': str(tmp_path),
            },
            capture_output=True,
            text=True,
            check=False,
        )
        assert result.returncode == expected, result.stderr
        report = (tmp_path / filename).read_text(encoding='utf8')
        assert report.strip()
        assert 'PRIVATE_SAMPLE' not in report + result.stdout + result.stderr
        if case == 'platforms':
            assert (tmp_path / 'pins.txt').read_text().splitlines() == [
                'pkg==1',
                'pkg==2',
            ]
        elif case == 'stale':
            assert 'lock check failed' in report
        elif case == 'advisory':
            assert 'pkg' in report
        elif case.startswith('S'):
            assert json.loads(report)[0]['blocking'] == bool(expected)
        else:
            assert (
                case in report
                or case == 'url'
                and 'invalid dependency export' in report
            )

    def test_source_checks_on_each_quality_python(self: Self) -> None:
        """Keep the same source checks active on both quality interpreters."""
        job = workflow('pr')['jobs']['check']
        assert Counter(job['strategy']['matrix']['python-version']) == Counter(
            ['3.13', '3.14'],
        )
        commands = {
            step['run']
            for step in job['steps']
            if 'run' in step and 'if' not in step and 'continue-on-error' not in step
        }
        for target in ('lint', 'guardrails', 'typecheck', 'conformance', 'coverage'):
            assert f'make {target}' in commands

    def test_stable_client_artifacts(self: Self) -> None:
        """Check client builds, smoke tests, and GitHub release assets."""
        jobs = workflow('cd')['jobs']
        steps = jobs['build']['steps']
        build = next(s for s in steps if s.get('id') == 'distributions')
        bundle = next(s for s in steps if s.get('id') == 'bundle')
        for step in (build, bundle):
            assert step['env']['MODE'] == '${{ needs.select-release.outputs.mode }}'
            assert 'if [[ "$MODE" == release ]]; then' in step['run']
        assert 'make build' in build['run']
        assert 'uv build' in build['run']
        development = next(s for s in steps if s.get('id') == 'development')
        script = development['run']
        assert script.index('git checkout-index') < script.index('cd "$source_dir"')
        assert script.index('cd "$source_dir"') < script.index('prepare --development')
        assert 'git -C "$GITHUB_WORKSPACE" diff --exit-code HEAD' in build['run']
        for step in (build, bundle):
            assert step['working-directory'] == (
                '${{ steps.development.outputs.source || github.workspace }}'
            )
        assert 'check --strict dist/*.whl dist/*.tar.gz' in build['run']
        smoke = next(s for s in steps if '@dagitali/model/v1' in s.get('run', ''))
        assert smoke['if'] == "needs.select-release.outputs.mode == 'release'"
        assert steps.index(build) < steps.index(smoke)
        assert steps.index(smoke) < steps.index(bundle)
        assert 'npm install --offline --ignore-scripts' in smoke['run']
        editor = next(
            s for s in steps if 'bash tools/client/sbom.sh' in s.get('run', '')
        )
        assert editor['if'] == smoke['if']
        assert steps.index(build) < steps.index(editor) < steps.index(bundle)
        assert 'npm audit --package-lock-only' in editor['run']
        assert 'git diff --exit-code HEAD' in editor['run']
        ci = workflow('ci')['jobs']['artifacts']['steps']
        assert any(s.get('run') == 'bash tools/client/sbom.sh dist' for s in ci)
        assert 'dist/editor-sbom.json' in ci[-1]['with']['path'].splitlines()
        assert 'clients=()' in bundle['run']
        assert (
            'clients=("./model-language-$VERSION.vsix" "./dagitali-model-$VERSION.tgz" ./editor-sbom.json)'
            in bundle['run']
        )
        publish = jobs['release']['steps'][-1]['run'].split('gh release create', 1)[1]
        assert (
            './*.whl ./*.tar.gz ./*.vsix ./*.tgz editor-sbom.json python-sbom.json SHA256SUMS'
            in publish
        )


# !SECTION
