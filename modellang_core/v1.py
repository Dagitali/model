"""MODEL Python SDK v1. The structured operations also back the wire protocol."""

from pathlib import Path

from .certificates import checked
from .diagnostics import error
from .logic import close, verify
from .reasoning import Request, SDKError, _logic, execute
from .syntax import dump_ir, parse, serialize

__all__ = [
    'API_VERSION',
    'SDKError',
    'infer',
    'check',
    'ask',
    'select',
    'parse',
    'close',
    'verify',
    'serialize',
    'dump_ir',
]
API_VERSION = 1


def _input(source, file):
    if (source is None) == (file is None):
        raise SDKError('INVALID_PARAMS', 'provide exactly one of source or file')
    if file is not None:
        if not isinstance(file, (str, Path)) or not str(file):
            raise SDKError('INVALID_PARAMS', 'file must be a nonempty path')
        try:
            path = Path(file).resolve()
            return path.read_text(encoding='utf8'), path
        except (OSError, UnicodeError, ValueError, RuntimeError) as exc:
            raise SDKError('FILE_ERROR', str(exc)) from exc
    if not isinstance(source, str):
        raise SDKError('INVALID_PARAMS', 'source must be a string')
    return source, None


def _execute(method, source, file, arg=None):
    text, path = _input(source, file)
    if method != 'check':
        if (
            not isinstance(arg, str)
            or not arg.strip()
            or arg.splitlines() != [arg]
            or '#' in arg
        ):
            raise SDKError(
                'INVALID_PARAMS',
                'expected a single nonempty expression without comments',
            )
        arg = arg.strip()
    try:
        if method == 'check':
            name, facts, rules, _ = checked(text, path)
            return {
                'ontology': name,
                'valid': True,
                'facts': len(facts),
                'rules': len(rules),
            }
        return _logic(text, path, method, arg)
    except (ValueError, OSError, RecursionError) as exc:
        d = error(exc, text, path)
        raise SDKError(
            'MODEL_ERROR', d.message, line=d.line, column=d.column, path=d.path
        ) from exc


def check(source=None, *, file=None):
    """Validate declarations and consistency, without proving declared goals."""
    return _execute('check', source, file)


def ask(goal, *, source=None, file=None):
    """Ask one ground question using the REPL's entailment semantics."""
    return _execute('ask', source, file, goal)


def select(query, *, source=None, file=None):
    """Return projected variable names and sorted rows of MODEL tokens."""
    return _execute('select', source, file, query)


def infer(operation, expression, *, engine='auto', world=None, source=None, file=None):
    """Run a single typed request and return native status and evidence."""
    text, path = _input(source, file)
    return execute(Request(operation, expression, engine, world), text, path).export()
