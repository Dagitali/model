"""
:mod:`tests.unit.test_u_server` module.

Test byte framing for language server messages.
"""

from io import BytesIO
from typing import Self

from modellang_core.server import receive

# SECTION: TESTS


class TestMessageFraming:
    """Exercise message framing."""

    def test_byte_length(self: Self) -> None:
        """Read exactly one UTF-8 message from a framed stream."""
        payload = '{"id":"🚀"}'.encode()
        stream = BytesIO(
            f'Content-Length: {len(payload)}\r\n\r\n'.encode() + payload + b'next',
        )
        assert receive(stream) == {'id': '🚀'}
        assert stream.read() == b'next'


# !SECTION
