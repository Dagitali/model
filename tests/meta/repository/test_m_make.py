"""Check GNU Make environment selection without installing any tools."""

import shutil
import subprocess
from unittest import TestCase, skipUnless

from . import ROOT


@skipUnless(shutil.which('make') and shutil.which('sh'), 'GNU Make and sh required')
class MakeEnvironmentTests(TestCase):
    """Exercise both environment layouts using Make's own variable expansion."""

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
