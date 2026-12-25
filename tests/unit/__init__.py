"""
:mod:`tests.unit` package.

Isolated checks of individual language components.
"""

import pytest

# SECTION: CONSTANTS


serialization_layouts = pytest.mark.parametrize(
    'table_layout',
    [False, True],
    ids=['blocks', 'tables'],
)


# !SECTION
