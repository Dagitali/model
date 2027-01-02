"""
:mod:`modellang_core.editor.workbench` module.

Versioned editor requests for the same checked sessions used by the CLI.
"""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING, Any, Self

from ..interactive.construct import ProofSession
from ..interactive.explorer import explore, explorer_html
from ..kernel import require

if TYPE_CHECKING:
    from .document import Doc

# SECTION: CLASSES


class Workbench:
    """Manage interactive proof sessions and versioned editor actions."""

    # SECTION: Magic Methods (Object Lifecycle)

    def __init__(self: Self) -> None:
        """Initialize the session registry and revision counter."""
        self.sessions: dict[Path, tuple[int, ProofSession]] = {}
        self.serial = 0

    # !SECTION

    # SECTION: Instance Methods

    def request(
        self: Self,
        action: str,
        doc: Doc,
        params: dict[str, Any],
        version: int | None,
    ) -> dict[str, Any] | str:
        """
        Handle an editor action against the specified document revision.

        Parameters
        ----------
        action : str
            Requested editor operation.
        doc : Doc
            Source buffer and its symbol index.
        params : dict
            Arguments supplied by the language client.
        version : int or None
            Editor revision, or None when the file is not open.

        Returns
        -------
        object
            Updated session state or rendered graph for the action.

        Raises
        ------
        ValueError
            If the action is unsupported or the session state is invalid.
        """
        require(
            version is not None and params['textDocument'].get('version') == version,
            'The document changed. Reopen the command.',
        )
        if action == 'graph':
            return explorer_html(explore(doc.path, source=doc.text))
        op = params.get('action', 'open')
        previous = self.sessions.get(doc.path)
        # Recheck the whole linked manifest, including unsaved imported files.
        fresh = ProofSession(doc.path, source=doc.text)
        if previous and previous[1].lock != fresh.lock:
            self.sessions.pop(doc.path)
            previous = None
        if op == 'open':
            session = previous[1] if previous else fresh
        else:
            if previous is None or params.get('revision') != previous[0]:
                raise ValueError('Proof context changed. Reopen Construct Proof.')
            session = previous[1]
            if op in ('apply', 'focus'):
                number = params.get('number')
                if isinstance(number, bool) or not isinstance(number, (int, str)):
                    raise ValueError(f'{op} requires a choice number or name')
                select = session.apply if op == 'apply' else session.focus
                select(number)
            elif op == 'undo':
                session.undo()
            elif op == 'reset':
                session.reset()
            elif op == 'export':
                return session.certificate()
            elif op != 'hint':
                raise ValueError('unknown proof action')
        self.serial += 1
        self.sessions[doc.path] = (self.serial, session)
        if session.complete:
            session.certificate()
        return dict(
            revision=self.serial,
            current=session.current,
            complete=session.complete,
            goals=session.goals(),
            context=session.context(),
            choices=session.choices(),
            hint=session.hint() if op == 'hint' else None,
        )

    # !SECTION


# !SECTION
