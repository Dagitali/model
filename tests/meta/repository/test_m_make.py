"""
:mod:`tests.meta.repository.test_m_make` module.

Test GNU Make environment selection.

Notes
-----
Use temporary environments to exercise interpreter and executable paths.
"""

import os
import shutil
import subprocess
import sys
import tempfile
import venv
from pathlib import Path
from typing import Self

import pytest

from tools.release_policy import read_version

from . import ROOT

# SECTION: TESTS


@pytest.mark.skipif(
    not (shutil.which('make') and shutil.which('sh')),
    reason='GNU Make and sh required',
)
class TestMakeEnvironment:
    """
    Exercise both environment layouts using Make's own variable expansion.
    """

    def test_environment_paths(
        self: Self,
        subtests: pytest.Subtests,
    ) -> None:
        """
        Keep drive letters, network shares and spaces intact in PATH.

        Parameters
        ----------
        subtests : pytest.Subtests
            Report each case independently.
        """
        cases = (
            ('Windows_NT', r'C:\Dev Tools\env', 'C:/Dev Tools/env/Scripts', ';'),
            ('Windows_NT', r'\\host\dev\env', '//host/dev/env/Scripts', ';'),
            ('Windows_NT', 'local env', 'local env/Scripts', ';'),
            ('Linux', '/opt/dev tools', '/opt/dev tools/bin', ':'),
            ('Linux', 'local env', 'local env/bin', ':'),
        )
        for system, directory, expected, separator in cases:
            with subtests.test(system=system, directory=directory):
                path = f'first{separator}second'
                result = subprocess.run(
                    [
                        'make',
                        '-s',
                        '-f',
                        '-',
                        'probe',
                        'PYTHON=python',
                        f'OS={system}',
                        f'VENV_DIR={directory}',
                    ],
                    cwd=ROOT,
                    input=(
                        f'PATH := {path}\n'
                        'include .make/python.mk\n'
                        '$(info $(CURDIR)|$(VENV_PYTHON)|$(PATH))\n'
                        'probe: ;\n'
                    ),
                    capture_output=True,
                    text=True,
                    check=True,
                )
                root, python, search = result.stdout.strip().split('|')
                if directory == 'local env':
                    expected = f'{root}/{expected}'
                executable = 'python.exe' if system == 'Windows_NT' else 'python'
                assert python == f'{expected}/{executable}'
                assert search == f'{expected}{separator}{path}'

    def test_release_changelog(
        self: Self,
        subtests: pytest.Subtests,
    ) -> None:
        """
        Require a specific dated entry with or without a tag prefix.

        Parameters
        ----------
        subtests : pytest.Subtests
            Report each case independently.
        """
        version = read_version(ROOT)
        for requested, error in (
            (version, None),
            (f'v{version}', None),
            ('', 'RELEASE_VERSION is required'),
            ('0.0.0-rc.999999', 'Missing dated section'),
        ):
            with subtests.test(version=requested):
                result = subprocess.run(
                    ['make', 'release-changelog', f'RELEASE_VERSION={requested}'],
                    cwd=ROOT,
                    capture_output=True,
                    text=True,
                )
                if error is None:
                    assert result.returncode == 0, result.stderr
                else:
                    assert result.returncode != 0
                    assert error in result.stderr

    def test_install_and_distribution_targets(self: Self) -> None:
        """Keep runtime installs additive and verify a single release build."""
        plan = subprocess.run(
            ['make', '-n', 'install', 'test-full', 'PYTHON_DIST_DIR=release output'],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=True,
        ).stdout
        (sync,) = (line for line in plan.splitlines() if ' sync --locked' in line)
        assert '--no-default-groups' in sync
        assert '--inexact' in sync
        assert '--group quality' not in sync
        assert plan.count('tools/verify_release.py') == 1
        assert '--out-dir "release output"' in plan
        assert '--pack-destination "release output"' in plan
        assert plan.count('-m pytest "tests/e2e"') == 1
        assert plan.index('tools/verify_release.py') < plan.index(
            '-m pytest "tests/e2e"',
        )

    def test_windows_uv_path(
        self: Self,
        subtests: pytest.Subtests,
    ) -> None:
        """
        Keep the executable inherited from uv run intact in shell recipes.

        Parameters
        ----------
        subtests : pytest.Subtests
            Report each case independently.
        """
        plan = subprocess.run(
            ['make', '-n', 'install', 'dev', 'build', 'OS=Windows_NT', 'PY=3.13'],
            cwd=ROOT,
            env=dict(os.environ, UV=r'C:\Program Files\uv\uv.exe'),
            capture_output=True,
            text=True,
            check=True,
        ).stdout
        for command in ('python find', 'run', 'venv', 'sync', 'pip check', 'build'):
            with subtests.test(command=command):
                assert f'"C:/Program Files/uv/uv.exe" {command} ' in plan

    @pytest.mark.skipif(
        not shutil.which('uv'),
        reason='uv required for fresh environments',
    )
    def test_venv_bootstrap(self: Self) -> None:
        """Check the version before creation and use the new interpreter."""
        with tempfile.TemporaryDirectory() as tmp:
            directory = Path(tmp) / 'new environment'
            env = dict(
                os.environ,
                UV_CACHE_DIR=str(Path(tmp) / 'cache'),
                UV_OFFLINE='1',
                VIRTUAL_ENV=sys.prefix,
            )
            env.pop('PYTHON', None)
            command = [
                'make',
                '--print-directory',
                'venv',
                'show-venv',
                f'VENV_DIR={directory.as_posix()}',
                f'PY={Path(sys.executable).as_posix()}',
            ]
            rejected = subprocess.run(
                [*command, 'MINIMUM_PYTHON_VERSION=4.0'],
                cwd=ROOT,
                env=env,
                capture_output=True,
                text=True,
            )
            assert rejected.returncode != 0
            assert 'Python >=4.0' in rejected.stderr
            assert not directory.exists()

            created = subprocess.run(
                command,
                cwd=ROOT,
                env=env,
                capture_output=True,
                text=True,
                check=True,
            )
            # Nested Make can print a directory message after sys.executable.
            paths = [Path(line) for line in created.stdout.splitlines()]
            interpreters = [path for path in paths if path.is_absolute()]
            assert len(interpreters) == 1, created.stdout
            interpreter = interpreters[0]
            assert interpreter.parent.parent.samefile(directory)

    @pytest.mark.parametrize('directory', ('', '.', 'tests/..', ROOT.anchor))
    def test_venv_requires_dedicated_directory(
        self: Self,
        directory: str,
    ) -> None:
        """
        Reject empty paths, the checkout and filesystem roots before uv.

        Parameters
        ----------
        directory : str
            Input for this case.
        """
        result = subprocess.run(
            ['make', 'venv', f'VENV_DIR={directory}', 'UV=false'],
            cwd=ROOT,
            capture_output=True,
            text=True,
        )
        assert result.returncode != 0
        assert 'dedicated environment directory' in result.stderr

    def test_venv_reuse(self: Self) -> None:
        """Reject unrelated directories and reuse an environment offline."""
        with tempfile.TemporaryDirectory() as tmp:
            directory = Path(tmp) / "O'Brien's quality tools"
            directory.mkdir()
            marker = directory / 'keep.txt'
            marker.write_text('keep', encoding='utf8')
            command = [
                'make',
                'venv',
                f'VENV_DIR={directory.as_posix()}',
                'UV=false',
            ]
            invalid = subprocess.run(
                command,
                cwd=ROOT,
                capture_output=True,
                text=True,
            )
            assert invalid.returncode != 0
            assert 'not a usable virtual environment' in invalid.stderr
            assert marker.read_text(encoding='utf8') == 'keep'

            venv.EnvBuilder(with_pip=False).create(directory)
            # Reuse and version checks need only the supplied Python executable.
            executable = 'Scripts/python.exe' if os.name == 'nt' else 'bin/python'
            reused = subprocess.run(
                [
                    *command,
                    'check-python-runtime',
                    'show-venv',
                    f'PY={(directory / executable).as_posix()}',
                ],
                cwd=ROOT,
                capture_output=True,
                text=True,
                check=True,
            )
            assert 'Using existing environment' in reused.stdout
            assert f'VENV_DIR = {directory.as_posix()}' in reused.stdout
            assert marker.read_text(encoding='utf8') == 'keep'


# !SECTION
