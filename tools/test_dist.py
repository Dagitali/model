"""
:mod:`tools.test_dist` module.

Test MODEL installations independently outside the checkout.
"""

import argparse
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING or __package__:
    from . import verify_distributions
    from .release_version import project_version, public_version, verify_manifests
else:
    import verify_distributions
    from release_version import project_version, public_version, verify_manifests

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
        If an archive, installed version, or example result is incorrect.
    subprocess.CalledProcessError
        If installation, metadata validation, or a self-test fails.
    """
    version = project_version(Path.cwd())
    public = public_version(version)
    verify_manifests(Path.cwd(), version)
    client_source = (
        Path(__file__).resolve().parents[1] / 'tests/e2e/test_e_typed_client.py'
    ).read_bytes()
    # Resolve every public name, including lazily loaded exports.
    export_probe = """
import modellang_core
from modellang_core import contracts, v1

for module in (modellang_core, contracts, v1):
    for name in sorted(module.__all__):
        obj = getattr(module, name)
        origin = f'{obj.__module__}.{obj.__qualname__}' if callable(obj) else repr(obj)
        print(module.__name__, name, origin)
"""
    exports = subprocess.check_output([sys.executable, '-c', export_probe])
    prefix = f'modellang_core-{version}'
    wheel = verify_distributions.release_artifact(
        folder,
        prefix + '-py3-none-any.whl',
        '.whl',
    )
    source = verify_distributions.release_artifact(
        folder,
        prefix + '.tar.gz',
        '.tar.gz',
    )
    verify_distributions.verify_metadata(wheel, source, version)
    fixtures = verify_distributions.verify_payload(wheel, source, version)
    environment = os.environ.copy()
    environment['PYTHONIOENCODING'] = 'utf-8'
    for key in ('PYTHONPATH', 'PYTHONHOME', 'VIRTUAL_ENV', 'MYPYPATH'):
        environment.pop(key, None)
    for package in (wheel, source):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for name, data in fixtures.items():
                target = root / name
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(data)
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
            try:
                run(python, '-I', client, version, public, cli.resolve())
            except subprocess.CalledProcessError as error:
                raise ValueError(f'{package.name}: installed client failed') from error
            installed = subprocess.check_output(
                [python, '-I', '-c', export_probe],
                cwd=root,
                env=environment,
            )
            if installed != exports:
                raise ValueError(f'{package.name}: public exports differ from checkout')
            run(cli, 'guide', '--run')
            typo = root / 'mouse.model'
            typo.write_bytes(b'ontology: Demo\nversion: 1\nclases:\n  - Mouse\n')
            preview = json.loads(
                subprocess.check_output(
                    [cli, 'fix', typo, '--dry-run', '--json'],
                    cwd=root,
                    env=environment,
                ),
            )
            if preview['applied'] or '+classes:' not in preview['diff']:
                raise ValueError(f'{package.name}: missing section repair preview')
            run(
                cli,
                'fix',
                typo,
                '--choice',
                'classes',
                '--revision',
                preview['revision'],
            )
            run(cli, 'diagnose', typo)
            run(cli, 'explain-error', 'E101')
            guide, signature, grammar = (
                json.loads(
                    subprocess.check_output(
                        [cli, *args, '--json'],
                        cwd=root,
                        env=environment,
                    ),
                )
                for args in (('guide', 'logic'), ('signature', 'implies'), ('grammar',))
            )
            if (
                guide['signature'] != signature
                or guide['grammar'] not in grammar['grammar']
            ):
                raise ValueError(
                    f'{package.name}: inconsistent installed language guide',
                )
            verify_sdk(root, cli, python, environment, package)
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
            run(cli, 'dictionary', '--define', 'StdGeometry.Square', '--json')
            # Exercise the installed resolver and bundled ontology paths.
            project = root / 'lesson'
            for stem in ('squares', 'deductions'):
                proof = root / 'examples' / 'proofs' / f'{stem}.modelproof'
                run(cli, 'verify', proof, '--against', proof.with_suffix('.model'))
            run(cli, 'init', project)
            (project / 'src/main.model').write_bytes(
                (root / 'examples/sciences/chemistry.model').read_bytes(),
            )
            run(cli, 'lock', project, '--offline')
            lock = project / 'model.lock'
            original = lock.read_bytes()
            run(cli, 'sync', project, '--frozen', '--offline')
            run(cli, 'test', project)
            if lock.read_bytes() != original:
                raise ValueError(f'{package.name}: frozen replay changed model.lock')
            for stem, fragment in verify_distributions.EXAMPLES.items():
                example = f'examples/{stem}.model'
                output = subprocess.check_output(
                    [cli, 'run', example],
                    cwd=root,
                    env=environment,
                    encoding='utf-8',
                )
                if fragment not in output:
                    raise ValueError(f'{package.name}: {example} expected {fragment!r}')
            expected = 'MODEL ' + public
            source_text = (
                'ontology: Status\nversion: 1\npropositions:\n  - P\n  - Q\n'
                'axioms:\n  fact: P\n'
            )
            for command in ((cli,), (python, '-I', '-m', 'modellang_core')):
                result = subprocess.check_output(
                    [*command, '--version'],
                    cwd=root,
                    env=environment,
                    text=True,
                ).strip()
                if result != expected:
                    raise ValueError(
                        f'{package.name}: expected {expected!r} from {command}, '
                        f'got {result!r}',
                    )
                help_text = subprocess.check_output(
                    [*command, '--help'],
                    cwd=root,
                    env=environment,
                )
                if not help_text.startswith(expected.encode('ascii') + b' '):
                    raise ValueError(
                        f'{package.name}: unexpected help version from {command}',
                    )
                for query, text, code, verdict in (
                    ('P', source_text, 0, 'PROVED'),
                    ('Q', source_text, 1, 'UNKNOWN'),
                    ('P', 'broken\n', 2, 'MODEL_ERROR'),
                ):
                    response = subprocess.run(
                        [*command, 'infer', 'prove', '-', query, '--json'],
                        input=text,
                        capture_output=True,
                        encoding='utf-8',
                        cwd=root,
                        env=environment,
                    )
                    stdout, stderr = response.stdout, response.stderr
                    unexpected = stdout if code == 2 else stderr
                    if response.returncode != code or unexpected:
                        raise ValueError(
                            f'{package.name}: {command} expected exit {code}, '
                            f'got {response.returncode}, '
                            f'stdout={stdout!r}, stderr={stderr!r}',
                        )
                    data = json.loads(stderr if code == 2 else stdout)
                    actual = data['error']['code'] if code == 2 else data['status']
                    if code == 2:
                        diagnostic = data['error']
                        location = (
                            diagnostic['path'],
                            diagnostic['line'],
                            diagnostic['column'],
                        )
                        if location != ('<stdin>', 1, 1):
                            raise ValueError(
                                f'{package.name}: {command} misplaced '
                                f'diagnostic at {location}',
                            )
                    if actual != verdict:
                        raise ValueError(
                            f'{package.name}: {command} expected {verdict}, '
                            f'got {actual}',
                        )
            print(package.name, expected)


def verify_sdk(
    root: Path,
    cli: Path,
    python: Path,
    environment: dict[str, str],
    package: Path,
) -> None:
    """
    Compare SDK v1 replies using identical input files and working paths.

    Parameters
    ----------
    root : Path
        Isolated directory containing the verified source fixtures.
    cli : Path
        Installed console script.
    python : Path
        Interpreter from the same disposable installation.
    environment : dict
        Environment without checkout paths.
    package : Path
        Artifact under test.

    Raises
    ------
    ValueError
        If any SDK process fails or their replies or diagnostics differ.
    """
    cases = json.loads((root / 'spec/sdk-v1-cases.json').read_bytes())
    requests = ''.join(
        json.dumps(dict(version=1, id=str(i), method=c['method'], params=c['params']))
        + '\n'
        for i, c in enumerate(cases, 1)
    )
    # Only the reference process may import the checkout.
    reference: subprocess.CompletedProcess[str] | None = None
    for origin, command, env in (
        (
            'checkout',
            [sys.executable, '-m', 'modellang_core', 'sdk'],
            {**environment, 'PYTHONPATH': str(Path.cwd())},
        ),
        ('installed', [str(cli), 'sdk'], environment),
        ('module', [str(python), '-I', '-m', 'modellang_core', 'sdk'], environment),
    ):
        result = subprocess.run(
            command,
            cwd=root,
            env=env,
            capture_output=True,
            encoding='utf-8',
            input=requests,
            check=False,
        )
        if result.returncode:
            detail = result.stderr.strip() or 'no stderr'
            raise ValueError(
                f'{package.name}: {origin} SDK exited with status '
                f'{result.returncode}: {detail}',
            )
        if len(result.stdout.splitlines()) != len(cases):
            raise ValueError(
                f'{package.name}: expected {len(cases)} SDK replies from {origin}',
            )
        if reference is None:
            reference = result
            continue
        if result.stderr != reference.stderr:
            raise ValueError(
                f'{package.name}: {origin} SDK stderr differs from checkout',
            )
        replies = zip(
            reference.stdout.splitlines(),
            result.stdout.splitlines(),
            strict=True,
        )
        for index, (left, right) in enumerate(replies, 1):
            if json.loads(left) != json.loads(right):
                raise ValueError(
                    f'{package.name}: {origin} SDK case {index} differs from checkout',
                )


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
