"""
:mod:`modellang_core.server` module.

Handle Language Server Protocol requests for MODEL.

Notes
-----
Standard output is reserved for JSON-RPC messages.
"""

import json
import re
import sys
from collections.abc import Callable
from typing import BinaryIO, Self

from .editor import (
    EDITABLE,
    KEYS,
    TYPES,
    Doc,
    Workspace,
    overlay,
    path_of,
    protected,
    span,
)
from .workbench import Workbench

# SECTION: CONSTANTS


CAPS = {
    'textDocumentSync': {'openClose': True, 'change': 1, 'save': {'includeText': True}},
    'hoverProvider': True,
    'definitionProvider': True,
    'referencesProvider': True,
    'documentSymbolProvider': True,
    'renameProvider': {'prepareProvider': True},
    'completionProvider': {'triggerCharacters': ['.', '\\', ':']},
    'documentFormattingProvider': True,
    'codeLensProvider': {'resolveProvider': False},
    'positionEncoding': 'utf-16',
}


# !SECTION


# SECTION: FUNCTIONS (1 of 2)


def format_edits(
    doc: Doc,
) -> list[dict[str, object]]:
    """
    Normalize whitespace without moving declarations or comments.

    Parameters
    ----------
    doc : Doc
        Open editor document.

    Returns
    -------
    list of dict
        Replacement text with UTF-16 ranges for changed lines.
    """
    result = []
    for i, raw in enumerate(doc.lines):
        line = raw.removesuffix('\r')
        clean = line.rstrip()
        clean = re.sub(r'^( *)([A-Za-z_][A-Za-z_0-9]*) *: *(?=\S)', r'\1\2: ', clean)
        clean = re.sub(r'^( *)([A-Za-z_][A-Za-z_0-9]*) +:$', r'\1\2:', clean)
        if clean != line:
            result.append(dict(range=span(i, line, 0, len(line)), newText=clean))
    return result


# !SECTION


# SECTION: CLASSES


class Server(Workspace):
    """Dispatch editor requests while retaining open document state."""

    def __init__(
        self: Self,
        send: Callable[[dict[str, object]], None],
    ) -> None:
        """
        Initialize the language server with its message sender.

        Parameters
        ----------
        send : Callable[[dict[str, object]], None]
            Callback that delivers a protocol message.
        """
        super().__init__()
        self.send = send
        self.stopping = False
        self.uris = {}
        self.workbench = Workbench()

    def publish(self: Self) -> None:
        """Publish diagnostics for the current in-memory versions."""
        for path, _text in self.buffers.items():
            try:
                findings = self.doc(path).diagnostics()
            except Exception as e:
                findings = [
                    dict(
                        range=span(0, '', 0, 0),
                        severity=1,
                        source='MODEL',
                        message=str(e),
                    ),
                ]
            self.send(
                dict(
                    method='textDocument/publishDiagnostics',
                    params=dict(
                        uri=self.uris[path],
                        version=self.versions[path],
                        diagnostics=findings,
                    ),
                ),
            )

    def handle(
        self: Self,
        method: str,
        p: dict[str, object],
    ) -> object:
        """
        Dispatch a language server request against the active workspace.

        Parameters
        ----------
        method : str
            Operation selected by the caller.
        p : dict[str, object]
            Predicate or property identifier.

        Returns
        -------
        object
            Response payload for the selected request.

        Raises
        ------
        NotImplementedError
            If the requested method is unsupported.
        """
        if method == 'initialize':
            roots = p.get('workspaceFolders') or [{'uri': p.get('rootUri') or ''}]
            self.roots = [
                path_of(r['uri']) for r in roots if r['uri'].startswith('file:')
            ]
            return {
                'capabilities': CAPS,
                'serverInfo': {'name': 'MODEL', 'version': '0.1.1'},
            }
        if method == 'shutdown':
            self.stopping = True
            return
        if method in (
            'initialized',
            '$/cancelRequest',
            '$/setTrace',
            'workspace/didChangeConfiguration',
        ):
            return
        if method == 'workspace/didChangeWatchedFiles':
            with overlay(self.buffers):
                self.publish()
            return
        if not (
            method.startswith('textDocument/')
            or method in ('model/proofs', 'model/graph', 'model/construct')
        ):
            raise NotImplementedError(method)
        td = p['textDocument']
        uri = td['uri']
        path = path_of(uri)
        action = method.split('/')[-1]
        if action in ('didOpen', 'didSave', 'didChange', 'didClose'):
            if action == 'didClose':
                self.workbench.sessions.pop(path, None)
                for mapping in (self.buffers, self.versions, self.uris):
                    mapping.pop(path, None)
                self.send(
                    dict(
                        method='textDocument/publishDiagnostics',
                        params=dict(uri=uri, diagnostics=[]),
                    ),
                )
            else:
                if action == 'didChange':
                    if td['version'] <= self.versions.get(path, -1):
                        return
                    text = p['contentChanges'][-1]['text']
                elif action == 'didOpen':
                    text = td['text']
                else:
                    text = p.get('text', self.buffers.get(path, ''))
                self.buffers[path] = text
                self.uris[path] = uri
                self.versions[path] = td.get('version', self.versions.get(path, 0))
            with overlay(self.buffers):
                self.publish()
            return
        with overlay(self.buffers):
            d = self.doc(path)
            if method in ('model/graph', 'model/construct'):
                return self.workbench.request(action, d, p, self.versions.get(path))
            if action == 'formatting':
                return [] if protected(path) else format_edits(d)
            if action == 'documentSymbol':
                return [
                    dict(name=k, kind=TYPES[v[0]], location=d.declaration(k))
                    for k, v in d.symbols.items()
                ]
            if action in ('codeLens', 'proofs'):
                proofs = d.proofs()
                if action == 'proofs':
                    return proofs
                return [
                    dict(
                        range=span(row['line'], d.lines[row['line']], 0, 0),
                        command=dict(
                            title=row['status'] + ' · Explore proof',
                            command='model.explore',
                            arguments=[uri, row['line']],
                        ),
                    )
                    for row in proofs
                ]
            pos = p['position']
            if action == 'completion':
                return self.complete(d, pos)
            owner, name = self.target(d, pos)
            if action == 'hover':
                if owner:
                    kind, n, _, _ = owner.symbols[name]
                    detail = owner.lines[n].strip()
                    if kind in ('attributes', 'relations'):
                        detail += '\n' + '\n'.join(
                            line.strip()
                            for line in owner.lines[n + 1 : n + 4]
                            if line.startswith('    ')
                        )
                    return {
                        'contents': {
                            'kind': 'plaintext',
                            'value': f'{name} · {kind} · {owner.path.name}\n{detail}',
                        },
                    }
                token = d.word(pos)[1]
                if token in KEYS:
                    return {'contents': KEYS[token]}
                return None
            if action == 'definition':
                i, _, _ = d.position(pos)
                if d.sections[i] == 'imports':
                    for a in d.imports:
                        if (
                            d.symbols[a][1] == i
                            and (dest := d.target(a))
                            and (dest.is_file() or dest in self.buffers)
                        ):
                            return dict(uri=dest.as_uri(), range=span(0, '', 0, 0))
                return owner.declaration(name) if owner else None
            if action == 'references':
                return (
                    list(
                        self.occurrences(
                            owner,
                            name,
                            p['context']['includeDeclaration'],
                        ),
                    )
                    if owner
                    else []
                )
            if action == 'prepareRename':
                if (
                    not owner
                    or owner.symbols[name][0] not in EDITABLE
                    or protected(owner.path)
                    or owner.table
                ):
                    return None
                i, line, col = d.position(pos)
                for m in re.finditer(r'\w+', line):
                    if m.start() <= col <= m.end() and m[0] == name:
                        return span(i, line, m.start(), m.end())
                return None
            if action == 'rename':
                return self.rename(owner, name, p['newName'])
        raise NotImplementedError(method)


# !SECTION


# SECTION: FUNCTIONS (2 of 2)


def receive(
    stream: BinaryIO,
) -> object:
    """
    Read one length-prefixed language server message.

    Parameters
    ----------
    stream : binary stream
        Input containing LSP headers and a JSON body.

    Returns
    -------
    object
        Decoded JSON or None at end of stream.

    Raises
    ------
    ValueError
        If the length or JSON body is invalid.
    """
    length = None
    while True:
        line = stream.readline(8192)
        if not line:
            return None
        if line in (b'\r\n', b'\n'):
            break
        key, _, value = line.partition(b':')
        if key.lower() == b'content-length':
            length = int(value)
    if length is None or not 0 <= length <= 32 * 1024 * 1024:
        raise ValueError('invalid Content-Length')
    return json.loads(stream.read(length))


def serve() -> int:
    """
    Serve the language protocol on standard input and output.

    Returns
    -------
    int
        Zero on clean exit or one on exit without shutdown.

    Raises
    ------
    ValueError
        Handled internally for requests received after shutdown.
    """

    def send(
        msg: dict[str, object],
    ) -> None:
        """
        Write a framed JSON-RPC message to the output stream.

        Parameters
        ----------
        msg : dict[str, object]
            JSON-RPC response or notification.
        """
        payload = json.dumps({'jsonrpc': '2.0', **msg}, ensure_ascii=False).encode()
        sys.stdout.buffer.write(
            f'Content-Length: {len(payload)}\r\n\r\n'.encode() + payload,
        )
        sys.stdout.buffer.flush()

    server = Server(send)
    while True:
        try:
            msg = receive(sys.stdin.buffer)
        except (ValueError, UnicodeError) as e:
            send(dict(id=None, error=dict(code=-32700, message=str(e))))
            continue
        if msg is None:
            return 0
        if not isinstance(msg, dict) or not isinstance(msg.get('method'), str):
            send(dict(id=None, error=dict(code=-32600, message='invalid request')))
            continue
        if msg['method'] == 'exit':
            return 0 if server.stopping else 1
        try:
            if server.stopping:
                raise ValueError('server has shut down')
            result = server.handle(msg['method'], msg.get('params') or {})
            if 'id' in msg:
                send(dict(id=msg['id'], result=result))
        except Exception as exc:
            if 'id' in msg:
                send(
                    dict(
                        id=msg['id'],
                        error=dict(
                            code=-32601
                            if isinstance(exc, NotImplementedError)
                            else -32602,
                            message=str(exc),
                        ),
                    ),
                )
            else:
                print(str(exc), file=sys.stderr)


# !SECTION


# SECTION: MAIN ENTRY POINT


if __name__ == '__main__':
    sys.exit(serve())


# !SECTION
