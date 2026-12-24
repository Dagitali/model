"""
:mod:`tests.support.editor` module.

Exercise document notifications against an in-memory language server.
"""

import json
from pathlib import Path
from typing import Any, Self, TypedDict

import pytest

from modellang_core.server import Server

# SECTION: TYPES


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
        self.notes: list[dict[str, Any]] = []
        self.server = Server(self.notes.append)
        self.server.handle('initialize', {'rootUri': self.root.as_uri()})
        self.doc = self.open(self.source)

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
            self.doc.update(document)


# !SECTION
