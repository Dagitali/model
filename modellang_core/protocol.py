"""
:mod:`modellang_core.protocol` module.

Exchange SDK requests and results over UTF-8 JSON Lines.

Notes
-----
Each request is independent of preceding requests in the stream.
"""

import argparse
import json
import sys
from collections.abc import Callable, Iterable
from typing import NoReturn, TextIO

from . import v1

# SECTION: CONSTANTS


METHODS: dict[str, tuple[Callable[..., object], str | None]] = {
    'check': (v1.check, None),
    'infer': (v1.infer, None),
    'ask': (v1.ask, 'goal'),
    'select': (v1.select, 'query'),
}


# !SECTION


# SECTION: FUNCTIONS (1 of 2)


def dispatch(
    request: object,
) -> dict[str, object]:
    """
    Validate and handle a single SDK envelope.

    Parameters
    ----------
    request : object
        Decoded JSON, including potentially malformed input.

    Returns
    -------
    dict
        Version and ID with either a result or a diagnostic.

    Raises
    ------
    SDKError
        Raised internally for invalid requests and caught here.
        The caller receives an error envelope instead of an exception.
    """
    response: dict[str, object] = {'version': v1.API_VERSION, 'id': None}
    try:
        if (
            not isinstance(request, dict)
            or not isinstance(request.get('id'), str)
            or not request['id']
        ):
            raise v1.SDKError(
                'INVALID_REQUEST',
                'expected an object with a nonempty string id',
            )
        response['id'] = request['id']
        if set(request) != {'version', 'method', 'id', 'params'}:
            raise v1.SDKError(
                'INVALID_REQUEST',
                'expected version, id, method and params',
            )
        if type(request['version']) is not int or request['version'] != v1.API_VERSION:
            raise v1.SDKError('UNSUPPORTED_VERSION', 'supported version is 1')
        method = request['method']
        if not isinstance(method, str) or method not in METHODS:
            raise v1.SDKError('UNKNOWN_METHOD', 'expected check, ask, select or infer')
        operation, argument = METHODS[method]
        params = request['params']
        if isinstance(params, dict) and ('source' in params) == ('file' in params):
            raise v1.SDKError('INVALID_PARAMS', 'provide exactly one of source or file')
        fields = {argument} if argument else set()
        if method == 'infer' and isinstance(params, dict):
            fields = {'operation', 'expression'} | ({'engine', 'world'} & params.keys())
        if (
            not isinstance(params, dict)
            or set(params) not in (fields | {'source'}, fields | {'file'})
            or not all(isinstance(v, str) for v in params.values())
        ):
            raise v1.SDKError(
                'INVALID_PARAMS',
                "expected one input and the specified method's string parameters",
            )
        response['result'] = operation(**params)
    except v1.SDKError as exc:
        response['error'] = exc.as_dict()
    except Exception:
        # An unexpected engine error must not break framing for the next request.
        response['error'] = {
            'code': 'INTERNAL_ERROR',
            'message': 'MODEL could not process the request',
        }
    return response


# !SECTION


# SECTION: PROTECTED FUNCTIONS


def _object(
    pairs: list[tuple[str, object]],
) -> dict[str, object]:
    """
    Construct an unambiguous JSON object.

    Parameters
    ----------
    pairs : list
        Decoded member names and values in wire order.

    Returns
    -------
    dict
        Object containing all original fields.

    Raises
    ------
    ValueError
        If a key occurs more than once.
    """
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise ValueError('duplicate key')
    return obj


def _invalid(
    value: str,
) -> NoReturn:
    """
    Reject nonfinite JSON constants.

    Parameters
    ----------
    value : str
        Token rejected by the SDK protocol.

    Raises
    ------
    ValueError
        Always raised for this decoder callback.
    """
    raise ValueError('nonfinite number')


# !SECTION


# SECTION: FUNCTIONS (2 of 2)


def serve(
    reader: Iterable[str | bytes],
    writer: TextIO,
) -> None:
    """
    Write one response for every UTF-8 JSON Lines request.

    Parameters
    ----------
    reader : iterable of str or bytes
        Input lines. Invalid JSON produces an INVALID_JSON response.
    writer : text stream
        Destination flushed after every response.

    Raises
    ------
    OSError
        If reading or writing the stream fails.
    """
    response: dict[str, object]
    for line in reader:
        try:
            if isinstance(line, bytes):
                line = line.decode('utf8')
            request = json.loads(
                line,
                object_pairs_hook=_object,
                parse_constant=_invalid,
            )
        except (ValueError, RecursionError):
            response = {
                'version': v1.API_VERSION,
                'id': None,
                'error': {
                    'code': 'INVALID_JSON',
                    'message': 'expected one UTF-8 JSON object per line',
                },
            }
        else:
            response = dispatch(request)
        writer.write(
            json.dumps(
                response,
                ensure_ascii=True,
                allow_nan=False,
                separators=(',', ':'),
            )
            + '\n',
        )
        writer.flush()


def command(
    argv: list[str],
) -> int:
    """
    Start the SDK transport on standard input and output.

    Parameters
    ----------
    argv : list of str
        Arguments following the sdk command.

    Returns
    -------
    int
        Zero on completion or the argument parser exit code.
    """
    parser = argparse.ArgumentParser(
        prog='model sdk',
        description='Process local SDK v1 JSON Lines requests on stdin. '
        'Methods: check, ask, select, infer.',
        epilog='Use trusted input only. File requests can read local MODEL files.',
    )
    try:
        parser.parse_args(argv)
    except SystemExit as exc:
        return exc.code if isinstance(exc.code, int) else 2
    serve(getattr(sys.stdin, 'buffer', sys.stdin), sys.stdout)
    return 0


# !SECTION
