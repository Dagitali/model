"""
:mod:`modellang_core.editor.server` module.

Handle Language Server Protocol requests for MODEL.

Notes
-----
Standard output is reserved for JSON-RPC messages.
"""

import json
import re
import sys
from collections.abc import Callable
from typing import Any, BinaryIO, Self

from ..language.repairs import revised, revision
from ..version import runtime_version
from .document import TYPES, Doc, overlay
from .positions import path_of, protected, span
from .workbench import Workbench
from .workspace import KEYS, Workspace

# SECTION: CONSTANTS


CAPS = {
    'textDocumentSync': {'openClose': True, 'change': 1, 'save': {'includeText': True}},
    'hoverProvider': True,
    'codeActionProvider': True,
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


# SECTION: PROTECTED ERRORS


class _InvalidRequest(ValueError):
    """Distinguish a non-object JSON payload from a malformed frame."""


# !SECTION


# SECTION: CLASSES


class Server(Workspace):
    """Dispatch editor requests while retaining open document state."""

    # SECTION: Magic Methods (Object Lifecycle)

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
        self.workbench = Workbench()

    # !SECTION

    # SECTION: Instance Methods

    def code_actions(
        self: Self,
        doc: Doc,
        params: dict[str, Any],
    ) -> list[dict[str, Any]]:
        """
        Offer versioned quick fixes from fresh server-side diagnostics.

        Parameters
        ----------
        doc : Doc
            Current open buffer.
        params : dict
            Requested range and original client diagnostics.

        Returns
        -------
        list
            Explicit choices with UTF-16 replacement ranges.
        """
        context = params.get('context', {})
        if 'quickfix' not in context.get('only', ['quickfix']):
            return []
        digest = revision(doc.text)
        if any(
            (item.get('data') or {}).get('revision', digest) != digest
            for item in context.get('diagnostics', [])
            if item.get('source') == 'MODEL'
        ):
            return []
        requested = params['range']
        actions = []
        for finding in self.diagnostics(doc):
            data = finding.get('data', {})
            region = finding['range']
            if (region['end']['line'], region['end']['character']) < (
                requested['start']['line'],
                requested['start']['character'],
            ) or (region['start']['line'], region['start']['character']) > (
                requested['end']['line'],
                requested['end']['character'],
            ):
                continue
            for edit in data.get('candidates', []):
                replacement = edit['replacement']
                if data['review_policy'] == 'safe':
                    try:
                        revised(doc.text, doc.path, [data])
                    except (ValueError, OSError, RecursionError):
                        continue
                change = dict(
                    textDocument=dict(
                        uri=params['textDocument']['uri'],
                        version=self.versions[doc.path],
                    ),
                    edits=[dict(range=region, newText=replacement)],
                )
                actions.append(
                    dict(
                        title=f'Replace {edit['original']} with {replacement}'
                        if replacement
                        else 'Remove trailing whitespace',
                        kind='quickfix',
                        diagnostics=[finding],
                        edit=dict(documentChanges=[change]),
                    ),
                )
        return actions

    def handle(
        self: Self,
        method: str,
        p: dict[str, Any],
    ) -> object:
        """
        Dispatch a language server request against the active workspace.

        Parameters
        ----------
        method : str
            Operation selected by the caller.
        p : dict[str, Any]
            Request parameters decoded from the language client.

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
                'serverInfo': {'name': 'MODEL', 'version': runtime_version()},
            }
        if method == 'shutdown':
            self.stopping = True
            return None
        if method in (
            'initialized',
            '$/cancelRequest',
            '$/setTrace',
            'workspace/didChangeConfiguration',
        ):
            return None
        if method == 'workspace/didChangeWatchedFiles':
            self.publish()
            return None
        if not (
            method.startswith('textDocument/')
            or method in ('model/proofs', 'model/graph', 'model/construct')
        ):
            raise NotImplementedError(method)
        td = p['textDocument']
        uri = td['uri']
        path = path_of(uri)
        action = method.rpartition('/')[2]
        if action in ('didOpen', 'didSave', 'didChange', 'didClose'):
            if action == 'didClose':
                self.workbench.sessions.pop(path, None)
                for mapping in (self.buffers, self.versions, self.uris):
                    mapping.pop(path, None)
                params = dict(uri=uri, diagnostics=[])
                self.send(dict(method='textDocument/publishDiagnostics', params=params))
            else:
                if action == 'didChange':
                    if td['version'] <= self.versions.get(path, -1):
                        return None
                    text = p['contentChanges'][-1]['text']
                elif action == 'didOpen':
                    text = td['text']
                else:
                    text = p.get('text', self.buffers.get(path, ''))
                self.buffers[path] = text
                self.uris[path] = uri
                self.versions[path] = td.get('version', self.versions.get(path, 0))
            self.publish()
            return None
        with overlay(self.buffers):
            d = self.doc(path)
            if method in ('model/graph', 'model/construct'):
                return self.workbench.request(action, d, p, self.versions.get(path))
            if action == 'codeAction':
                if protected(path) or path not in self.versions:
                    return []
                return self.code_actions(d, p)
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
            if action in ('definition', 'hover') and (
                matches := self.dictionary_at(d, pos)
            ):
                if action == 'definition':
                    return (
                        matches[0].location
                        if len(matches) == 1
                        else [m.location for m in matches]
                    )
                detail = '\n\n'.join(
                    f'{m.reference} · {m.detail}\n{m.term.declaration}' for m in matches
                )
                return dict(contents=dict(kind='plaintext', value=detail))
            owner, name = self.target(d, pos)
            if action == 'hover':
                if owner and name:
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
                return {'contents': KEYS[token]} if token and token in KEYS else None
            if action == 'definition':
                i, _, _ = d.position(pos)
                if d.sections[i] == 'imports':
                    for a in d.imports:
                        if (
                            d.symbols[a][1] == i
                            and (dest := d.target(a))
                            and (dest.is_file() or dest in self.buffers)
                        ):
                            return dict(
                                uri=self.uris.get(dest, dest.as_uri()),
                                range=span(0, '', 0, 0),
                            )
                return owner.declaration(name) if owner and name else None
            if action == 'references':
                if not owner or not name:
                    return []
                include = p['context']['includeDeclaration']
                return list(self.occurrences(owner, name, include))
            if action == 'prepareRename':
                if not owner or not name or not owner.can_rename(name):
                    return None
                i, line, col = d.position(pos)
                for m in re.finditer(r'\w+', line):
                    if m.start() <= col <= m.end() and m[0] == name:
                        return span(i, line, m.start(), m.end())
                return None
            if action == 'rename':
                return self.rename(owner, name, p['newName'])
        raise NotImplementedError(method)

    def publish(self: Self) -> None:
        """Publish diagnostics for the current in-memory versions."""
        with overlay(self.buffers):
            for path in self.buffers:
                try:
                    findings = self.diagnostics(self.doc(path))
                except Exception as exc:
                    start = span(0, '', 0, 0)
                    findings = [
                        dict(range=start, severity=1, source='MODEL', message=str(exc)),
                    ]
                params = dict(
                    uri=self.uris[path],
                    version=self.versions[path],
                    diagnostics=findings,
                )
                self.send(dict(method='textDocument/publishDiagnostics', params=params))

    # !SECTION


# !SECTION


# SECTION: FUNCTIONS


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
    try:
        changed = revised(doc.text, doc.path, [], formatting=True)
    except (ValueError, OSError, RecursionError):
        return []
    result: list[dict[str, object]] = []
    for i, (raw, new) in enumerate(zip(doc.lines, changed.split('\n'), strict=True)):
        line = raw.removesuffix('\r')
        clean = new.removesuffix('\r')
        if clean != line:
            result.append(dict(range=span(i, line, 0, len(line)), newText=clean))
    return result


def receive(
    stream: BinaryIO,
) -> dict[str, Any] | None:
    """
    Read one length-prefixed language server message.

    Parameters
    ----------
    stream : binary stream
        Input containing LSP headers and a JSON body.

    Returns
    -------
    dict or None
        Decoded message or None at end of stream.

    Raises
    ------
    ValueError
        If the length is invalid or the body is incomplete or malformed.
    _InvalidRequest
        If the decoded message is not a JSON object.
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
    body = stream.read(length)
    if len(body) != length:
        raise ValueError('truncated message body')
    message = json.loads(body)
    if not isinstance(message, dict):
        raise _InvalidRequest('invalid request')
    return message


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
        except ValueError as e:
            code = -32600 if isinstance(e, _InvalidRequest) else -32700
            send(dict(id=None, error=dict(code=code, message=str(e))))
            continue
        if msg is None:
            return 0
        if not isinstance(msg.get('method'), str):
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
                code = -32601 if isinstance(exc, NotImplementedError) else -32602
                send(dict(id=msg['id'], error=dict(code=code, message=str(exc))))
            else:
                print(str(exc), file=sys.stderr)


# !SECTION


# SECTION: MAIN ENTRY POINT


if __name__ == '__main__':
    sys.exit(serve())


# !SECTION
