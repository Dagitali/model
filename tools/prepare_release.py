"""
:mod:`tools.prepare_release` module.

Preview or apply MODEL manifest changes after validating a temporary uv lock.
"""

import json
import os
import re
import subprocess
import tomllib
from difflib import unified_diff
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import TYPE_CHECKING

if TYPE_CHECKING or __package__:
    from .release_version import project_version, public_version
else:
    from release_version import project_version, public_version

# SECTION: CONSTANTS

CLIENTS = ('sdk/node/package.json', 'editors/vscode/package.json')

# !SECTION

# SECTION: FUNCTIONS


def apply_changes(
    root: Path,
    before: dict[str, str],
    after: dict[str, str],
    *,
    write: bool,
    label: str = 'manifests',
) -> None:
    """
    Print validated changes and optionally update only modified files.

    Parameters
    ----------
    root : Path
        Repository root.
    before : dict
        Original file contents by relative name.
    after : dict
        Updated file contents by relative name.
    write : bool
        Apply the displayed changes.
    label : str, optional
        Name of the synchronized file group.
    """
    changed = [name for name in before if before[name] != after[name]]
    if not changed:
        print(f'Release {label} already synchronized.')
    for name in changed:
        print(
            ''.join(
                unified_diff(
                    before[name].splitlines(True),
                    after[name].splitlines(True),
                    fromfile=f'a/{name}',
                    tofile=f'b/{name}',
                ),
            ),
            end='',
        )
    if write:
        for name in changed:
            (root / name).write_bytes(after[name].encode('utf8'))


def client_text(
    text: str,
    version: str,
    name: str,
) -> str:
    """
    Preserve client formatting and verify that only version changed.

    Parameters
    ----------
    text : str
        Original package manifest.
    version : str
        Client version in SemVer notation.
    name : str
        Manifest path for diagnostics.

    Returns
    -------
    str
        Updated JSON with the original whitespace.

    Raises
    ------
    ValueError
        If the manifest lacks a unique version field.
    """
    manifest = json.loads(text)
    manifest['version'] = version
    updated, count = re.subn(
        r'(?m)^([ \t]*"version"\s*:\s*)"[^"]*"',
        rf'\g<1>"{version}"',
        text,
    )
    if count != 1 or json.loads(updated) != manifest:
        raise ValueError(f'Expected one top-level version in {name}')
    return updated


def prepare(
    root: Path,
    target: str,
    *,
    write: bool = False,
) -> None:
    """
    Show exact manifest diffs and optionally apply the validated changes.

    Parameters
    ----------
    root : Path
        Checkout containing the four release files.
    target : str
        Validated Python distribution version.
    write : bool, optional
        Apply changes only after all files have passed validation.
    """
    before = {
        name: (root / name).read_bytes().decode('utf8')
        for name in ('pyproject.toml', 'uv.lock', *CLIENTS)
    }
    client = public_version(target).replace('.dev', '-dev.')
    after = {name: client_text(before[name], client, name) for name in CLIENTS}
    project = project_text(before['pyproject.toml'], project_version(root), target)
    after['pyproject.toml'] = project
    after['uv.lock'] = refreshed_lock(project, before['uv.lock'], target)
    apply_changes(root, before, after, write=write)


def project_text(
    text: str,
    current: str,
    target: str,
) -> str:
    """
    Replace only the static version field of the project table.

    Parameters
    ----------
    text : str
        Original project TOML.
    current : str
        Existing distribution version.
    target : str
        New distribution version.

    Returns
    -------
    str
        Project text with unrelated fields preserved.

    Raises
    ------
    ValueError
        If the project version cannot be replaced unambiguously.
    """
    field = (
        r'(?m)(^\[project\][^\n]*\n(?:^(?![ \t]*\[).*\n)*?'
        r"""^[ \t]*version[ \t]*=[ \t]*["'])"""
        + re.escape(current)
        + r"""(["'][ \t]*(?:#.*)?\r?$)"""
    )
    updated, count = re.subn(field, rf'\g<1>{target}\g<2>', text)
    if count != 1 or tomllib.loads(updated)['project']['version'] != target:
        raise ValueError('Expected one project version in pyproject.toml')
    return updated


def refreshed_lock(
    project: str,
    lock: str,
    target: str,
) -> str:
    """
    Run uv outside the checkout and reject unrelated lock changes.

    Parameters
    ----------
    project : str
        Proposed project TOML.
    lock : str
        Existing lockfile text.
    target : str
        Expected Python distribution version.

    Returns
    -------
    str
        Refreshed lockfile with unchanged dependency records.

    Raises
    ------
    ValueError
        If the local project is missing or other records change.
    subprocess.CalledProcessError
        If uv cannot resolve the project.
    """
    expected = tomllib.loads(lock)
    local = [
        item
        for item in expected['package']
        if item['name'] == 'modellang-core' and item['source'].get('editable') == '.'
    ]
    if len(local) != 1:
        raise ValueError('Expected one editable modellang-core in uv.lock')
    local[0]['version'] = target
    with TemporaryDirectory() as directory:
        root = Path(directory)
        (root / 'pyproject.toml').write_text(project, encoding='utf8', newline='')
        path = root / 'uv.lock'
        path.write_text(lock, encoding='utf8', newline='')
        # CI freezes installs. Only this temporary lock may be regenerated.
        subprocess.run(
            ['uv', 'lock'],
            cwd=root,
            env={**os.environ, 'UV_FROZEN': '0'},
            check=True,
        )
        updated = path.read_text(encoding='utf8')
    if tomllib.loads(updated) != expected:
        raise ValueError(
            'uv.lock changed beyond the MODEL version. Review dependencies separately.',
        )
    return updated.replace('\n', '\r\n') if '\r\n' in lock else updated


# !SECTION
