"""Test MODEL installations independently outside the checkout."""

import argparse
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path


def smoke(
    folder: Path,
    *,
    check_types: bool = False,
) -> None:
    """
    Install the wheel and source archive in independent environments.

    Parameters
    ----------
    folder : Path
        Directory with exactly one wheel and one source archive.
    check_types : bool, optional
        Run the development mypy against the installed client.

    Raises
    ------
    ValueError
        If the artifacts or CLI version disagree with metadata.
    subprocess.CalledProcessError
        If installation, metadata validation or a self-test fails.
    """
    match = re.search(
        r'^version = "([^"]+)"$',
        Path('pyproject.toml').read_text(encoding='utf8'),
        re.M,
    )
    if not match:
        raise ValueError('Missing distribution version')
    version = match[1]
    client_source = Path('tests/e2e/test_e_typed_client.py').read_bytes()
    wheels = list(folder.glob('*.whl'))
    sources = list(folder.glob('*.tar.gz'))
    prefix = f'modellang_core-{version}'
    if [p.name for p in wheels + sources] != [
        prefix + '-py3-none-any.whl',
        prefix + '.tar.gz',
    ]:
        raise ValueError('Expected exactly one matching wheel and source distribution')
    for package in wheels + sources:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            client = root / 'typed_client.py'
            client.write_bytes(client_source)
            bindir = root / 'env' / ('Scripts' if os.name == 'nt' else 'bin')

            def run(
                *args: str | Path,
                root: Path = root,
            ) -> None:
                """
                Run a check outside the repository.

                Parameters
                ----------
                *args : str or Path
                    Executable and its arguments.
                root : Path, optional
                    Temporary working directory.

                Raises
                ------
                subprocess.CalledProcessError
                    If the command exits unsuccessfully.
                """
                subprocess.run(args, check=True, cwd=root)

            run('uv', 'venv', '--python', sys.executable, 'env')
            python = bindir / ('python.exe' if os.name == 'nt' else 'python')
            cli = bindir / ('model.exe' if os.name == 'nt' else 'model')
            run('uv', 'pip', 'install', '--python', python, package.resolve())
            run('uv', 'pip', 'check', '--python', python)
            run(python, '-I', client, version)
            if check_types:
                run(
                    sys.executable,
                    '-m',
                    'mypy',
                    '--strict',
                    '--no-incremental',
                    '--python-executable',
                    python,
                    client,
                )
            run(cli, 'self-test', '--json')
            result = subprocess.check_output(
                [cli, '--version'], cwd=root, text=True
            ).strip()
            if result != 'MODEL ' + version.replace('rc', '-rc.'):
                raise ValueError(f'Unexpected CLI version {result}')
            print(package.name, result)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder', type=Path)
    parser.add_argument('--check-types', action='store_true')
    args = parser.parse_args()
    smoke(args.folder, check_types=args.check_types)
