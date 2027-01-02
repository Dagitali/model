"""
:mod:`modellang_core.sdk.mcp` module.

Expose inline reasoning tools to a local MCP client over private pipes.
"""

import json
import threading
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from typing import BinaryIO, TypeGuard

from ..version import runtime_version
from .protocol import METHODS
from .service import MAX_ACTIVE, MAX_INPUT, RequestId, Response, Service, decode

# SECTION: CONSTANTS

PROTOCOL = '2025-11-25'

# !SECTION


# SECTION: PROTECTED FUNCTIONS


def _tools() -> list[Response]:
    """
    Describe only inline arguments supported by SDK v1.

    Returns
    -------
    list[Response]
        Tool schemas with required and optional inputs.
    """
    tools: list[Response] = []
    for name, (_, field) in METHODS.items():
        required = ['source']
        optional = []
        if field:
            required.append(field)
        if name == 'infer':
            required.extend(['operation', 'expression'])
            optional = ['engine', 'world']
        tools.append(
            {
                'name': name,
                'description': f'Run MODEL {name} against inline ontology source.',
                'annotations': {'readOnlyHint': True, 'openWorldHint': False},
                'inputSchema': {
                    'type': 'object',
                    'properties': {k: {'type': 'string'} for k in required + optional},
                    'required': required,
                    'additionalProperties': False,
                },
            },
        )
    return tools


def _valid_id(
    key: object,
) -> TypeGuard[RequestId]:
    """
    Exclude booleans, null, and unbounded identifiers.

    Parameters
    ----------
    key : object
        Client request identifier.

    Returns
    -------
    TypeGuard[RequestId]
        Whether the identifier can address a request.
    """
    return (isinstance(key, str) and 0 < len(key) <= 64) or type(key) is int


# !SECTION


# SECTION: FUNCTIONS


def serve(
    reader: BinaryIO,
    writer: BinaryIO,
) -> None:
    """
    Process JSON-RPC messages while workers remain cancellable.

    Parameters
    ----------
    reader : binary stream
        UTF-8 MCP messages framed by line feeds.
    writer : binary stream
        Dedicated response channel shared by the worker threads.
    """
    service = Service()
    lock = threading.Lock()
    initialized = ready = False

    def error(
        key: RequestId | None,
        code: int,
        message: str,
    ) -> None:
        """
        Report protocol errors separately from tool outcomes.

        Parameters
        ----------
        key : RequestId | None
            Client request identifier.
        code : int
            Diagnostic identifier.
        message : str
            Description safe to return to the caller.
        """
        send(key, error={'code': code, 'message': message})

    def respond(
        key: RequestId,
        call: Callable[[], Response] | Response,
    ) -> None:
        """
        Keep SDK diagnostics in tool content and suppress cancelled calls.

        Parameters
        ----------
        key : RequestId
            Client request identifier.
        call : Callable[[], Response] | Response
            Reserved operation or its immediate rejection.
        """
        result = call() if callable(call) else call
        issue = result.get('error')
        if isinstance(issue, dict) and issue.get('code') == 'CANCELLED':
            return
        send(
            key,
            result={
                'content': [{'type': 'text', 'text': json.dumps(result)}],
                'structuredContent': result,
                'isError': 'error' in result,
            },
        )

    def send(
        key: RequestId | None,
        **fields: object,
    ) -> None:
        """
        Serialize complete messages without interleaving responses.

        Parameters
        ----------
        key : RequestId | None
            Client request identifier.
        **fields : object
            Operation-specific message fields.
        """
        data = json.dumps({'jsonrpc': '2.0', 'id': key, **fields}).encode() + b'\n'
        with lock:
            writer.write(data)
            writer.flush()

    with ThreadPoolExecutor(max_workers=MAX_ACTIVE) as pool:
        while line := reader.readline(MAX_INPUT + 1):
            if len(line) > MAX_INPUT:
                error(None, -32600, 'Message too large')
                while line and not line.endswith(b'\n'):
                    line = reader.readline(MAX_INPUT + 1)
                continue
            try:
                message = decode(line)
            except (ValueError, RecursionError):
                error(None, -32700, 'Parse error')
                continue
            key = message.get('id')
            method = message.get('method')
            params = message.get('params', {})
            if message.get('jsonrpc') != '2.0' or not isinstance(method, str):
                error(None, -32600, 'Invalid request')
                continue
            if 'id' not in message:
                if initialized and method == 'notifications/initialized':
                    ready = True
                if method == 'notifications/cancelled' and isinstance(params, dict):
                    target = params.get('requestId')
                    if _valid_id(target):
                        service.cancel(target)
                continue
            if not _valid_id(key):
                error(None, -32600, 'Invalid request ID')
            elif not isinstance(params, dict):
                error(key, -32602, 'Invalid params')
            elif method == 'initialize' and not initialized:
                if (
                    not isinstance(params.get('protocolVersion'), str)
                    or not isinstance(params.get('clientInfo'), dict)
                    or not isinstance(params.get('capabilities'), dict)
                ):
                    error(key, -32602, 'Invalid initialization parameters')
                    continue
                initialized = True
                send(
                    key,
                    result={
                        'protocolVersion': PROTOCOL,
                        'capabilities': {'tools': {}},
                        'serverInfo': {
                            'name': 'modellang-core',
                            'version': runtime_version(),
                        },
                    },
                )
            elif method == 'ping':
                send(key, result={})
            elif not ready:
                error(key, -32002, 'Initialize first')
            elif method == 'tools/list':
                send(key, result={'tools': _tools()})
            elif method == 'tools/call':
                name = params.get('name')
                if not isinstance(name, str) or name not in METHODS:
                    error(key, -32602, 'Unknown tool')
                    continue
                call = service.start(key, name, params.get('arguments'))
                if callable(call):
                    pool.submit(respond, key, call)
                else:
                    respond(key, call)
            else:
                error(key, -32601, 'Method not found')


# !SECTION
