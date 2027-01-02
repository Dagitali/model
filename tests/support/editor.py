"""
:mod:`tests.support.editor` module.

Exercise document notifications against an in-memory language server.
"""

import json
from collections.abc import Callable
from pathlib import Path
from typing import Any, Protocol, Self, TypedDict

import pytest

from modellang_core.editor.document import Doc
from modellang_core.editor.server import Server
from tests import EXAMPLES
from tests.support import checked_field
from tests.support.workspace import FileSuite

# SECTION: CONSTANTS


SOURCE = (EXAMPLES / 'proofs/squares.model').read_text(encoding='utf-8')
ATTRIBUTES = 'attributes:\n  sides:\n    domain: Square\n    range: Natural\n'
LINES = SOURCE.splitlines()
SQUARE_LINE = LINES.index('      - ?x is_a Square')
SQUARE = (SQUARE_LINE, LINES[SQUARE_LINE].index('Square'))
IMPORT = 'ontology: App\nversion: 1\nimports:\n  g: lib.model'
LIBRARY = 'ontology: Geo\nversion: 1\nclasses:\n  - Box'


# !SECTION


# SECTION: PROTOCOLS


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


# !SECTION


# SECTION: TYPED DICTIONARIES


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


class EditorSuite(FileSuite):
    """Open an isolated editor workspace for each test."""

    source: str
    server: Server
    notes: list[dict[str, Any]]
    doc: DocumentRef

    # SECTION: FIXTURES

    @pytest.fixture(autouse=True)
    def prepare_editor(
        self: Self,
        prepare_workspace: None,
    ) -> None:
        """
        Initialize a server for editor and proof session requests.

        Parameters
        ----------
        prepare_workspace : None
            Create the workspace before opening buffers and their imports.
        """
        self.root = self.root.resolve()
        self.notes = []
        self.server = Server(self.notes.append)
        self.server.handle('initialize', {'rootUri': self.root.as_uri()})
        self.doc = self.open(self.source)

    # !SECTION

    # SECTION: Properties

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

    # !SECTION

    # SECTION: Instance Methods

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
            {'textDocument': {**doc, 'text': text}},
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
            Method-specific result, such as a location, list, or null.
        """
        params = dict(textDocument=document or self.doc, **extras)
        if '/' not in method:
            method = 'textDocument/' + method
            params['position'] = dict(line=line, character=col)
        return self.server.handle(method, params)

    # !SECTION


# !SECTION
