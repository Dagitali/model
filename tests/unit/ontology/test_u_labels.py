"""
:mod:`tests.unit.ontology.test_u_labels` module.

Normalize localized labels independently of dictionary loading.
"""

from typing import Self

from modellang_core.ontology import labels

# SECTION: TESTS


class TestLabels:
    """Normalize localized labels independently of dictionary loading."""

    def test_normalization(self: Self) -> None:
        """Normalize accents and strip articles only for class labels."""
        assert labels.clean('  cafe\u0301\t con\nleche ') == 'café con leche'
        label = '  UN   tria\u0301ngulo '
        assert labels.key(label, 'es', 'class') == 'triángulo'
        assert labels.key(label, 'es', 'individual') == 'un triángulo'


# !SECTION
