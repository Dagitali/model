"""
:mod:`tests.unit.ontology.test_u_identity` module.

Test validation of absolute resource identifiers.
"""

from collections.abc import Callable
from typing import Self

import pytest

from modellang_core import parse
from modellang_core.ontology import identity

# SECTION: TESTS


class TestResourceIdentity:
    """Exercise resource identity."""

    def test_incompatible_properties(self: Self) -> None:
        """Locate both signatures and the invalid equivalence."""
        source = (
            'ontology: Test\nversion: 1\nclasses:\n  - Mouse\nattributes:\n'
            '  age:\n    domain: Mouse\n    range: Natural\n'
            '  small:\n    domain: Mouse\n    range: Boolean\n'
            'equivalent:\n  age: small\n'
        )
        with pytest.raises(
            ValueError,
            match='line 13: equivalent properties',
        ) as failure:
            parse(source)
        assert 'Test.age at <stdin>:6' in str(failure.value)
        assert 'Test.small at <stdin>:9' in str(failure.value)

    def test_invalid_uri(self: Self) -> None:
        """Reject malformed escapes and missing HTTP hosts."""
        uri: Callable[[str], str] = identity.uri
        with pytest.raises(ValueError, match='invalid absolute URI'):
            uri('urn:test%GG')
        with pytest.raises(ValueError, match='missing URI host'):
            uri('https:///item')


# !SECTION
