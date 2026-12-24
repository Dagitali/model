"""
:mod:`tests.unit.test_u_concepts` module.

Test plain-language descriptions of qualified relationships.
"""

from typing import Self

from modellang_core.concepts import describe

# SECTION: TESTS


class TestConceptDescriptions:
    """Exercise concept descriptions."""

    def test_qualified_relation(self: Self) -> None:
        """Render a namespaced dependency in subject order."""
        assert (
            describe(  # type: ignore[no-untyped-call]
                ('Lib.depends_on', 'Task', 'Input'),
            )
            == 'Task depends on Input'
        )


# !SECTION
