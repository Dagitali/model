"""
:mod:`tests.unit.test_u_discourse` module.

Test ordering of choices in clarification prompts.
"""

from typing import Self

from modellang_core.discourse import Clarify

# SECTION: TESTS


class TestClarification:
    """Exercise clarification."""

    def test_stable_choices(self: Self) -> None:
        """Number ambiguous referents in a predictable order."""
        issue = Clarify(  # type: ignore[no-untyped-call]
            'it',
            [('thing', 'Zed'), ('thing', 'Ada')],
        )
        assert issue.options == [('thing', 'Ada'), ('thing', 'Zed')]
        assert '1. thing Ada, 2. thing Zed' in str(issue)


# !SECTION
