"""
:mod:`tests.unit.sdk.test_u_rest` module.

Check the bounded rest interface.
"""

from typing import Self

import pytest

from modellang_core.sdk.rest import Server

# SECTION: TESTS


class TestAccess:
    """Require explicit loopback credentials."""

    @pytest.mark.parametrize('token', ['', 'short', ' ' * 32, 'x' * 257])
    def test_token(
        self: Self,
        token: str,
    ) -> None:
        """
        Fail closed before opening a socket.

        Parameters
        ----------
        token : str
            Bearer credential for this server.
        """
        with pytest.raises(ValueError, match='MODEL_SERVICE_TOKEN'):
            Server(0, token)


# !SECTION
