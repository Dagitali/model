"""Versioned editor requests for the same checked sessions used by the CLI."""

from .construct import ProofSession
from .explorer import explore, explorer_html
from .kernel import require


class Workbench:
    def __init__(self):
        self.sessions = {}
        self.serial = 0

    def request(
        self,
        action,
        doc,
        params,
        version,
    ):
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
            require(
                previous and params.get('revision') == previous[0],
                'Proof context changed. Reopen Construct Proof.',
            )
            session = previous[1]
            if op == 'apply':
                session.apply(params.get('number'))
            elif op == 'focus':
                session.focus(params.get('number'))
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
