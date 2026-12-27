"""
:mod:`tools.release_version` module.

Share MODEL version rules with build tools before package installation.

Notes
-----
Load only the standard-library reader from this checkout. Importing the
package initializer would load application code on delivery runners.
"""

import json
import subprocess
import sys
import tomllib
from pathlib import Path
from runpy import run_path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from modellang_core.version import project_version as project_version
    from modellang_core.version import public_version as public_version
else:
    _reader = run_path(
        str(Path(__file__).resolve().parents[1] / 'modellang_core/version.py'),
    )
    project_version = _reader['project_version']
    public_version = _reader['public_version']

# SECTION: CONSTANTS

CLIENTS = ('sdk/node/package.json', 'editors/vscode/package.json')

# !SECTION


# SECTION: FUNCTIONS


def client_version(
    value: str,
) -> str:
    """
    Convert the distribution version to the client package spelling.

    Parameters
    ----------
    value : str
        Python distribution version.

    Returns
    -------
    str
        Stable, candidate, or development version in SemVer notation.
    """
    return public_version(value).replace('.dev', '-dev.')


def locked_project(
    lock: str,
) -> tuple[dict[str, object], dict[str, object]]:
    """
    Locate the project record in a parsed uv lockfile.

    Parameters
    ----------
    lock : str
        Full lockfile contents.

    Returns
    -------
    tuple
        Parsed lock and its unique local project entry.

    Raises
    ------
    ValueError
        If the checkout has no unique editable MODEL record.
    """
    data = tomllib.loads(lock)
    local = [
        item
        for item in data.get('package', [])
        if item.get('name') == 'modellang-core'
        and item.get('source', {}).get('editable') == '.'
    ]
    if len(local) != 1:
        raise ValueError('Expected one editable modellang-core in uv.lock')
    return data, local[0]


def require_version(
    location: str,
    actual: object,
    expected: str,
) -> None:
    """
    Report a version mismatch at the point where it was observed.

    Parameters
    ----------
    location : str
        Manifest, command, or packaged member.
    actual : object
        Observed value, including missing or malformed fields.
    expected : str
        Required spelling.

    Raises
    ------
    ValueError
        If the version differs.
    """
    if actual != expected:
        raise ValueError(f'{location}: expected {expected!r}, found {actual!r}')


def verify_manifests(
    root: Path,
    version: str,
) -> None:
    """
    Compare source manifests without resolving or changing dependencies.

    Parameters
    ----------
    root : Path
        Source checkout.
    version : str
        Expected Python distribution version.

    Raises
    ------
    ValueError
        If a release file is malformed or stale.
    """
    try:
        _, local = locked_project((root / 'uv.lock').read_text(encoding='utf8'))
    except tomllib.TOMLDecodeError as error:
        raise ValueError(f'uv.lock: {error}') from error
    require_version('uv.lock (modellang-core)', local.get('version'), version)
    for name in CLIENTS:
        try:
            manifest = json.loads((root / name).read_bytes())
        except json.JSONDecodeError as error:
            raise ValueError(f'{name}: {error}') from error
        require_version(name, manifest.get('version'), client_version(version))


def verify_runtime(
    root: Path,
    public: str,
) -> None:
    """
    Probe the checkout CLI and language server with the selected Python.

    Parameters
    ----------
    root : Path
        Checkout from which to launch the package.
    public : str
        Expected public release spelling.

    Raises
    ------
    ValueError
        If a client reports a stale version or invalid initialization.
    """
    command = [sys.executable, '-B', '-m', 'modellang_core']
    cli = subprocess.check_output([*command, '--version'], cwd=root, text=True)
    require_version('model --version', cli.strip(), f'MODEL {public}')
    request = b'{"jsonrpc":"2.0","id":1,"method":"initialize","params":{}}'
    frame = f'Content-Length: {len(request)}\r\n\r\n'.encode() + request
    reply = subprocess.check_output(
        [*command, 'lsp'],
        cwd=root,
        input=frame,
        timeout=30,
    )
    try:
        result = json.loads(reply.partition(b'\r\n\r\n')[2])['result']
        version = result['serverInfo']['version']
    except (ValueError, KeyError, TypeError) as error:
        raise ValueError('model lsp: invalid initialize response') from error
    require_version('model lsp initialize.serverInfo.version', version, public)


# !SECTION
