"""
:mod:`modellang_core.version` module.

Resolve the release version of the running MODEL implementation.

Notes
-----
Keep this module self-contained. Release tools load it before installation.
"""

import re
import tomllib
from importlib.metadata import version as installed_version
from pathlib import Path

# SECTION: FUNCTIONS


def project_version(
    root: Path,
) -> str:
    """
    Read the Python distribution version from the project table.

    Parameters
    ----------
    root : Path
        Directory containing pyproject.toml.

    Returns
    -------
    str
        Static version in Python package notation.

    Raises
    ------
    ValueError
        If the project has no nonempty static version.
    """
    with (root / 'pyproject.toml').open('rb') as stream:
        project = tomllib.load(stream).get('project', {})
    value = project.get('version')
    if not isinstance(value, str) or not value.strip():
        raise ValueError('Missing package version in [project]')
    return value


def public_version(
    value: str,
) -> str:
    """
    Format a Python release candidate for display and Git release records.

    Parameters
    ----------
    value : str
        Package version or public release label without a leading v.

    Returns
    -------
    str
        Public spelling, preserving stable and development versions.
    """
    return re.sub(r'rc([0-9]+)$', r'-rc.\1', value)


def runtime_version() -> str:
    """
    Identify the code imported by the current interpreter.

    Returns
    -------
    str
        Public version from the adjacent checkout or installed metadata.

    Notes
    -----
    Editable installs also run checkout code. Resolve from this file so
    another installation or the caller's working directory cannot override
    the checkout's version.
    """
    root = Path(__file__).resolve().parents[1]
    if (root / 'pyproject.toml').is_file():
        return public_version(project_version(root))
    return public_version(installed_version('modellang-core'))


# !SECTION
