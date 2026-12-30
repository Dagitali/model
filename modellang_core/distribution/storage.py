"""
:mod:`modellang_core.distribution.storage` module.

Read dependency locks and store package files beneath a project root.

Notes
-----
Use the resolver's name and commit formats without loading a project or
running a package command.
"""

from __future__ import annotations

import json
import re
import tempfile
from pathlib import Path
from typing import Any

from ..kernel import require
from .resolver import COMMIT, NAME

# SECTION: CONSTANTS


FORMAT = 'MODEL-packages/1'


# !SECTION


# SECTION: FUNCTIONS


def encoded(
    doc: dict[str, Any],
) -> bytes:
    """
    Encode deterministic JSON for an archive or lock file.

    Parameters
    ----------
    doc : dict
        Record to serialize as JSON.

    Returns
    -------
    bytes
        UTF-8 bytes with stable key ordering.
    """
    return (
        json.dumps(doc, indent=2, sort_keys=True, ensure_ascii=False) + '\n'
    ).encode()


def folder(
    digest: str,
) -> str:
    """
    Derive a project-local package directory from a digest.

    Parameters
    ----------
    digest : str
        Content digest identifying the snapshot.

    Returns
    -------
    str
        Relative location of the cached snapshot.
    """
    require(
        isinstance(digest, str) and re.fullmatch('[0-9a-f]{64}', digest),
        'bad package hash',
    )
    return '.model/packages/' + digest


def read_lock(
    root: Path,
) -> dict[str, Any]:
    """
    Load the project's dependency lock.

    Parameters
    ----------
    root : Path
        Project or package directory.

    Returns
    -------
    dict
        Parsed lock data.

    Raises
    ------
    ValueError
        If the lock is missing, malformed, or contains an invalid record.
    """
    path = safe(root, 'model.lock')
    require(path.is_file(), 'missing model.lock, run model lock')
    doc = json.loads(path.read_bytes())
    if (
        not isinstance(doc, dict)
        or doc.get('format') != FORMAT
        or not isinstance(doc.get('packages'), dict)
    ):
        raise ValueError('invalid model.lock')
    for name, item in doc['packages'].items():
        require(
            re.fullmatch(NAME, name)
            and isinstance(item, dict)
            and isinstance(item.get('commit'), str)
            and (not item['commit'] or COMMIT.fullmatch(item['commit'])),
            'invalid lock record',
        )
        folder(item.get('sha256'))
    return doc


def safe(
    root: Path,
    relative: str,
) -> Path:
    """
    Resolve a relative path within the package root.

    Parameters
    ----------
    root : Path
        Project or package directory.
    relative : str
        Path relative to the package directory.

    Returns
    -------
    Path
        Validated path inside the project.
    """
    p = root
    for part in Path(relative).parts:
        require(part not in ('..', '.') and not Path(part).is_absolute(), 'unsafe path')
        p = p / part
        require(not p.is_symlink(), f'refusing symlink {p}')
    return p


def write(
    root: Path,
    relative: str,
    data: bytes,
) -> None:
    """
    Write package data beneath a validated root.

    Parameters
    ----------
    root : Path
        Project or package directory.
    relative : str
        Path relative to the package directory.
    data : bytes
        File contents to write.
    """
    p = safe(root, relative)
    p.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=p.parent, delete=False) as f:
        tmp = Path(f.name)
        f.write(data)
    try:
        tmp.replace(p)
    finally:
        tmp.unlink(missing_ok=True)


# !SECTION
