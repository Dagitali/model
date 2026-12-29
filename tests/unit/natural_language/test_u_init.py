"""
:mod:`tests.unit.natural_language.test_u_init` module.

Check public translation exports after package initialization.
"""

from typing import Self

import pytest

import modellang_core
from modellang_core.natural_language import translation

# SECTION: TESTS


class TestLanguageExports:
    """Keep the package root bound to the translation implementation."""

    @pytest.mark.parametrize(
        'name',
        [
            'compare',
            'compile_text',
            'normalize',
            'render_text',
            'review',
            'suggest',
            'translate',
        ],
    )
    def test_export(
        self: Self,
        name: str,
    ) -> None:
        """
        Preserve the identity of each public translation function.

        Parameters
        ----------
        name : str
            Function exported from the package root.
        """
        assert getattr(modellang_core, name) is getattr(translation, name)


# !SECTION
