"""
:mod:`tools.test_dist` module.

Test MODEL installations independently outside the checkout.
"""

import argparse
import os
import re
import subprocess
import sys
import tarfile
import tempfile
from email.parser import BytesHeaderParser
from pathlib import Path
from zipfile import ZipFile

# SECTION: FUNCTIONS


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
        If installation, metadata validation, or a self-test fails.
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
    verify_metadata(wheels[0], sources[0], version)
    environment = os.environ.copy()
    for key in ('PYTHONPATH', 'PYTHONHOME', 'VIRTUAL_ENV'):
        environment.pop(key, None)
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
                subprocess.run(args, check=True, cwd=root, env=environment)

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
            expected = 'MODEL ' + version.replace('rc', '-rc.')
            for command in ((cli,), (python, '-I', '-m', 'modellang_core')):
                result = subprocess.check_output(
                    [*command, '--version'],
                    cwd=root,
                    env=environment,
                    text=True,
                ).strip()
                if result != expected:
                    raise ValueError(f'Unexpected version from {command}: {result}')
                subprocess.run(
                    [*command, '--help'],
                    cwd=root,
                    env=environment,
                    stdout=subprocess.DEVNULL,
                    check=True,
                )
            print(package.name, expected)


def verify_metadata(
    wheel: Path,
    source: Path,
    version: str,
) -> None:
    """
    Check both archives before installation can regenerate metadata.

    Parameters
    ----------
    wheel : pathlib.Path
        Built wheel.
    source : pathlib.Path
        Source distribution from the same build.
    version : str
        Expected Python package version from the project metadata.

    Raises
    ------
    ValueError
        If metadata is missing, ambiguous, or inconsistent with the project.
    """
    root = Path(__file__).resolve().parents[1]
    license_text = (root / 'LICENSE').read_bytes()
    if not license_text.strip():
        raise ValueError('Empty project LICENSE')
    prefix = f'modellang_core-{version}'
    with ZipFile(wheel) as package:
        names = [n for n in package.namelist() if n.endswith('.dist-info/METADATA')]
        if names != [f'{prefix}.dist-info/METADATA']:
            raise ValueError(f'Expected one matching METADATA in {wheel.name}')
        wheel_data = package.read(names[0])
        notice = f'{prefix}.dist-info/licenses/LICENSE'
        if (
            package.namelist().count(notice) != 1
            or package.read(notice) != license_text
        ):
            raise ValueError(f'Expected one matching LICENSE in {wheel.name}')
    with tarfile.open(source, 'r:gz') as archive:
        entries = [
            m
            for m in archive
            if m.name.count('/') == 1 and m.name.endswith('/PKG-INFO')
        ]
        if (
            len(entries) != 1
            or entries[0].name != f'{prefix}/PKG-INFO'
            or not entries[0].isfile()
        ):
            raise ValueError(f'Expected one matching PKG-INFO in {source.name}')
        stream = archive.extractfile(entries[0])
        if stream is None:
            raise ValueError(f'Unreadable PKG-INFO in {source.name}')
        with stream:
            source_data = stream.read()
        notices = [m for m in archive if m.name == f'{prefix}/LICENSE']
        if len(notices) != 1 or not notices[0].isfile():
            raise ValueError(f'Expected one regular LICENSE in {source.name}')
        stream = archive.extractfile(notices[0])
        if stream is None:
            raise ValueError(f'Unreadable LICENSE in {source.name}')
        with stream:
            if stream.read() != license_text:
                raise ValueError(f'Incorrect LICENSE in {source.name}')
    description = (root / 'docs/PYPI.md').read_text(encoding='utf8').strip()
    for path, data in ((wheel, wheel_data), (source, source_data)):
        metadata = BytesHeaderParser().parsebytes(data)
        for field, expected in (
            ('Name', 'modellang-core'),
            ('Version', version),
            ('Description-Content-Type', 'text/markdown'),
            ('License-Expression', 'MIT'),
            ('License-File', 'LICENSE'),
        ):
            if metadata.get_all(field) != [expected]:
                raise ValueError(f'Expected {field}: {expected} in {path.name}')
        body = data.decode('utf8').replace('\r\n', '\n').partition('\n\n')[2]
        if body.strip() != description:
            raise ValueError(f'Expected docs/PYPI.md as the description in {path.name}')


# !SECTION


# SECTION: MAIN ENTRY POINT


if __name__ == '__main__':
    parser = argparse.ArgumentParser(
        description='Test MODEL installations independently outside the checkout.',
    )
    parser.add_argument('folder', type=Path)
    parser.add_argument('--check-types', action='store_true')
    args = parser.parse_args()
    smoke(args.folder, check_types=args.check_types)


# !SECTION
