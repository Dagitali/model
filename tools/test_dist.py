"""Install exactly one MODEL wheel and sdist independently outside the checkout."""

import argparse
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path


def smoke(folder: Path) -> None:
    match = re.search(
        r'^version = "([^"]+)"$',
        Path('pyproject.toml').read_text(encoding='utf8'),
        re.M,
    )
    if not match:
        raise ValueError('Missing distribution version')
    version = match[1]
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
            bindir = root / 'env' / ('Scripts' if os.name == 'nt' else 'bin')

            def run(*args: str | Path, root: Path = root) -> None:
                subprocess.run(args, check=True, cwd=root)

            run('uv', 'venv', '--python', sys.executable, 'env')
            python = bindir / ('python.exe' if os.name == 'nt' else 'python')
            cli = bindir / ('model.exe' if os.name == 'nt' else 'model')
            run('uv', 'pip', 'install', '--python', python, package.resolve())
            run('uv', 'pip', 'check', '--python', python)
            run(
                python,
                '-I',
                '-c',
                "from modellang_core import v1; from importlib.metadata import version; import sys; assert v1.API_VERSION == 1 and version('modellang-core') == sys.argv[1]",
                version,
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
    smoke(parser.parse_args().folder)
