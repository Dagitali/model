"""
:mod:`tests.support.editor` module.

Exercise document notifications against an in-memory language server.
"""

import json
from collections.abc import Callable
from pathlib import Path
from typing import Any, Protocol, Self, TypedDict

import pytest

from modellang_core.editor import Doc
from modellang_core.server import Server
from tests.support import checked_field

# SECTION: TYPES


class ProofDocument(Protocol):
    """Expose the editor's ordered proof summaries to reasoning tests."""

    def proofs(self: Self) -> list[dict[str, object]]:
        """
        Collect the proof results.

        Returns
        -------
        list
            Proof summaries ordered by source location.
        """
        ...


proof_document: Callable[[Path, str], ProofDocument] = Doc


class DocumentRef(TypedDict):
    """Identify an open document and its current revision."""

    uri: str
    version: int


# !SECTION


# SECTION: FUNCTIONS


def frame(**message: object) -> bytes:
    """
    Encode a JSON-RPC message with its UTF-8 byte count.

    Parameters
    ----------
    **message : object
        Request or notification fields.

    Returns
    -------
    bytes
        Message ready for the language server's input stream.
    """
    data = json.dumps(dict(jsonrpc='2.0', **message), ensure_ascii=False).encode()
    return f'Content-Length: {len(data)}\r\n\r\n'.encode() + data


# !SECTION


# SECTION: CLASSES


class EditorSuite:
    """Open an isolated editor workspace for each test."""

    filename: str
    source: str
    root: Path
    path: Path
    server: Server
    notes: list[dict[str, Any]]
    doc: DocumentRef

    @pytest.fixture(autouse=True)
    def prepare_workspace(
        self: Self,
        tmp_path: Path,
    ) -> None:
        """
        Initialize a server for editor and proof session requests.

        Parameters
        ----------
        tmp_path : Path
            Isolated directory for the open buffers and their imports.
        """
        self.root = tmp_path.resolve()
        self.path = self.root / self.filename
        self.notes = []
        self.server = Server(self.notes.append)
        self.server.handle('initialize', {'rootUri': self.root.as_uri()})
        self.doc = self.open(self.source)

    @property
    def diagnostics(self: Self) -> list[dict[str, Any]]:
        """
        Read the latest diagnostics for the primary buffer.

        Returns
        -------
        list
            Findings published for the active URI and revision.
        """
        for event in reversed(self.notes):
            params = event['params']
            if params['uri'] == self.doc['uri']:
                assert params['version'] == self.doc['version']
                return checked_field(params, 'diagnostics', list)
        pytest.fail(f'No diagnostics for {self.doc}')

    def change(
        self: Self,
        text: str,
        version: int | None = None,
    ) -> None:
        """
        Replace the active buffer and publish its document version.

        Parameters
        ----------
        text : str
            Source text to interpret.
        version : int, optional
            Explicit revision for stale edits, otherwise the next revision.
        """
        revision = self.doc['version'] + 1 if version is None else version
        document = DocumentRef(uri=self.doc['uri'], version=revision)
        self.server.handle(
            'textDocument/didChange',
            dict(textDocument=document, contentChanges=[dict(text=text)]),
        )
        if revision > self.doc['version']:
            self.doc = document

    def open(
        self: Self,
        text: str,
        path: Path | None = None,
    ) -> DocumentRef:
        """
        Notify the server that a source buffer has opened.

        Parameters
        ----------
        text : str
            Source text to interpret.
        path : Path, optional
            Document location, defaulting to the primary buffer.

        Returns
        -------
        DocumentRef
            Document reference for subsequent requests.
        """
        doc = DocumentRef(uri=(path or self.path).as_uri(), version=1)
        self.server.handle(
            'textDocument/didOpen',
            dict(textDocument=dict(doc, text=text)),
        )
        return doc

    def request(
        self: Self,
        method: str,
        line: int = 0,
        col: int = 0,
        document: DocumentRef | None = None,
        **extras: object,
    ) -> Any:
        """
        Dispatch a document request at the specified position.

        Parameters
        ----------
        method : str
            Document operation or fully qualified MODEL method.
        line : int, optional
            Zero-based cursor line.
        col : int, optional
            Cursor column in the test document.
        document : DocumentRef, optional
            Open buffer and revision, defaulting to the active document.
        **extras : object
            Additional protocol request fields.

        Returns
        -------
        object
            Method-specific result, such as a location, list or null.
        """
        params = dict(textDocument=document or self.doc, **extras)
        if '/' not in method:
            method = 'textDocument/' + method
            params['position'] = dict(line=line, character=col)
        return self.server.handle(method, params)


# !SECTION
