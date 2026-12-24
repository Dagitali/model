"""
:mod:`tests.unit.test_u_conversation` module.

Test translation of conversational proof requests.
"""

from typing import Self

from modellang_core.conversation import translate

# SECTION: TESTS


class TestConversationTranslation:
    """Exercise conversation translation."""

    def test_membership_question(self: Self) -> None:
        """Turn a membership question into a proof request."""
        assert translate(  # type: ignore[no-untyped-call]
            'Is Tile a square?',
        ) == (
            'prove',
            'Tile is_a Square',
        )


# !SECTION
