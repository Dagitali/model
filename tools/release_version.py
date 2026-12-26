"""
:mod:`tools.release_version` module.

Share MODEL version rules with build tools before package installation.

Notes
-----
Load only the standard-library reader from this checkout. Importing the
package initializer would load application code on delivery runners.
"""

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
