"""
:mod:`tests.support.subtests` module.

Share pytest's per-test subtest reporter across table-driven suites.
"""

from typing import Self

import pytest

# SECTION: CLASSES


class SubtestSuite:
    """Report individual failures while exercising a shared test scenario."""

    subtests: pytest.Subtests

    @pytest.fixture(autouse=True)
    def bind_subtests(
        self: Self,
        subtests: pytest.Subtests,
    ) -> None:
        """
        Bind the reporter to the current test instance.

        Parameters
        ----------
        subtests : pytest.Subtests
            Report each case independently.
        """
        self.subtests = subtests


# !SECTION
