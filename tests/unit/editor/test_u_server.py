"""
:mod:`tests.unit.editor.test_u_server` module.

Test byte framing for language server messages.
"""

from io import BytesIO
from typing import Self
from unittest.mock import patch

import pytest

from modellang_core.cli import main
from modellang_core.editor.server import receive, serve
from tests.support.editor import frame

# SECTION: TESTS


class TestMessageFraming:
    """Exercise message framing."""

    def test_byte_length(self: Self) -> None:
        """Read exactly one UTF-8 message from a framed stream."""
        payload = '{"id":"🚀"}'.encode()
        headers = (
            f'Content-Type: application/json\r\ncontent-length: {len(payload)}\r\n\r\n'
        )
        stream = BytesIO(headers.encode() + payload + b'next')
        assert receive(stream) == {'id': '🚀'}
        assert stream.read() == b'next'

    def test_disconnect(self: Self) -> None:
        """Distinguish end of input from an exit without shutdown."""
        with patch('sys.stdin', buffer=BytesIO()):
            assert main(['lsp']) == 0
        with patch('sys.stdin', buffer=BytesIO(frame(method='exit'))):
            assert serve() == 1

    @pytest.mark.parametrize(
        'length',
        [b'', b'Content-Length: -1', b'Content-Length: 33554433'],
    )
    def test_invalid_length(
        self: Self,
        length: bytes,
    ) -> None:
        """
        Reject missing, negative, and oversized lengths before reading data.

        Parameters
        ----------
        length : bytes
            Invalid or absent framing header.
        """
        with pytest.raises(ValueError, match='invalid Content-Length'):
            receive(BytesIO(length + b'\r\n\r\n'))

    def test_recovery(
        self: Self,
        capsysbinary: pytest.CaptureFixture[bytes],
    ) -> None:
        """
        Recover from bad frames and preserve request IDs across shutdown.

        Parameters
        ----------
        capsysbinary : pytest.CaptureFixture
            Separate framed responses from notification diagnostics.
        """
        frames = [
            b'Content-Length: 1\r\n\r\n{',
            b'Content-Length: 4\r\n\r\nnull',
            frame(method=False),
            frame(method='initialized'),
            frame(method='unknown'),
            frame(id='🚀', method='unknown'),
            frame(id=2, method='shutdown'),
            frame(id=3, method='initialize'),
            frame(method='exit'),
        ]
        with patch('sys.stdin', buffer=BytesIO(b''.join(frames))):
            assert serve() == 0
        output, error = capsysbinary.readouterr()
        assert error.strip() == b'unknown'
        stream = BytesIO(output)
        for ident, code in [
            (None, -32700),
            (None, -32600),
            (None, -32600),
            ('🚀', -32601),
            (2, None),
            (3, -32602),
        ]:
            reply = receive(stream)
            assert isinstance(reply, dict)
            assert (reply['jsonrpc'], reply['id']) == ('2.0', ident)
            if code is None:
                assert reply['result'] is None
            else:
                assert reply['error']['code'] == code
        assert not stream.read()

    def test_truncated_body(self: Self) -> None:
        """Reject a short frame even when the available bytes form JSON."""
        with pytest.raises(ValueError, match='truncated'):
            receive(BytesIO(b'Content-Length: 3\r\n\r\n{}'))


# !SECTION
