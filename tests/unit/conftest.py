"""
:mod:`tests.unit.conftest` module.

Provide isolated import paths and source layouts for unit tests.
"""

from pathlib import Path

import pytest

# SECTION: FIXTURES


@pytest.fixture
def module_path(tmp_path: Path) -> Path:
    """
    Locate a root module next to its temporary dependencies.

    Parameters
    ----------
    tmp_path : Path
        Directory unique to this test case.

    Returns
    -------
    Path
        Source location for resolving sibling imports.
    """
    return tmp_path / 'main.model'


@pytest.fixture(params=(False, True), ids=('blocks', 'tables'))
def table_layout(request: pytest.FixtureRequest) -> bool:
    """
    Select a native serialization layout.

    Parameters
    ----------
    request : pytest.FixtureRequest
        Current layout parameter.

    Returns
    -------
    bool
        True for tables and False for indented blocks.
    """
    return bool(request.param)


# !SECTION
