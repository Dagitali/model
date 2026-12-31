"""
:mod:`tests.unit.documents.test_u_init` module.

Check public document exports.
"""

from typing import Self

import modellang_core as core
from modellang_core.documents import review, tracing

# SECTION: TESTS


class TestInit:
    """Check public document exports."""

    def test_exports(self: Self) -> None:
        """Expose analysis functions directly at the package root."""
        assert core.build_document is review.build_document
        assert core.review_document is review.review_document
        assert core.trace_document is tracing.trace_document


# !SECTION
