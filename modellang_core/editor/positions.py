"""
:mod:`modellang_core.editor.positions` module.

Convert editor positions, source spans, and local file URIs.
"""

from __future__ import annotations

import re
from pathlib import Path
from urllib.parse import urlsplit
from urllib.request import url2pathname

from ..ontology import STD

# SECTION: FUNCTIONS


def code(
    line: str,
) -> str:
    """
    Mask comments and URI literals while preserving offsets.

    Parameters
    ----------
    line : str
        Input line to interpret.

    Returns
    -------
    str
        Line with non-code regions replaced by spaces.
    """
    return re.sub(r'<[^<>\s]+>|#.*', lambda m: ' ' * len(m[0]), line).rstrip()


def offset(
    line: str,
    units: int,
) -> int:
    """
    Convert a UTF-16 column to a Python string index.

    Parameters
    ----------
    line : str
        Input line to interpret.
    units : int
        Position measured in UTF-16 code units.

    Returns
    -------
    int
        Character offset in the original line.
    """
    return len(line.encode('utf-16-le')[: 2 * units].decode('utf-16-le', 'ignore'))


def path_of(
    uri: str,
) -> Path:
    """
    Decode a local file URI to an absolute path.

    Parameters
    ----------
    uri : str
        File URI supplied by the language client.

    Returns
    -------
    Path
        Absolute filesystem path.

    Raises
    ------
    ValueError
        If the URI does not identify a local file.
    """
    u = urlsplit(uri)
    if u.scheme != 'file' or u.netloc not in ('', 'localhost'):
        raise ValueError('expected local file URI')
    return Path(url2pathname(u.path)).resolve()


def point(
    n: int,
    s: str,
) -> dict[str, int]:
    """
    Count UTF-16 code units up to a source position.

    Parameters
    ----------
    n : int
        Zero-based line number.
    s : str
        Source prefix ending at the cursor.

    Returns
    -------
    dict
        Protocol line and character coordinates.
    """
    return {'line': n, 'character': len(s.encode('utf-16-le')) // 2}


def protected(
    p: Path,
) -> bool:
    """
    Identify standard library and installed package files.

    Parameters
    ----------
    p : Path
        File being considered for editing.

    Returns
    -------
    bool
        Whether editing the file is prohibited.
    """
    return p.is_relative_to(STD) or '.model' in p.parts


def span(
    n: int,
    line: str,
    a: int,
    b: int,
) -> dict[str, dict[str, int]]:
    """
    Convert a source span to a language server range.

    Parameters
    ----------
    n : int
        Zero-based line number.
    line : str
        Input line to interpret.
    a : int
        Starting character offset.
    b : int
        Exclusive end offset.

    Returns
    -------
    dict
        Start and end positions in UTF-16 units.
    """
    return {'start': point(n, line[:a]), 'end': point(n, line[:b])}


# !SECTION
