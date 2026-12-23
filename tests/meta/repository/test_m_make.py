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
from unittest import TestCase, skipUnless

from tools.release_policy import read_version

from . import ROOT

# SECTION: TESTS


@skipUnless(shutil.which('make') and shutil.which('sh'), 'GNU Make and sh required')
class MakeEnvironmentTests(TestCase):
    """
    Exercise both environment layouts using Make's own variable expansion.
    """

    def test_environment_paths(self) -> None:
        """Keep drive letters, network shares and spaces intact in PATH."""
        cases = (
            ('Windows_NT', r'C:\Dev Tools\env', 'C:/Dev Tools/env/Scripts', ';'),
            ('Windows_NT', r'\\host\dev\env', '//host/dev/env/Scripts', ';'),
            ('Windows_NT', 'local env', 'local env/Scripts', ';'),
            ('Linux', '/opt/dev tools', '/opt/dev tools/bin', ':'),
            ('Linux', 'local env', 'local env/bin', ':'),
        )
        for system, directory, expected, separator in cases:
            with self.subTest(system=system, directory=directory):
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
                self.assertEqual(python, f'{expected}/{executable}')
                self.assertEqual(search, f'{expected}{separator}{path}')

    def test_release_changelog(self) -> None:
        """Require a specific dated entry with or without a tag prefix."""
        version = read_version(ROOT)
        for requested, error in (
            (version, None),
            (f'v{version}', None),
            ('', 'RELEASE_VERSION is required'),
            ('0.0.0-rc.999999', 'Missing dated section'),
        ):
            with self.subTest(version=requested):
                result = subprocess.run(
                    ['make', 'release-changelog', f'RELEASE_VERSION={requested}'],
                    cwd=ROOT,
                    capture_output=True,
                    text=True,
                )
                if error is None:
                    self.assertEqual(result.returncode, 0, result.stderr)
                else:
                    self.assertNotEqual(result.returncode, 0)
                    self.assertIn(error, result.stderr)

    def test_install_and_distribution_targets(self) -> None:
        """Keep runtime installs additive and verify a single release build."""
        plan = subprocess.run(
            ['make', '-n', 'install', 'test-full', 'PYTHON_DIST_DIR=release output'],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=True,
        ).stdout
        (sync,) = (line for line in plan.splitlines() if ' sync --locked' in line)
        self.assertIn('--no-default-groups', sync)
        self.assertIn('--inexact', sync)
        self.assertNotIn('--group quality', sync)
        self.assertEqual(plan.count('tools/verify_release.py'), 1)
        self.assertIn('--out-dir "release output"', plan)
        self.assertIn('--pack-destination "release output"', plan)
        self.assertEqual(
            plan.count('tools/test_dist.py "release output" --check-types'),
            1,
        )
        self.assertLess(
            plan.index('tools/verify_release.py'),
            plan.index('tools/test_dist.py'),
        )

    def test_windows_uv_path(self) -> None:
        """
        Keep the executable inherited from uv run intact in shell recipes.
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
            with self.subTest(command=command):
                self.assertIn(f'"C:/Program Files/uv/uv.exe" {command} ', plan)

    @skipUnless(shutil.which('uv'), 'uv required for fresh environments')
    def test_venv_bootstrap(self) -> None:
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
            self.assertNotEqual(rejected.returncode, 0)
            self.assertIn('Python >=4.0', rejected.stderr)
            self.assertFalse(directory.exists())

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
            self.assertEqual(len(interpreters), 1, created.stdout)
            interpreter = interpreters[0]
            self.assertTrue(interpreter.parent.parent.samefile(directory))

    def test_venv_requires_dedicated_directory(self) -> None:
        """Reject empty paths, the checkout and filesystem roots before uv."""
        for directory in ('', '.', 'tests/..', ROOT.anchor):
            with self.subTest(directory=directory):
                result = subprocess.run(
                    ['make', 'venv', f'VENV_DIR={directory}', 'UV=false'],
                    cwd=ROOT,
                    capture_output=True,
                    text=True,
                )
                self.assertNotEqual(result.returncode, 0)
                self.assertIn('dedicated environment directory', result.stderr)

    def test_venv_reuse(self) -> None:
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
            self.assertNotEqual(invalid.returncode, 0)
            self.assertIn('not a usable virtual environment', invalid.stderr)
            self.assertEqual(marker.read_text(encoding='utf8'), 'keep')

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
            self.assertIn('Using existing environment', reused.stdout)
            self.assertIn(f'VENV_DIR = {directory.as_posix()}', reused.stdout)
            self.assertEqual(marker.read_text(encoding='utf8'), 'keep')


# !SECTION
