"""
:mod:`tests.integration.math.test_i_expressions` module.

Compare CLI and SDK diagnostics for invalid natural-function calls.
"""

from typing import Self

import pytest

from modellang_core import v1
from modellang_core.contracts import SDKError
from tests.support.cli import invoke

# SECTION: TESTS


class TestExpressionDiagnostics:
    """Preserve the call site when parsing a theorem fails."""

    @pytest.mark.parametrize(
        ('call', 'message'),
        [
            ('f', 'natural function requires an argument'),
            ('f(-1)', 'expected one natural number expression'),
            ('f(1, 2)', 'expected one natural number expression'),
        ],
    )
    def test_invalid_call(
        self: Self,
        call: str,
        message: str,
    ) -> None:
        """
        Check the diagnostic text and source coordinates in both clients.

        Parameters
        ----------
        call : str
            Invalid reference to a natural function.
        message : str
            Expected description of the call error.
        """
        source = (
            'ontology: T\nversion: 1\nnatural_functions:\n  f(?n): ?n + 1\n'
            f'theorems:\n  claim: {call} = 1\n'
        )
        status, output, error = invoke('prove', '-', source=source)
        assert (status, output) == (2, '')
        assert error.splitlines()[0] == f'<stdin>:6:3: E001 line 6: {message}'
        with pytest.raises(SDKError, match=message) as caught:
            v1.check(source=source)
        assert caught.value.details == {'path': '<stdin>', 'line': 6, 'column': 3}


# !SECTION
