"""
:mod:`modellang_core.sdk.rest` module.

Serve read-only JSON operations on authenticated IPv4 loopback connections.
"""

import hmac
import json
import re
import socket
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Self

from .protocol import METHODS
from .service import MAX_INPUT, Response, Service, decode, failure

# SECTION: PROTECTED CONSTANTS

_STATUS = {
    'BUSY': 429,
    'DUPLICATE_ID': 409,
    'INPUT_LIMIT': 413,
    'CANCELLED': 409,
    'INTERNAL_ERROR': 500,
    'DEADLINE_EXCEEDED': 504,
    'OUTPUT_LIMIT': 422,
}
_ID = r'[A-Za-z0-9_-]{1,64}'

# !SECTION


# SECTION: CLASSES


class Server(ThreadingHTTPServer):
    """Bind locally and cap concurrent connections, including idle ones."""

    daemon_threads = False

    # SECTION: Magic Methods (Object Lifecycle)

    def __init__(
        self: Self,
        port: int,
        token: str,
    ) -> None:
        """
        Require an explicit secret before opening a listener.

        Parameters
        ----------
        port : int
            Loopback port, or zero for an ephemeral test port.
        token : str
            Bearer credential for this server.

        Raises
        ------
        ValueError
            If the bearer credential is absent or malformed.
        """
        if not re.fullmatch(r'[!-~]{32,256}', token):
            raise ValueError(
                'Set MODEL_SERVICE_TOKEN to 32–256 visible ASCII characters',
            )
        self.authorization = ('Bearer ' + token).encode()
        self.service = Service()
        self._slots = threading.BoundedSemaphore(8)
        super().__init__(('127.0.0.1', port), _Handler)

    # !SECTION

    # SECTION: Instance Methods

    def process_request(
        self: Self,
        request: socket.socket | tuple[bytes, socket.socket],
        client_address: tuple[str, int],
    ) -> None:
        """
        Refuse excess connections before allocating handler threads.

        Parameters
        ----------
        request : socket.socket | tuple[bytes, socket.socket]
            Accepted loopback connection.
        client_address : tuple[str, int]
            Remote address and port.
        """
        assert isinstance(request, socket.socket)
        if self._slots.acquire(blocking=False):
            super().process_request(request, client_address)
        else:
            self.shutdown_request(request)

    def process_request_thread(
        self: Self,
        request: socket.socket | tuple[bytes, socket.socket],
        client_address: tuple[str, int],
    ) -> None:
        """
        Release the connection slot on every exit.

        Parameters
        ----------
        request : socket.socket | tuple[bytes, socket.socket]
            Accepted loopback connection.
        client_address : tuple[str, int]
            Remote address and port.
        """
        try:
            assert isinstance(request, socket.socket)
            request.settimeout(5)
            super().process_request_thread(request, client_address)
        finally:
            self._slots.release()

    # !SECTION


# !SECTION


# SECTION: PROTECTED CLASSES


class _Handler(BaseHTTPRequestHandler):
    """Accept a single authenticated operation per connection."""

    server: Server

    # SECTION: Instance Methods

    def do_DELETE(self: Self) -> None:
        """
        Cancel an active operation by its client-assigned identifier.
        """
        if not self._authorized():
            return
        match = re.fullmatch('/v1/requests/(' + _ID + ')', self.path)
        if match and self.server.service.cancel(match[1]):
            self._send(202, {'cancelled': match[1]})
        else:
            self._reject(404, 'NOT_FOUND')

    def do_POST(self: Self) -> None:
        """
        Validate framing before reading the bounded operation body.
        """
        if not self._authorized():
            return
        method = self.path.removeprefix('/v1/')
        if method not in METHODS or self.path != '/v1/' + method:
            self._reject(404, 'NOT_FOUND')
            return
        key = self.headers.get('X-Request-Id', '')
        length = self.headers.get('Content-Length', '')
        if (
            self.headers.get_content_type() != 'application/json'
            or 'Transfer-Encoding' in self.headers
            or 'Content-Encoding' in self.headers
            or any(
                len(self.headers.get_all(h, [])) != 1
                for h in ('Content-Type', 'Content-Length', 'X-Request-Id')
            )
            or not re.fullmatch(_ID, key)
            or not re.fullmatch('[0-9]{1,10}', length)
        ):
            self._reject(400, 'INVALID_REQUEST')
            return
        if int(length) > MAX_INPUT:
            self._reject(413, 'INPUT_LIMIT')
            return
        try:
            data = self.rfile.read(int(length))
            if len(data) != int(length):
                self._reject(400, 'INVALID_REQUEST')
                return
            params = decode(data)
        except (ValueError, RecursionError):
            self._reject(400, 'INVALID_JSON')
            return
        call = self.server.service.start(key, method, params)
        response = call() if callable(call) else call
        error = response.get('error')
        status = _STATUS.get(error['code'], 400) if isinstance(error, dict) else 200
        self._send(status, {'id': key, 'version': 1, **response})

    def log_message(
        self: Self,
        format: str,
        *args: object,
    ) -> None:
        """
        Avoid logging client-controlled paths or credentials.

        Parameters
        ----------
        format : str
            Unused log format.
        *args : object
            Unused logging arguments.
        """

    # !SECTION

    # SECTION: Protected Instance Methods

    def _authorized(self: Self) -> bool:
        """
        Reject browser origins, unexpected hosts, and missing tokens.

        Returns
        -------
        bool
            Whether this connection may invoke the operation.
        """
        expected = f'127.0.0.1:{self.server.server_port}'
        if (
            'Origin' in self.headers
            or self.headers.get_all('Host') != [expected]
            or len(self.headers.get_all('Authorization', [])) != 1
            or not hmac.compare_digest(
                self.headers['Authorization'].encode(),
                self.server.authorization,
            )
        ):
            self._reject(403, 'FORBIDDEN')
            return False
        return True

    def _reject(
        self: Self,
        status: int,
        code: str,
    ) -> None:
        """
        Return a fixed diagnostic without echoing request data.

        Parameters
        ----------
        status : int
            HTTP status code.
        code : str
            Diagnostic identifier.
        """
        self._send(status, failure(code, code))

    def _send(
        self: Self,
        status: int,
        response: Response,
    ) -> None:
        """
        Write one non-cacheable JSON response.

        Parameters
        ----------
        status : int
            HTTP status code.
        response : Response
            JSON response fields.
        """
        body = json.dumps(response).encode()
        self.send_response(status)
        self.send_header('Content-Type', 'application/json')
        self.send_header('Content-Length', str(len(body)))
        self.send_header('Cache-Control', 'no-store')
        self.end_headers()
        self.wfile.write(body)

    # !SECTION


# !SECTION
