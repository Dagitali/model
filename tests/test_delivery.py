"""
:mod:`tests.test_delivery` module.

Test GitFlow delivery and distribution metadata.

Notes
-----
Create release tags only in temporary repositories.
"""

import os
import re
import subprocess
import tarfile
import tempfile
from contextlib import redirect_stdout
from io import BytesIO, StringIO
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch
from zipfile import ZipFile

from tools.release_policy import development_version, main, records, select
from tools.test_dist import verify_metadata

# SECTION: CONSTANTS


ROOT = Path(__file__).resolve().parents[1]


# !SECTION


# SECTION: TESTS


class DeliveryTests(TestCase):
    """Exercise GitFlow delivery and distribution metadata."""

    def test_archive_license(self) -> None:
        """Reject missing or changed license notices in either archive."""
        version = '0.1.0'
        prefix = f'modellang_core-{version}'
        original = (ROOT / 'LICENSE').read_bytes()
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            wheel = folder / 'test.whl'
            source = folder / 'test.tar.gz'
            for wheel_license, source_license in (
                (None, original),
                (b'MIT License', original),
                (original, None),
                (original, b'MIT License'),
            ):
                with self.subTest(wheel=wheel_license, source=source_license):
                    with ZipFile(wheel, 'w') as package:
                        package.writestr(f'{prefix}.dist-info/METADATA', b'')
                        if wheel_license is not None:
                            package.writestr(
                                f'{prefix}.dist-info/licenses/LICENSE',
                                wheel_license,
                            )
                    with tarfile.open(source, 'w:gz') as archive:
                        archive.addfile(tarfile.TarInfo(f'{prefix}/PKG-INFO'))
                        if source_license is not None:
                            info = tarfile.TarInfo(f'{prefix}/LICENSE')
                            info.size = len(source_license)
                            archive.addfile(info, BytesIO(source_license))
                    with self.assertRaisesRegex(ValueError, 'LICENSE'):
                        verify_metadata(wheel, source, version)

    def test_archive_metadata(self) -> None:
        """
        Reject inconsistent or ambiguous identity even with correct filenames.
        """
        version = '0.1.0.dev1230002'
        prefix = f'modellang_core-{version}'
        headers = (
            f'Name: modellang-core\nVersion: {version}\n'
            'Description-Content-Type: text/markdown\n'
            'License-Expression: MIT\nLicense-File: LICENSE\n'
        ).encode()
        valid = headers + b'\n' + (ROOT / 'docs/PYPI.md').read_bytes()
        with tempfile.TemporaryDirectory() as tmp:
            wheel = Path(tmp) / f'{prefix}-py3-none-any.whl'
            source = Path(tmp) / f'{prefix}.tar.gz'
            for wheel_data, source_data, error in (
                (valid, valid, None),
                (valid.replace(b'modellang-core', b'other'), valid, 'Name'),
                (valid, valid.replace(version.encode(), b'0.1.0'), 'Version'),
                (valid, b'Name: other\n' + valid, 'Name'),
                (valid, headers + b'\n[Manual](MANUAL.md)', 'description'),
                (valid.replace(b'text/markdown', b'text/plain'), valid, 'Content-Type'),
                (valid.replace(b'MIT', b'BSD', 1), valid, 'License-Expression'),
                (valid, valid.replace(b'License-File: LICENSE\n', b''), 'License-File'),
                (valid, None, 'PKG-INFO'),
            ):
                with self.subTest(wheel=wheel_data, source=source_data):
                    with ZipFile(wheel, 'w') as package:
                        package.writestr(f'{prefix}.dist-info/METADATA', wheel_data)
                        package.write(
                            ROOT / 'LICENSE',
                            f'{prefix}.dist-info/licenses/LICENSE',
                        )
                    with tarfile.open(source, 'w:gz') as archive:
                        archive.add(ROOT / 'LICENSE', arcname=f'{prefix}/LICENSE')
                        if source_data is not None:
                            info = tarfile.TarInfo(f'{prefix}/PKG-INFO')
                            info.size = len(source_data)
                            archive.addfile(info, BytesIO(source_data))
                    if error is None:
                        verify_metadata(wheel, source, version)
                    else:
                        with self.assertRaisesRegex(ValueError, error):
                            verify_metadata(wheel, source, version)

    def test_delivery_event(self) -> None:
        """Prevent manual runs from falling back to automatic tag discovery."""
        for event, ref, tag in (
            ('workflow_dispatch', 'refs/heads/main', ''),
            ('workflow_dispatch', 'refs/tags/v0.1.0', 'v0.1.0'),
            ('workflow_dispatch', 'refs/heads/develop', 'v0.1.0'),
            ('push', 'refs/heads/main', 'v0.1.0'),
            ('pull_request', 'refs/heads/main', ''),
        ):
            with (
                self.subTest(event=event, ref=ref, tag=tag),
                self.assertRaises(ValueError),
            ):
                select(ref, 'abc', tag, event=event)

    def test_delivery_retries_use_build_outputs(self) -> None:
        """Keep partial reruns tied to the bundle that passed validation."""
        text = (ROOT / '.github/workflows/cd.yml').read_text(encoding='utf8')
        build, downstream = text.split('\n  release:\n', 1)
        self.assertIn(
            'steps.development.outputs.version || needs.select-release.outputs.version',
            build,
        )
        self.assertIn('version: ${{ steps.distributions.outputs.version }}', build)
        self.assertIn('artifact_name: ${{ steps.bundle.outputs.artifact_name }}', build)
        self.assertIn('  name: ${{ steps.bundle.outputs.artifact_name }}', build)
        self.assertNotIn('github.run_attempt', downstream)
        self.assertNotIn('needs.select-release.outputs.version', downstream)
        for job in ('release', 'testpypi', 'pypi', 'verify-index'):
            section = text.split(f'\n  {job}:\n', 1)[1]
            section = re.split(r'\n  \S', section, maxsplit=1)[0]
            self.assertIn('name: ${{ needs.build.outputs.artifact_name }}', section)
            if job != 'release':
                self.assertIn('VERSION: ${{ needs.build.outputs.version }}', section)

    def test_development_version(self) -> None:
        """Keep the declared release target across builds and retries."""
        for target in ('0.1.0', '0.1.0-rc.2'):
            with self.subTest(target=target):
                self.assertEqual(
                    development_version(target, '123', '1'),
                    '0.1.0.dev1230001',
                )
                self.assertEqual(
                    development_version(target, '123', '2'),
                    '0.1.0.dev1230002',
                )
        self.assertEqual(development_version('0.0.0', '123', '2'), '0.0.0.dev1230002')
        with self.assertRaises(ValueError):
            development_version('0.1.0', 'bad', '1')

    def test_prepare_development_build(self) -> None:
        """Check the workflow output and all three package version literals."""
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / 'modellang_core').mkdir()
            files = (
                'pyproject.toml',
                'modellang_core/cli.py',
                'modellang_core/server.py',
            )
            for name in files:
                (root / name).write_bytes((ROOT / name).read_bytes())
            output = root / 'outputs'
            env = {
                'GITHUB_RUN_ID': '123',
                'GITHUB_RUN_ATTEMPT': '2',
                'GITHUB_OUTPUT': str(output),
            }
            version = records(ROOT)
            expected = version.split('-')[0] + '.dev1230002'
            with (
                patch.dict(os.environ, env),
                redirect_stdout(StringIO()) as log,
                patch('sys.argv', ['release_policy.py', 'prepare']),
                patch.object(Path, 'cwd', return_value=root),
                patch('tools.release_policy.records', return_value=version),
            ):
                main()
            self.assertEqual(log.getvalue().strip(), f'Development build {expected}')
            self.assertEqual(output.read_text(), f'version={expected}\n')
            for name in files:
                self.assertIn(expected, (root / name).read_text())

    def test_records_and_branch(self):
        """Check release records against branch selection."""
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            directory = root / 'docs/releases'
            directory.mkdir(parents=True)
            (root / 'pyproject.toml').write_text('version = "0.1.0"\n')
            (root / 'ROADMAP.md').write_text(
                '## Delivered Milestones\n| 0.1.0 | Release | Guide |\n'
                '## Planned Releases\n| Unscheduled | Compatibility | Verify the SDK |\n',
            )
            record = directory / 'v0.1.0.md'
            record.write_text('# MODEL v0.1.0\n')
            changelog = root / 'CHANGELOG.md'
            valid = '## [0.1.0] - 2026-12-22\n'
            changelog.write_text(valid)
            for branch in ['release/0.1.0', 'hotfix/0.1.0', 'feature/test']:
                self.assertEqual(records(root, branch), '0.1.0')
            with self.assertRaises(ValueError):
                records(root, 'release/0.0.0')
            for bad in [
                valid * 2,
                valid.replace('12-22', '02-31'),
                '## [Unreleased]\n',
            ]:
                changelog.write_text(bad)
                with self.assertRaises(ValueError):
                    records(root)
            changelog.write_text(valid)
            record.unlink()
            with self.assertRaises(ValueError):
                records(root)

    def test_routing(self):
        """Validate branch routing."""
        self.assertEqual(select('refs/heads/develop', 'abc'), ('develop', ''))
        for ref in [
            'refs/heads/feature/test',
            'refs/pull/1/merge',
            'refs/tags/v0.1.0-rc.2',
            'refs/tags/v0.1.0oops',
        ]:
            with self.assertRaises(ValueError):
                select(ref, 'abc')
        with self.assertRaises(ValueError):
            select('refs/heads/develop', 'abc', 'v0.1.0')

    def test_release_tag(self):
        """Check the release tag against package metadata."""
        with tempfile.TemporaryDirectory() as tmp:

            def git(*args):
                """
                Run Git in the temporary delivery repository.

                Parameters
                ----------
                *args : str
                    Operands in the order supplied by the caller.

                Returns
                -------
                str
                    Captured Git output.
                """
                return subprocess.check_output(
                    ['git', '-C', tmp, *args],
                    text=True,
                ).strip()

            git('init', '-q', '-b', 'main')
            git('config', 'user.name', 'MODEL Test')
            git('config', 'user.email', 'model@example.invalid')
            git('config', 'commit.gpgsign', 'false')
            git('config', 'tag.gpgsign', 'false')
            git('commit', '--allow-empty', '-qm', 'sample')
            sha = git('rev-parse', 'HEAD')
            git('update-ref', 'refs/remotes/origin/main', sha)
            with patch.dict(
                os.environ,
                {'GIT_DIR': str(Path(tmp) / '.git'), 'GIT_WORK_TREE': tmp},
            ):
                self.assertEqual(select('refs/heads/main', sha), ('skip', ''))
                git('tag', 'v0.0.0')
                with self.assertRaises(ValueError):
                    select('refs/tags/v0.0.0', sha)
                git('tag', '-a', 'v0.1.0', '-m', 'release')
                self.assertEqual(select('refs/heads/main', sha), ('release', 'v0.1.0'))
                self.assertEqual(select('refs/tags/v0.1.0', sha), ('release', 'v0.1.0'))
                self.assertEqual(
                    select('refs/heads/main', sha, 'v0.1.0', event='workflow_dispatch'),
                    ('release', 'v0.1.0'),
                )
                git('commit', '--allow-empty', '-qm', 'off main')
                git('tag', '-a', 'v0.0.1', '-m', 'not released')
                with self.assertRaises(subprocess.CalledProcessError):
                    select('refs/tags/v0.0.1', git('rev-parse', 'HEAD'))

    def test_publisher_isolation(self) -> None:
        """
        Keep both index uploads isolated from the checkout and each other.
        """
        workflows = ROOT / '.github/workflows'
        for path in workflows.glob('*.yml'):
            text = path.read_text(encoding='utf8')
            if path.name != 'cd.yml':
                self.assertNotIn('id-token: write', text)
                self.assertNotIn('pypa/gh-action-pypi-publish', text)
                continue
            self.assertEqual(text.count('id-token: write'), 2)
            for name in ('testpypi', 'pypi'):
                section = text.split(f'\n  {name}:\n', 1)[1]
                job = re.split(r'\n  \S', section, maxsplit=1)[0]
                self.assertIn('id-token: write', job)
                self.assertIn('environment:\n      name: ' + name, job)
                self.assertNotIn('actions/checkout', job)
                self.assertNotIn('contents: write', job)
                self.assertNotIn('skip-existing:', job)
                self.assertNotIn('password:', job)
                self.assertEqual(job.count('pypa/gh-action-pypi-publish@'), 1)
                if name == 'testpypi':
                    self.assertNotIn('contents: read', job)
                    self.assertNotIn('GH_TOKEN:', job)
                    self.assertIn('repository-url: https://test.pypi.org/legacy/', job)
                else:
                    self.assertIn('contents: read', job)
                    self.assertIn(
                        'repository-url: https://upload.pypi.org/legacy/',
                        job,
                    )

    def test_pypi_rechecks_release_tag(self) -> None:
        """Recheck the selected tag after approval and on publisher retries."""
        text = (ROOT / '.github/workflows/cd.yml').read_text(encoding='utf8')
        job = text.split('\n  pypi:\n', 1)[1].split('\n  verify-index:', 1)[0]
        self.assertIn("needs.release.result == 'success'", job)
        before_upload = job.split('pypa/gh-action-pypi-publish@', 1)[0]
        self.assertIn('TAG: ${{ needs.select-release.outputs.tag }}', before_upload)
        self.assertIn('needs.select-release.outputs.tag_object', before_upload)
        self.assertIn('git/ref/tags/$TAG', before_upload)
        self.assertIn('"$current_tag" != "$EXPECTED_TAG_OBJECT"', before_upload)
        self.assertIn('*verify-distributions', before_upload)

    def test_release_identity(self) -> None:
        """
        Preserve duplicate detection and tag checks before GitHub release
        creation.
        """
        text = (ROOT / '.github/workflows/cd.yml').read_text(encoding='utf8')
        selection = text.split('\n  select-release:\n', 1)[1].split('\n  build:', 1)[0]
        self.assertIn(
            'steps.production.outputs.mode || steps.policy.outputs.mode',
            selection,
        )
        self.assertIn('git rev-parse --verify "refs/tags/$TAG^{tag}"', selection)
        self.assertIn(
            'tag_object: ${{ steps.production.outputs.tag_object }}',
            selection,
        )
        self.assertIn('if [[ "$GITHUB_EVENT_NAME" == push ]]', selection)
        self.assertIn('releases/tags/$TAG', selection)
        self.assertIn('mode=skip', selection)
        build = text.split('\n  build:\n', 1)[1].split('\n  release:', 1)[0]
        before_build = build.split('uv build', 1)[0]
        self.assertIn('fetch-depth: 0', before_build)
        self.assertIn('needs.select-release.outputs.tag_object', before_build)
        self.assertIn(
            'test "$(git rev-parse "$ref")" = "$EXPECTED_TAG_OBJECT"',
            before_build,
        )
        self.assertIn('git merge-base --is-ancestor', before_build)
        self.assertIn('make check', before_build)
        release = text.split('\n  release:\n', 1)[1].split('\n  testpypi:', 1)[0]
        self.assertIn(
            "github.event_name == 'workflow_dispatch' && inputs.publish",
            release,
        )
        self.assertIn('environment: release', release)
        self.assertNotIn('actions/checkout', release)
        self.assertNotIn('id-token: write', release)
        self.assertIn('needs.select-release.outputs.tag_object', release)
        publish = release.index('gh release create "$TAG" --verify-tag')
        self.assertIn('commits/$TAG', release[:publish])
        self.assertIn('git/ref/tags/$TAG', release[:publish])
        self.assertIn('test "$current_tag" = "$EXPECTED_TAG_OBJECT"', release[:publish])
        self.assertIn('git/ref/heads/main', release[:publish])
        self.assertIn('--latest=false', release[:publish])
        self.assertIn('"${latest_args[@]}"', release[publish:])

    def test_published_wheel_verification(self) -> None:
        """
        Keep the published wheel check isolated from checkout and publication.
        """
        text = (ROOT / '.github/workflows/cd.yml').read_text(encoding='utf8')
        job = text.split('\n  verify-index:\n', 1)[1]
        self.assertIn('permissions: {}', job)
        for forbidden in (
            'actions/checkout',
            'id-token:',
            'environment:',
            '--extra-index-url',
        ):
            self.assertNotIn(forbidden, job)
        self.assertLess(
            job.index('*verify-distributions'),
            job.index('Verify published digests'),
        )
        self.assertIn('expected="$PWD/dist/$wheel"', job)
        self.assertIn(
            "needs.testpypi.result == 'success' && 'test.pypi.org' || 'pypi.org'",
            job,
        )
        self.assertIn("needs.pypi.result == 'success'", job)
        self.assertIn('https://{INDEX_HOST}/pypi/', job)
        self.assertNotIn(
            'if:',
            job.split('Set up verification Python')[1].split('shell: bash')[0],
        )
        self.assertIn('--no-deps --only-binary=:all:', job)
        download = job.index('--index-url "https://$INDEX_HOST/simple/"')
        self.assertIn('timeout 45s "${pip_cmd[@]}" download', job)
        self.assertIn('downloads="downloads-$attempt"', job)
        self.assertIn('--dest "$downloads"', job)
        count = job.index('${#published[@]} -ne 1')
        compare = job.index('cmp "$expected" "${published[0]}"')
        install = job.index('install --index-url https://pypi.org/simple/')
        self.assertLess(
            job.index('unset PYTHONPATH PYTHONHOME VIRTUAL_ENV'),
            job.index('python -m venv env'),
        )
        self.assertLess(download, count)
        self.assertLess(count, compare)
        self.assertLess(compare, install)
        self.assertIn('--only-binary=:all: "${published[0]}"', job[install:])
        self.assertIn('reported=$(timeout 30s "$@" --version)', job[install:])
        self.assertIn('test "$reported" = "MODEL $VERSION"', job[install:])
        self.assertIn('timeout 30s "$@" --help', job[install:])
        for command in ('env/bin/model', 'env/bin/python -I -m modellang_core'):
            self.assertIn(f'verify_cli {command}', job[install:])
        self.assertIn(
            "env/bin/python -I -c 'from modellang_core import v1'",
            job[install:],
        )
        self.assertLess(install, job.index('model self-test --json'))
        summary = job.split('- name: Summarize published package verification', 1)[1]
        self.assertIn('if: always()\n', summary)
        self.assertIn('https://{host}/project/modellang-core/', summary)
        self.assertIn('VERIFICATION_OUTCOME: ${{ job.status }}', summary)
        self.assertIn('INSTALLATION_OUTCOME: ${{ steps.verify.outcome }}', summary)
        self.assertIn('## {index} Package Verification', summary)
        self.assertIn('| Package Version |', summary)
        self.assertIn('| Verification Result |', summary)


# !SECTION
