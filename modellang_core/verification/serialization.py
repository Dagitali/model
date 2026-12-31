"""
:mod:`modellang_core.verification.serialization` module.

Write portable proof artifacts and compiled sources.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from ..kernel import require

# SECTION: FUNCTIONS


def output(
    path: Path | None,
    ext: str,
    data: dict[str, Any] | str,
) -> None:
    """
    Write a proof artifact beside the source file.

    Parameters
    ----------
    path : Path
        Location of the source or artifact.
    ext : str
        Suffix of the output artifact.
    data : str or dict
        Text or structured data to serialize.

    Raises
    ------
    ValueError
        If the destination is missing or would overwrite the source.
    OSError
        If the output cannot be written.
    """
    if path is None:
        raise ValueError('artifact generation needs a source file path')
    dest = path.with_suffix(ext)
    require(
        dest.resolve() != path.resolve() and not dest.is_symlink(),
        'invalid output destination',
    )
    text = (
        data
        if isinstance(data, str)
        else json.dumps(data, ensure_ascii=False, indent=2, sort_keys=True)
    )
    dest.write_text(text + '\n', encoding='utf8', newline='\n')
    print(dest)


# !SECTION
