"""
:mod:`tests.unit.presentation.test_u_rendering` module.

Check signed atom wording across generic and domain predicates.
"""

from typing import Self

import pytest

from modellang_core.presentation.rendering import render

# SECTION: TESTS


class TestRendering:
    """Preserve polarity and argument order in explanations."""

    @pytest.mark.parametrize(
        ('predicate', 'positive', 'negative'),
        [
            ('isa', 'A is a B', '¬A is a B'),
            ('color', 'A has color B', '¬A has color B'),
            ('StdCategory.source', 'A has source B', 'A does not have source B'),
            ('StdBiology.part_of', 'A is part of B', 'A is not part of B'),
            (
                'StdBiology.has_component',
                'A has B as a direct component',
                'A does not have B as a direct component',
            ),
            (
                'StdBiology.unlisted',
                'A has StdBiology.unlisted B',
                '¬A has StdBiology.unlisted B',
            ),
        ],
    )
    def test_polarity(
        self: Self,
        predicate: str,
        positive: str,
        negative: str,
    ) -> None:
        """
        Check both forms of the same relation.

        Parameters
        ----------
        predicate : str
            Unsigned relation.
        positive : str
            Expected affirmative wording.
        negative : str
            Expected wording with explicit negation.
        """
        assert render((predicate, 'A', 'B')) == positive
        assert render(('¬' + predicate, 'A', 'B')) == negative


# !SECTION
