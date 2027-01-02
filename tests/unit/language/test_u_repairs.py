"""
:mod:`tests.unit.language.test_u_repairs` module.

Check the source and semantic guards on repair plans.
"""

from typing import Self
from unittest.mock import patch

import pytest

from modellang_core.language.repairs import diagnose, revised

# SECTION: CONSTANTS

SOURCE = 'ontology: Demo\r\nversion: 1\r\nclasses:\r\n  - Mouse # 🐭  \r\n'

# !SECTION


# SECTION: TESTS


class TestRepairs:
    """Never treat a changed program as a formatting correction."""

    def test_changed_meaning(self: Self) -> None:
        """Reject a successful reparse with different resolved declarations."""
        findings = diagnose(SOURCE, None)
        with (
            patch(
                'modellang_core.language.repairs.dump_ir',
                side_effect=['first', 'second'],
            ),
            pytest.raises(ValueError, match='meaning'),
        ):
            revised(SOURCE, None, findings)

    def test_range(self: Self) -> None:
        """Count Unicode code points and preserve line endings and comments."""
        findings = diagnose(SOURCE, None)
        (issue,) = findings
        assert issue['range'] == dict(
            start=dict(line=4, column=14),
            end=dict(line=4, column=16),
        )
        assert revised(SOURCE, None, findings) == SOURCE.replace('🐭  ', '🐭')
        with pytest.raises(ValueError, match='stale'):
            revised(SOURCE + '# later', None, findings)


# !SECTION
