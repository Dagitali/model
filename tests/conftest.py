"""
:mod:`tests.conftest` module.

Assign suite markers before pytest evaluates marker selections.
"""

from pathlib import Path

import pytest

# SECTION: CONSTANTS


SUITES = {
    'unit': pytest.mark.unit,
    'integration': pytest.mark.integration,
    'meta': pytest.mark.meta,
    'e2e': pytest.mark.e2e,
}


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
