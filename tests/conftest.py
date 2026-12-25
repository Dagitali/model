"""
:mod:`tests.conftest` module.

Assign suite markers and isolate Git operations and solver timeouts.
"""

import os
import subprocess
from collections.abc import Callable, Iterator
from pathlib import Path
from unittest.mock import patch

import pytest

# SECTION: CONSTANTS


SUITES = {
    'unit': pytest.mark.unit,
    'integration': pytest.mark.integration,
    'meta': pytest.mark.meta,
    'e2e': pytest.mark.e2e,
}


# !SECTION


# SECTION: FIXTURES


@pytest.fixture(name='git')
def git_fixture(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> Callable[..., str]:
    """
    Isolate Git commands from the checkout and user configuration.

    Parameters
    ----------
    tmp_path : Path
        Working directory shared with the test's package or release files.
    monkeypatch : pytest.MonkeyPatch
        Restore the working directory and Git environment after the test.

    Returns
    -------
    Callable
        Run Git with a test identity and return stripped standard output.
    """
    monkeypatch.chdir(tmp_path)
    for key in tuple(os.environ):
        if key.startswith('GIT_'):
            monkeypatch.delenv(key)
    monkeypatch.setenv('GIT_CONFIG_GLOBAL', os.devnull)
    monkeypatch.setenv('GIT_CONFIG_NOSYSTEM', '1')

    def run(*args: str) -> str:
        """
        Run Git inside the isolated workspace.

        Parameters
        ----------
        *args : str
            Git operands in command order.

        Returns
        -------
        str
            Captured Git output.
        """
        command = [
            'git',
            '-c',
            'user.name=MODEL Test',
            '-c',
            'user.email=model@example.invalid',
        ]
        return subprocess.check_output([*command, *args], text=True).strip()

    return run


@pytest.fixture(name='solver_timeout')
def solver_timeout_fixture() -> Iterator[None]:
    """
    Simulate one inconclusive solver check without relying on timing.

    Yields
    ------
    None
        Keep the timeout active until the test returns.
    """
    import z3  # type: ignore[import-untyped]

    with (
        patch.object(z3.Solver, 'check', return_value=z3.unknown) as check,
        patch.object(z3.Solver, 'reason_unknown', return_value='timeout'),
    ):
        yield
    check.assert_called_once()


# !SECTION


# SECTION: HOOKS


def pytest_itemcollected(
    item: pytest.Item,
) -> None:
    """
    Mark each test according to its directory under tests.

    Parameters
    ----------
    item : pytest.Item
        Collected test, including each parameter combination.
    """
    directory = item.path.relative_to(Path(__file__).parent).parts[0]
    item.add_marker(SUITES[directory])


# !SECTION
