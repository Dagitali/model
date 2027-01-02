"""
:mod:`modellang_core.sdk.service` module.

Bound inline SDK calls shared by local REST and MCP clients.
"""

import json
import os
import subprocess
import sys
import threading
import time
from collections.abc import Callable
from typing import Self

from .protocol import METHODS, _invalid, _object, dispatch

# SECTION: CONSTANTS

MAX_INPUT = 65536
MAX_OUTPUT = 1048576
MAX_ACTIVE = 2
DEADLINE = 10.0

# !SECTION


# SECTION: TYPE ALIASES

type RequestId = str | int
type Response = dict[str, object]

# !SECTION


# SECTION: FUNCTIONS


def decode(
    data: bytes,
) -> Response:
    """
    Read one bounded UTF-8 object without duplicate keys.

    Parameters
    ----------
    data : bytes
        One UTF-8 JSON message.

    Returns
    -------
    Response
        Decoded JSON object.

    Raises
    ------
    ValueError
        For malformed, ambiguous, or oversized messages.
    """
    if len(data) > MAX_INPUT:
        raise ValueError('request too large')
    obj = json.loads(data.decode(), object_pairs_hook=_object, parse_constant=_invalid)
    if not isinstance(obj, dict):
        raise ValueError('expected JSON object')
    return obj


def failure(
    code: str,
    message: str,
) -> Response:
    """
    Keep service errors separate from logical verdicts.

    Parameters
    ----------
    code : str
        Diagnostic identifier.
    message : str
        Description safe to return to the caller.

    Returns
    -------
    Response
        Error envelope containing no verdict.
    """
    return {'error': {'code': code, 'message': message}}


# !SECTION


# SECTION: CLASSES


class Service:
    """Reserve bounded worker slots before accepting asynchronous calls."""

    # SECTION: Magic Methods (Object Lifecycle)

    def __init__(self: Self) -> None:
        """
        Keep cancellation scoped to one server or MCP session.
        """
        self._lock = threading.Lock()
        self._active: dict[RequestId, threading.Event] = {}

    # !SECTION

    # SECTION: Instance Methods

    def cancel(
        self: Self,
        key: RequestId,
    ) -> bool:
        """
        Signal only the matching in-flight request.

        Parameters
        ----------
        key : RequestId
            Client request identifier.

        Returns
        -------
        bool
            Whether the request was still active.
        """
        with self._lock:
            if event := self._active.get(key):
                event.set()
                return True
            return False

    def start(
        self: Self,
        key: RequestId,
        method: str,
        params: object,
    ) -> Callable[[], Response] | Response:
        """
        Reserve a single-use call or return a rejection before spawning.

        Parameters
        ----------
        key : str or int
            Client cancellation identifier.
        method : str
            Read-only SDK operation.
        params : object
            Inline source and operation-specific string fields.

        Returns
        -------
        Callable or dict
            Run the call once on a transport thread, or send the error.
        """
        if method not in METHODS:
            return failure('UNKNOWN_METHOD', 'Unknown reasoning operation')
        if not isinstance(params, dict) or 'source' not in params or 'file' in params:
            return failure('INVALID_PARAMS', 'Only inline source is allowed')
        if not all(isinstance(v, str) for v in params.values()):
            return failure('INVALID_PARAMS', 'Expected string parameters')
        try:
            payload = json.dumps(
                dict(version=1, id='service', method=method, params=params),
                ensure_ascii=False,
            ).encode()
        except UnicodeError:
            return failure('INVALID_PARAMS', 'Invalid Unicode')
        if len(payload) > MAX_INPUT:
            return failure('INPUT_LIMIT', 'SDK request exceeds 65536 bytes')
        with self._lock:
            if key in self._active:
                return failure('DUPLICATE_ID', 'Request already active')
            if len(self._active) >= MAX_ACTIVE:
                return failure('BUSY', 'No available worker')
            event = self._active[key] = threading.Event()
        end = time.monotonic() + DEADLINE

        def run() -> Response:
            """
            Always release capacity after terminating the worker.

            Returns
            -------
            Response
                Completed result or service error.
            """
            try:
                return _run(payload, event, end)
            except (OSError, ValueError, RecursionError):
                return failure('INTERNAL_ERROR', 'Worker failed')
            finally:
                with self._lock:
                    del self._active[key]

        return run

    # !SECTION


# !SECTION


# SECTION: PROTECTED FUNCTIONS


def _run(
    payload: bytes,
    event: threading.Event,
    end: float,
) -> Response:
    """
    Interrupt even a blocked native solver and reap the worker.

    Parameters
    ----------
    payload : bytes
        Validated SDK envelope as UTF-8 bytes.
    event : threading.Event
        Cancellation signal for this request.
    end : float
        Absolute monotonic deadline.

    Returns
    -------
    Response
        SDK outcome or a bounded service error.
    """
    if event.is_set():
        return failure('CANCELLED', 'Request cancelled')
    if time.monotonic() >= end:
        return failure('DEADLINE_EXCEEDED', 'Reasoning deadline exceeded')
    with subprocess.Popen(
        [sys.executable, '-IB', '-m', 'modellang_core.sdk.service'],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
        env={k: v for k, v in os.environ.items() if k != 'MODEL_SERVICE_TOKEN'},
    ) as worker:
        data: bytes | None = payload
        try:
            while not event.is_set() and (remaining := end - time.monotonic()) > 0:
                try:
                    output, _ = worker.communicate(data, timeout=min(remaining, 0.05))
                except subprocess.TimeoutExpired:
                    data = None
                    continue
                if worker.returncode:
                    return failure('INTERNAL_ERROR', 'Worker failed')
                if event.is_set() or time.monotonic() >= end:
                    break
                result: Response = json.loads(output)
                return result
            if event.is_set():
                return failure('CANCELLED', 'Request cancelled')
            return failure('DEADLINE_EXCEEDED', 'Reasoning deadline exceeded')
        finally:
            if worker.poll() is None:
                worker.kill()
                worker.communicate()


def _worker() -> None:
    """
    Dispatch one inline envelope and cap serialized output.

    Raises
    ------
    ValueError
        If the request is outside the inline contract.
    """
    request = decode(sys.stdin.buffer.read(MAX_INPUT + 1))
    params = request.get('params')
    if not isinstance(params, dict) or 'file' in params or 'source' not in params:
        raise ValueError('expected inline source')
    result = dispatch(request)
    del result['id'], result['version']
    output = bytearray()
    for part in json.JSONEncoder(allow_nan=False).iterencode(result):
        output.extend(part.encode())
        if len(output) > MAX_OUTPUT:
            print(json.dumps(failure('OUTPUT_LIMIT', 'Result exceeds 1 MiB')))
            return
    sys.stdout.buffer.write(output)


# !SECTION


# SECTION: MAIN ENTRY POINT


if __name__ == '__main__':
    _worker()


# !SECTION
