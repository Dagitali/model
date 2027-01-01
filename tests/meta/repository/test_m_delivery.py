"""
:mod:`tests.meta.repository.test_m_delivery` module.

Test GitFlow delivery and distribution metadata.

Notes
-----
Create release tags only in temporary repositories.
"""

import json
import os
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
from collections.abc import Callable
from io import BytesIO
from pathlib import Path
from typing import Self
from unittest.mock import patch
from zipfile import ZipFile

import pytest

from tests.support.subtests import SubtestSuite
from tools.prepare_release import prepare
from tools.release_policy import development_version, main, records, select
from tools.release_version import CLIENTS
from tools.test_dist import verify_sdk
from tools.verify_distributions import (
    CYCLE_BASELINE,
    GUIDES,
    ROOT_DOCUMENTS,
    verify_client_version,
    verify_metadata,
    verify_payload,
)

from . import ROOT

# SECTION: TESTS


class TestDelivery(SubtestSuite):
    """Exercise GitFlow delivery and distribution metadata."""

    @pytest.mark.parametrize(
        'member',
        [
            'MANUAL.md',
            'docs/editor/README.md',
            CYCLE_BASELINE,
            'tests/integration/sdk/test_i_protocol.py',
        ],
    )
    @pytest.mark.parametrize(
        ('destination', 'copies', 'stale'),
        [
            pytest.param(None, 0, False, id='missing'),
            pytest.param('docs/other/README.md', 1, False, id='misplaced'),
            pytest.param(None, 2, False, id='duplicate'),
            pytest.param(None, 1, True, id='stale'),
        ],
    )
    def test_archive_member(
        self: Self,
        tmp_path: Path,
        member: str,
        destination: str | None,
        copies: int,
        stale: bool,
    ) -> None:
        """
        Require one matching member at its full source archive path.

        Parameters
        ----------
        tmp_path : Path
            Temporary checkout and archive directory.
        member : str
            Document, dependency baseline, or client suite to check.
        destination : str
            Archive path for the test copy, or None for the original path.
        copies : int
            Number of copies to include.
        stale : bool
            Substitute the index for the member content.
        """
        marker = 'modellang_core/py.typed'
        wheel = tmp_path / 'test.whl'
        source = tmp_path / 'test.tar.gz'
        with ZipFile(wheel, 'w') as whl:
            whl.write(ROOT / marker, marker)
        with tarfile.open(source, 'w:gz') as archive:
            for name in (
                marker,
                *ROOT_DOCUMENTS,
                'docs/README.md',
                CYCLE_BASELINE,
                *GUIDES,
                'tests/integration/sdk/test_i_protocol.py',
            ):
                path = tmp_path / name
                path.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(ROOT / name, path)
                if name != member:
                    archive.add(path, f'modellang_core-1/{name}')
            content = ROOT / ('docs/README.md' if stale else member)
            for _ in range(copies):
                archive.add(content, f'modellang_core-1/{destination or member}')
        with (
            patch('tools.verify_distributions.ROOT', tmp_path),
            patch.dict('tools.verify_distributions.EXAMPLES', clear=True),
            patch('tools.verify_distributions.EXECUTION_FIXTURES', ()),
            pytest.raises(ValueError, match=re.escape(member)),
        ):
            verify_payload(wheel, source, '1')

    @pytest.mark.parametrize(
        ('target', 'original', 'replacement', 'error'),
        [
            ('wheel_license', None, None, 'LICENSE'),
            ('wheel_license', None, b'MIT License', 'LICENSE'),
            ('source_license', None, None, 'LICENSE'),
            ('source_license', None, b'MIT License', 'LICENSE'),
            ('wheel', None, None, 'METADATA'),
            ('source', None, None, 'PKG-INFO'),
            ('wheel', b'modellang-core', b'other', 'Name'),
            ('source', b'0.1.0.dev1230002', b'0.1.0', 'Version'),
            ('wheel', b'0.1.0.dev1230002', b'0.1.0', 'Version'),
            ('source', b'Name:', b'Name: other\nName:', 'Name'),
            ('source', b'text/markdown', b'text/plain', 'Content-Type'),
            ('wheel', b'text/markdown', b'text/plain', 'Content-Type'),
            ('wheel', b'MIT', b'BSD', 'License-Expression'),
            ('source', b'License-File: LICENSE\n', b'', 'License-File'),
            ('source', b'\n\n', b'\n\n[Manual](MANUAL.md)\n', 'description'),
            ('valid', None, None, None),
        ],
    )
    def test_archive_metadata(
        self: Self,
        tmp_path: Path,
        target: str,
        original: bytes | None,
        replacement: bytes | None,
        error: str | None,
    ) -> None:
        """
        Validate both archives even when their filenames are correct.

        Reject missing or changed license notices, inconsistent identities,
        ambiguous fields, and invalid package descriptions.

        Parameters
        ----------
        tmp_path : Path
            Isolated directory for this wheel and source archive.
        target : str
            Member to change, or valid for the unmodified pair.
        original : bytes or None
            Field fragment to replace, or None for an entire member.
        replacement : bytes or None
            Replacement field, description, or notice. None omits a member.
        error : str or None
            Expected diagnostic fragment, or None for valid metadata.
        """
        version = '0.1.0' if target.endswith('_license') else '0.1.0.dev1230002'
        prefix = f'modellang_core-{version}'
        wheel = tmp_path / f'{prefix}-py3-none-any.whl'
        source = tmp_path / f'{prefix}.tar.gz'
        license_text = (ROOT / 'LICENSE').read_bytes()
        headers = (
            f'Name: modellang-core\nVersion: {version}\n'
            'Description-Content-Type: text/markdown\n'
            'License-Expression: MIT\nLicense-File: LICENSE\n'
        ).encode()
        valid = headers + b'\n' + (ROOT / 'docs/PYPI.md').read_bytes()
        members: dict[str, bytes | None] = {
            'wheel': valid,
            'source': valid,
            'wheel_license': license_text,
            'source_license': license_text,
        }
        if original is not None:
            assert original in valid and replacement is not None
            members[target] = valid.replace(original, replacement, 1)
        elif target != 'valid':
            members[target] = replacement
        with ZipFile(wheel, 'w') as package:
            for key, name in [
                ('wheel', 'METADATA'),
                ('wheel_license', 'licenses/LICENSE'),
            ]:
                if (data := members[key]) is not None:
                    package.writestr(f'{prefix}.dist-info/{name}', data)
        with tarfile.open(source, 'w:gz') as archive:
            for key, name in [('source', 'PKG-INFO'), ('source_license', 'LICENSE')]:
                if (data := members[key]) is not None:
                    info = tarfile.TarInfo(f'{prefix}/{name}')
                    info.size = len(data)
                    archive.addfile(info, BytesIO(data))
        if error is None:
            verify_metadata(wheel, source, version)
        else:
            with pytest.raises(ValueError, match=error) as caught:
                verify_metadata(wheel, source, version)
            assert (wheel if target.startswith('wheel') else source).name in str(
                caught.value,
            )

    @pytest.mark.parametrize('artifact', ['wheel', 'source'])
    @pytest.mark.parametrize(
        'member, original, replacement',
        [
            ('__main__.py', b'original', None),
            ('cli/sdk.py', b'original', b'# stale adapter'),
            ('interactive/registry.py', b'original', None),
            ('sdk/protocol.py', b'original', None),
            ('protocol.py', None, b'# obsolete transport'),
            ('runtime/execution.py', b'original', b'# stale runner'),
            ('execution.py', None, b'# obsolete runner'),
            ('language/composition.py', b'', None),
            ('reasoning/binding.py', b'', None),
            ('presentation/rendering.py', b'', None),
            ('interop/lean_proofs.py', b'', None),
            ('science/__init__.py', b'', None),
            ('math/expressions/__init__.py', b'', None),
            ('math/expressions/parser.py', b'original', b'# stale module'),
            ('math/expressions.py', None, b'# obsolete module'),
            ('logic/proofs/__init__.py', b'', None),
            ('logic/proofs/search.py', b'original', b'# stale module'),
            ('logic/search.py', None, b'# obsolete module'),
            ('tech/computer_science.py', b'original', None),
            ('py.typed', b'', None),
            ('stdlib/category.model', b'original', b'# stale ontology'),
            ('elements.csv', b'original', b''),
        ],
    )
    def test_archive_payload(
        self: Self,
        tmp_path: Path,
        artifact: str,
        member: str,
        original: bytes | None,
        replacement: bytes | None,
    ) -> None:
        """
        Reject a broken package even when the other archive is intact.

        Parameters
        ----------
        tmp_path : Path
            Directory for the temporary archives.
        artifact : str
            Archive to damage.
        member : str
            Target path relative to the package.
        original : bytes or None
            Checkout content or None for an obsolete module.
        replacement : bytes or None
            Stale content or None to omit the member.
        """
        wheel = tmp_path / 'test.whl'
        source = tmp_path / 'test.tar.gz'
        target = f'modellang_core/{member}'
        marker = 'modellang_core/py.typed'
        files = {marker: b''}
        if original is not None:
            files[target] = original
        for name, data in files.items():
            path = tmp_path / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
        damaged = files.copy()
        if replacement is None:
            del damaged[target]
        else:
            damaged[target] = replacement
        with ZipFile(wheel, 'w') as whl:
            for name, data in (damaged if artifact == 'wheel' else files).items():
                whl.writestr(name, data)
        with tarfile.open(source, 'w:gz') as archive:
            for name, data in (damaged if artifact == 'source' else files).items():
                info = tarfile.TarInfo(f'modellang_core-1/{name}')
                info.size = len(data)
                archive.addfile(info, BytesIO(data))
        with (
            patch('tools.verify_distributions.ROOT', tmp_path),
            patch.dict('tools.verify_distributions.EXAMPLES', clear=True),
            patch('tools.verify_distributions.EXECUTION_FIXTURES', ()),
            pytest.raises(ValueError, match=re.escape(target)) as caught,
        ):
            verify_payload(wheel, source, '1')
        assert (wheel if artifact == 'wheel' else source).name in str(caught.value)

    def test_build_vsix_from_source_archive(
        self: Self,
        tmp_path: Path,
    ) -> None:
        """
        Package files with timestamps earlier than the ZIP epoch.

        Parameters
        ----------
        tmp_path : Path
            Extracted source tree with reproducible timestamps.
        """
        for name in (
            'tools/build_vsix.py',
            'editors/vscode/package.json',
            'LICENSE',
            'ROADMAP.md',
        ):
            path = tmp_path / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes((ROOT / name).read_bytes())
            os.utime(path, (1, 1))
        subprocess.run(
            [sys.executable, 'tools/build_vsix.py'],
            cwd=tmp_path,
            env={**os.environ, 'PYTHON_DIST_DIR': 'dist'},
            check=True,
        )
        package = tmp_path / 'editors/vscode/package.json'
        version = json.loads(package.read_bytes())['version']
        with ZipFile(tmp_path / f'dist/model-language-{version}.vsix') as archive:
            assert archive.read('extension/package.json') == package.read_bytes()

    @pytest.mark.parametrize(
        ('artifact', 'member', 'data'),
        [
            (
                'dagitali-model-1.2.3.tgz',
                'package/package.json',
                b'{"version":"1.2.2"}',
            ),
            (
                'model-language-1.2.3.vsix',
                'extension/package.json',
                b'{"version":"1.2.2"}',
            ),
            (
                'model-language-1.2.3.vsix',
                'extension.vsixmanifest',
                b'<PackageManifest><Identity Version="1.2.2"/></PackageManifest>',
            ),
        ],
    )
    def test_client_drift(
        self: Self,
        artifact: str,
        member: str,
        data: bytes,
    ) -> None:
        """
        Identify stale client metadata inside a correctly named package.

        Parameters
        ----------
        artifact, member : str
            Archive and internal manifest names.
        data : bytes
            Stale manifest payload.
        """
        with pytest.raises(ValueError) as caught:
            verify_client_version(Path(artifact), member, data, '1.2.3')
        assert f'{artifact}/{member}' in str(caught.value)
        assert '1.2.2' in str(caught.value)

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

    def test_development_version(self: Self) -> None:
        """Keep the declared release target across builds and retries."""
        for target in ('0.1.0', '0.1.0-rc.2'):
            with self.subtests.test(target=target):
                assert development_version(target, '123', '1') == '0.1.0.dev1230001'
                assert development_version(target, '123', '2') == '0.1.0.dev1230002'
        assert development_version('0.0.0', '123', '2') == '0.0.0.dev1230002'
        with pytest.raises(ValueError):
            development_version('0.1.0', 'bad', '1')

    @pytest.mark.skipif(not shutil.which('uv'), reason='uv required for lock refresh')
    @pytest.mark.parametrize(
        ('args', 'distribution', 'client'),
        [
            (['--release-version', 'v0.2.0'], '0.2.0', '0.2.0'),
            (['--release-version', '0.2.0-rc.2'], '0.2.0rc2', '0.2.0-rc.2'),
            (['--development'], '0.1.0.dev1230002', '0.1.0-dev.1230002'),
        ],
    )
    def test_prepare(
        self: Self,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
        capsys: pytest.CaptureFixture[str],
        args: list[str],
        distribution: str,
        client: str,
    ) -> None:
        """
        Compare preview, write, and repeat runs with a real offline uv lock.

        Parameters
        ----------
        tmp_path : Path
            Disposable checkout without external dependencies.
        monkeypatch : pytest.MonkeyPatch
            Isolate workflow inputs and working directory.
        capsys : pytest.CaptureFixture
            Capture the manifest diff.
        args : list of str
            Preparation arguments.
        distribution, client : str
            Python and client version spellings.
        """
        monkeypatch.chdir(tmp_path)
        monkeypatch.setenv('UV_OFFLINE', '1')
        monkeypatch.setenv('UV_CACHE_DIR', str(tmp_path / 'cache'))
        monkeypatch.setenv('UV_FROZEN', '0')
        monkeypatch.setenv('GITHUB_RUN_ID', '123')
        monkeypatch.setenv('GITHUB_RUN_ATTEMPT', '2')
        output = tmp_path / 'outputs'
        monkeypatch.setenv('GITHUB_OUTPUT', str(output))
        project = tmp_path / 'pyproject.toml'
        source = (
            '[project]\nname = "modellang-core"\nversion = "0.1.0rc2"\n'
            'requires-python = ">=3.13"\n[tool.uv]\npackage = true\n'
            '[tool.demo]\nversion = "0.1.0rc2"\n'
        )
        project.write_text(source)
        subprocess.run(['uv', 'lock'], check=True)
        monkeypatch.setenv('UV_FROZEN', '1')
        for name in (
            *CLIENTS,
            'modellang_core/cli/main.py',
            'modellang_core/editor/server.py',
        ):
            path = tmp_path / name
            path.parent.mkdir(exist_ok=True, parents=True)
            if name in CLIENTS:
                path.write_text('{\n  "version": "0.1.0-rc.2"\n}\n')
            else:
                path.write_bytes((ROOT / name).read_bytes())
        files = ['pyproject.toml', 'uv.lock', *CLIENTS]
        before = {name: Path(name).read_bytes() for name in files}
        argv = ['release_policy.py', 'prepare', *args]
        monkeypatch.setattr('sys.argv', argv)
        with patch('tools.release_policy.records', return_value='0.1.0-rc.2'):
            main()
            preview = capsys.readouterr().out
            for name in files:
                assert f'+++ b/{name}' in preview
                assert Path(name).read_bytes() == before[name]
            assert not output.exists()
            argv.append('--write')
            main()
            assert capsys.readouterr().out == preview
            assert project.read_text() == source.replace('0.1.0rc2', distribution, 1)
            assert Path('uv.lock').read_bytes() == before['uv.lock'].replace(
                b'0.1.0rc2',
                distribution.encode(),
                1,
            )
            for name in CLIENTS:
                assert json.loads(Path(name).read_bytes())['version'] == client
            if '--development' in args:
                assert output.read_text() == f'version={distribution}\n'
            else:
                assert not output.exists()
            written = {name: Path(name).stat().st_mtime_ns for name in files}
            main()
            assert (
                capsys.readouterr().out.strip()
                == 'Release manifests already synchronized.'
            )
            assert written == {name: Path(name).stat().st_mtime_ns for name in files}
        for name in ('modellang_core/cli/main.py', 'modellang_core/editor/server.py'):
            assert Path(name).read_bytes() == (ROOT / name).read_bytes()

    def test_prepare_rejects_dependency_changes(
        self: Self,
        tmp_path: Path,
    ) -> None:
        """
        Reject a changed dependency before writing any manifest.

        Parameters
        ----------
        tmp_path : Path
            Temporary copy of the release files.
        """
        files = ['pyproject.toml', 'uv.lock', *CLIENTS]
        for name in files:
            path = tmp_path / name
            path.parent.mkdir(exist_ok=True, parents=True)
            path.write_bytes((ROOT / name).read_bytes())

        def resolve(
            command: list[str],
            *,
            cwd: Path,
            **options: object,
        ) -> None:
            """
            Simulate a successful resolution with an extra dependency.

            Parameters
            ----------
            command : list of str
                Expected uv invocation.
            cwd : Path
                Temporary lockfile directory.
            **options : object
                Additional subprocess settings.
            """
            assert command == ['uv', 'lock']
            lock = cwd / 'uv.lock'
            lock.write_text(
                re.sub(
                    r'(name = "modellang-core"\nversion = ")[^"]+',
                    r'\g<1>0.2.0',
                    lock.read_text(),
                ),
            )
            with lock.open('a') as stream:
                stream.write('\n[[package]]\nname = "unexpected"\nversion = "1"\n')

        with (
            patch('tools.prepare_release.subprocess.run', resolve),
            pytest.raises(ValueError, match='uv.lock'),
        ):
            prepare(tmp_path, '0.2.0', write=True)
        for name in files:
            assert (tmp_path / name).read_bytes() == (ROOT / name).read_bytes()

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

    def test_records_and_branch(self: Self) -> None:
        """Check release records against branch selection."""
        with (
            tempfile.TemporaryDirectory() as tmp,
            patch('tools.release_policy.render_records'),
            patch('tools.release_policy.verify_manifests'),
        ):
            root = Path(tmp)
            directory = root / 'docs/releases'
            directory.mkdir(parents=True)
            (root / 'pyproject.toml').write_text('[project]\nversion = "0.1.0"\n')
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

    def test_release_tag(
        self: Self,
        git: Callable[..., str],
    ) -> None:
        """
        Check the release tag against package metadata.

        Parameters
        ----------
        git : Callable
            Isolated command runner for the temporary delivery repository.
        """
        git('init', '-q', '-b', 'main')
        git('commit', '--allow-empty', '-qm', 'sample')
        sha = git('rev-parse', 'HEAD')
        git('update-ref', 'refs/remotes/origin/main', sha)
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

    @pytest.mark.parametrize('origin', ['checkout', 'installed', 'module'])
    def test_sdk_failure(
        self: Self,
        tmp_path: Path,
        origin: str,
    ) -> None:
        """
        Identify the failing SDK process and surface its captured error.

        Parameters
        ----------
        tmp_path : Path
            Disposable installation directory.
        origin : str
            SDK process that exits unsuccessfully.
        """
        (tmp_path / 'spec').mkdir()
        (tmp_path / 'spec/sdk-v1-cases.json').write_text('[]', encoding='utf8')
        failure = subprocess.CompletedProcess(['sdk'], 1, '', 'missing dependency\n')
        success = subprocess.CompletedProcess(['sdk'], 0, '', '')
        results = [success] * ('checkout', 'installed', 'module').index(origin) + [
            failure,
        ]
        with (
            patch('tools.test_dist.subprocess.run', side_effect=results),
            pytest.raises(ValueError) as caught,
        ):
            verify_sdk(
                tmp_path,
                tmp_path / 'model',
                tmp_path / 'python',
                {},
                Path('example.whl'),
            )
        assert str(caught.value) == (
            f'example.whl: {origin} SDK exited with status 1: missing dependency'
        )


# !SECTION
