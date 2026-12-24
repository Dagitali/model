"""
:mod:`tests.meta.repository.test_m_delivery` module.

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
from typing import Self
from unittest.mock import patch
from zipfile import ZipFile

import pytest

from tools.release_policy import development_version, main, records, select
from tools.test_dist import verify_metadata

# SECTION: CONSTANTS


ROOT = Path(__file__).resolve().parents[3]


# !SECTION


# SECTION: TESTS


class TestDelivery:
    """Exercise GitFlow delivery and distribution metadata."""

    def test_archive_license(
        self: Self,
        subtests: pytest.Subtests,
    ) -> None:
        """
        Reject missing or changed license notices in either archive.

        Parameters
        ----------
        subtests : pytest.Subtests
            Report each case independently.
        """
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
                with subtests.test(wheel=wheel_license, source=source_license):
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
                    with pytest.raises(ValueError, match='LICENSE'):
                        verify_metadata(wheel, source, version)

    def test_archive_metadata(
        self: Self,
        subtests: pytest.Subtests,
    ) -> None:
        """
        Reject inconsistent or ambiguous identity even with correct filenames.

        Parameters
        ----------
        subtests : pytest.Subtests
            Report each case independently.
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
                with subtests.test(wheel=wheel_data, source=source_data):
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
                        with pytest.raises(ValueError, match=error):
                            verify_metadata(wheel, source, version)

    @pytest.mark.parametrize(
        'event, ref, tag',
        (
            ('workflow_dispatch', 'refs/heads/main', ''),
            ('workflow_dispatch', 'refs/tags/v0.1.0', 'v0.1.0'),
            ('workflow_dispatch', 'refs/heads/develop', 'v0.1.0'),
            ('push', 'refs/heads/main', 'v0.1.0'),
            ('pull_request', 'refs/heads/main', ''),
        ),
    )
    def test_delivery_event(
        self: Self,
        event: str,
        ref: str,
        tag: str,
    ) -> None:
        """
        Prevent manual runs from falling back to automatic tag discovery.

        Parameters
        ----------
        event, ref, tag : str
            Event, Git reference, and requested release tag.
        """
        with pytest.raises(ValueError):
            select(ref, 'abc', tag, event=event)

    def test_delivery_retries_use_build_outputs(self: Self) -> None:
        """Keep partial reruns tied to the bundle that passed validation."""
        text = (ROOT / '.github/workflows/cd.yml').read_text(encoding='utf8')
        build, downstream = text.split('\n  release:\n', 1)
        assert (
            'steps.development.outputs.version || needs.select-release.outputs.version'
            in build
        )
        assert 'version: ${{ steps.distributions.outputs.version }}' in build
        assert 'artifact_name: ${{ steps.bundle.outputs.artifact_name }}' in build
        assert '  name: ${{ steps.bundle.outputs.artifact_name }}' in build
        assert 'github.run_attempt' not in downstream
        assert 'needs.select-release.outputs.version' not in downstream
        for job in ('release', 'testpypi', 'pypi', 'verify-index'):
            section = text.split(f'\n  {job}:\n', 1)[1]
            section = re.split(r'\n  \S', section, maxsplit=1)[0]
            assert 'name: ${{ needs.build.outputs.artifact_name }}' in section
            if job != 'release':
                assert 'VERSION: ${{ needs.build.outputs.version }}' in section

    def test_development_version(
        self: Self,
        subtests: pytest.Subtests,
    ) -> None:
        """
        Keep the declared release target across builds and retries.

        Parameters
        ----------
        subtests : pytest.Subtests
            Report each case independently.
        """
        for target in ('0.1.0', '0.1.0-rc.2'):
            with subtests.test(target=target):
                assert development_version(target, '123', '1') == '0.1.0.dev1230001'
                assert development_version(target, '123', '2') == '0.1.0.dev1230002'
        assert development_version('0.0.0', '123', '2') == '0.0.0.dev1230002'
        with pytest.raises(ValueError):
            development_version('0.1.0', 'bad', '1')

    def test_prepare_development_build(self: Self) -> None:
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
            assert log.getvalue().strip() == f'Development build {expected}'
            assert output.read_text() == f'version={expected}\n'
            for name in files:
                assert expected in (root / name).read_text()

    def test_records_and_branch(self: Self) -> None:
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
                assert records(root, branch) == '0.1.0'
            with pytest.raises(ValueError):
                records(root, 'release/0.0.0')
            for bad in [
                valid * 2,
                valid.replace('12-22', '02-31'),
                '## [Unreleased]\n',
            ]:
                changelog.write_text(bad)
                with pytest.raises(ValueError):
                    records(root)
            changelog.write_text(valid)
            record.unlink()
            with pytest.raises(ValueError):
                records(root)

    def test_routing(self: Self) -> None:
        """Validate branch routing."""
        assert select('refs/heads/develop', 'abc') == ('develop', '')
        for ref in [
            'refs/heads/feature/test',
            'refs/pull/1/merge',
            'refs/tags/v0.1.0-rc.2',
            'refs/tags/v0.1.0oops',
        ]:
            with pytest.raises(ValueError):
                select(ref, 'abc')
        with pytest.raises(ValueError):
            select('refs/heads/develop', 'abc', 'v0.1.0')

    def test_release_tag(self: Self) -> None:
        """Check the release tag against package metadata."""
        with tempfile.TemporaryDirectory() as tmp:

            def git(*args: str) -> str:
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
                assert select('refs/heads/main', sha) == ('skip', '')
                git('tag', 'v0.0.0')
                with pytest.raises(ValueError):
                    select('refs/tags/v0.0.0', sha)
                git('tag', '-a', 'v0.1.0', '-m', 'release')
                assert select('refs/heads/main', sha) == ('release', 'v0.1.0')
                assert select('refs/tags/v0.1.0', sha) == ('release', 'v0.1.0')
                assert select(
                    'refs/heads/main',
                    sha,
                    'v0.1.0',
                    event='workflow_dispatch',
                ) == ('release', 'v0.1.0')
                git('commit', '--allow-empty', '-qm', 'off main')
                git('tag', '-a', 'v0.0.1', '-m', 'not released')
                with pytest.raises(subprocess.CalledProcessError):
                    select('refs/tags/v0.0.1', git('rev-parse', 'HEAD'))

    def test_publisher_isolation(self: Self) -> None:
        """
        Keep both index uploads isolated from the checkout and each other.
        """
        workflows = ROOT / '.github/workflows'
        for path in workflows.glob('*.yml'):
            text = path.read_text(encoding='utf8')
            if path.name != 'cd.yml':
                assert 'id-token: write' not in text
                assert 'pypa/gh-action-pypi-publish' not in text
                continue
            assert text.count('id-token: write') == 2
            for name in ('testpypi', 'pypi'):
                section = text.split(f'\n  {name}:\n', 1)[1]
                job = re.split(r'\n  \S', section, maxsplit=1)[0]
                assert 'id-token: write' in job
                assert 'environment:\n      name: ' + name in job
                assert 'actions/checkout' not in job
                assert 'contents: write' not in job
                assert 'skip-existing:' not in job
                assert 'password:' not in job
                assert job.count('pypa/gh-action-pypi-publish@') == 1
                if name == 'testpypi':
                    assert 'contents: read' not in job
                    assert 'GH_TOKEN:' not in job
                    assert 'repository-url: https://test.pypi.org/legacy/' in job
                else:
                    assert 'contents: read' in job
                    assert 'repository-url: https://upload.pypi.org/legacy/' in job

    def test_pypi_rechecks_release_tag(self: Self) -> None:
        """Recheck the selected tag after approval and on publisher retries."""
        text = (ROOT / '.github/workflows/cd.yml').read_text(encoding='utf8')
        job = text.split('\n  pypi:\n', 1)[1].split('\n  verify-index:', 1)[0]
        assert "needs.release.result == 'success'" in job
        before_upload = job.split('pypa/gh-action-pypi-publish@', 1)[0]
        assert 'TAG: ${{ needs.select-release.outputs.tag }}' in before_upload
        assert 'needs.select-release.outputs.tag_object' in before_upload
        assert 'git/ref/tags/$TAG' in before_upload
        assert '"$current_tag" != "$EXPECTED_TAG_OBJECT"' in before_upload
        assert '*verify-distributions' in before_upload

    def test_release_identity(self: Self) -> None:
        """
        Preserve duplicate detection and tag checks before GitHub release
        creation.
        """
        text = (ROOT / '.github/workflows/cd.yml').read_text(encoding='utf8')
        selection = text.split('\n  select-release:\n', 1)[1].split('\n  build:', 1)[0]
        assert 'steps.production.outputs.mode || steps.policy.outputs.mode' in selection
        assert 'git rev-parse --verify "refs/tags/$TAG^{tag}"' in selection
        assert 'tag_object: ${{ steps.production.outputs.tag_object }}' in selection
        assert 'if [[ "$GITHUB_EVENT_NAME" == push ]]' in selection
        assert 'releases/tags/$TAG' in selection
        assert 'mode=skip' in selection
        build = text.split('\n  build:\n', 1)[1].split('\n  release:', 1)[0]
        before_build = build.split('uv build', 1)[0]
        assert 'fetch-depth: 0' in before_build
        assert 'needs.select-release.outputs.tag_object' in before_build
        assert 'test "$(git rev-parse "$ref")" = "$EXPECTED_TAG_OBJECT"' in before_build
        assert 'git merge-base --is-ancestor' in before_build
        assert 'make check' in before_build
        release = text.split('\n  release:\n', 1)[1].split('\n  testpypi:', 1)[0]
        assert "github.event_name == 'workflow_dispatch' && inputs.publish" in release
        assert 'environment: release' in release
        assert 'actions/checkout' not in release
        assert 'id-token: write' not in release
        assert 'needs.select-release.outputs.tag_object' in release
        publish = release.index('gh release create "$TAG" --verify-tag')
        assert 'commits/$TAG' in release[:publish]
        assert 'git/ref/tags/$TAG' in release[:publish]
        assert 'test "$current_tag" = "$EXPECTED_TAG_OBJECT"' in release[:publish]
        assert 'git/ref/heads/main' in release[:publish]
        assert '--latest=false' in release[:publish]
        assert '"${latest_args[@]}"' in release[publish:]

    def test_published_wheel_verification(self: Self) -> None:
        """
        Keep the published wheel check isolated from checkout and publication.
        """
        text = (ROOT / '.github/workflows/cd.yml').read_text(encoding='utf8')
        job = text.split('\n  verify-index:\n', 1)[1]
        assert 'permissions: {}' in job
        for forbidden in (
            'actions/checkout',
            'id-token:',
            'environment:',
            '--extra-index-url',
        ):
            assert forbidden not in job
        assert job.index('*verify-distributions') < job.index(
            'Verify published digests',
        )
        assert 'expected="$PWD/dist/$wheel"' in job
        assert (
            "needs.testpypi.result == 'success' && 'test.pypi.org' || 'pypi.org'" in job
        )
        assert "needs.pypi.result == 'success'" in job
        assert 'https://{INDEX_HOST}/pypi/' in job
        assert (
            'if:'
            not in job.split('Set up verification Python')[1].split('shell: bash')[0]
        )
        assert '--no-deps --only-binary=:all:' in job
        download = job.index('--index-url "https://$INDEX_HOST/simple/"')
        assert 'timeout 45s "${pip_cmd[@]}" download' in job
        assert 'downloads="downloads-$attempt"' in job
        assert '--dest "$downloads"' in job
        count = job.index('${#published[@]} -ne 1')
        compare = job.index('cmp "$expected" "${published[0]}"')
        install = job.index('install --index-url https://pypi.org/simple/')
        assert job.index('unset PYTHONPATH PYTHONHOME VIRTUAL_ENV') < job.index(
            'python -m venv env',
        )
        assert download < count
        assert count < compare
        assert compare < install
        assert '--only-binary=:all: "${published[0]}"' in job[install:]
        assert 'reported=$(timeout 30s "$@" --version)' in job[install:]
        assert 'test "$reported" = "MODEL $VERSION"' in job[install:]
        assert 'timeout 30s "$@" --help' in job[install:]
        for command in ('env/bin/model', 'env/bin/python -I -m modellang_core'):
            assert f'verify_cli {command}' in job[install:]
        assert "env/bin/python -I -c 'from modellang_core import v1'" in job[install:]
        assert install < job.index('model self-test --json')
        summary = job.split('- name: Summarize published package verification', 1)[1]
        assert 'if: always()\n' in summary
        assert 'https://{host}/project/modellang-core/' in summary
        assert 'VERIFICATION_OUTCOME: ${{ job.status }}' in summary
        assert 'INSTALLATION_OUTCOME: ${{ steps.verify.outcome }}' in summary
        assert '## {index} Package Verification' in summary
        assert '| Package Version |' in summary
        assert '| Verification Result |' in summary


# !SECTION
