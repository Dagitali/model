"""
:mod:`tests.unit.documents.test_u_tracing` module.

Check source verification against a saved ontology.
"""

from typing import Self

import pytest

from modellang_core.documents.tracing import trace_document
from tests.support.documents import DOCUMENTS, GEOMETRY

# SECTION: TESTS


class TestTracing:
    """Check source verification against a saved ontology."""

    @pytest.mark.parametrize(
        ('original', 'altered', 'error'),
        [
            ('heading: "Quadrilaterals"', 'heading: "Changed"', 'source location'),
            ('quote: "Every rectangle', 'quote: "every rectangle', 'quotation'),
        ],
    )
    def test_tampering(
        self: Self,
        original: str,
        altered: str,
        error: str,
    ) -> None:
        """
        Identify the first altered passage.

        Parameters
        ----------
        original : str
            Text present in the saved citation.
        altered : str
            Replacement text.
        error : str
            Expected mismatch category.
        """
        model = (DOCUMENTS / 'geometry.model').read_text(encoding='utf8')
        with pytest.raises(ValueError, match=f'{error} differs for s0001'):
            trace_document(model.replace(original, altered, 1), GEOMETRY)


# !SECTION
