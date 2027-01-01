"""
:mod:`modellang_core.interactive.construct` module.

Construct signed Horn proofs interactively and replay them independently.
"""

from __future__ import annotations

import argparse
import json
import sys
from copy import deepcopy
from pathlib import Path
from typing import Any, Self

from ..kernel import replay, require
from ..language.provenance import manifest
from ..language.validation import checked
from ..logic.horn import Atom, predicate_index
from ..presentation.rendering import render
from ..verification.certificates import pack
from ..verification.horn import ProofStep, completion, horn_payload

# SECTION: CONSTANTS


HELP = """:help [TOPIC]      list proof commands or explain one
goals              list obligations and their status
focus NAME|N       select an obligation
context            list available facts, assumptions, and derived rows
choices            list applicable rules with premise rows and conclusions
apply RULE|N       derive one conclusion
hint               show a verified next step without applying it
next               apply just the suggested step
undo               remove the last step
reset              remove all steps of this goal
save PATH          save progress to a new file
export PATH        write a replayed certificate for all goals
quit               leave proof mode or stop the batch without saving"""


# !SECTION


# SECTION: CLASSES


class ProofSession:
    """
    A fresh context for every source obligation. Public indices start at 1.
    """

    # SECTION: Magic Methods (Object Lifecycle)

    def __init__(
        self: Self,
        path: str | Path,
        *,
        source: str | None = None,
    ) -> None:
        """
        Prepare an independent proof state for each obligation.

        Parameters
        ----------
        path : str or Path
            Source location.
        source : str, optional
            Override the file contents with in-memory text.

        Raises
        ------
        ValueError
            If the program cannot produce Horn obligations.
        """
        path = Path(path)
        program = checked(
            path.read_text(encoding='utf8') if source is None else source,
            path,
        )
        self._base = horn_payload(program, manifest(program))
        self._rules = program[2]
        self._claims: list[dict[str, Any]] = deepcopy(self._base['claims'])
        self.current = next(
            (i for i, c in enumerate(self._claims, 1) if not self._done(c)),
            1,
        )

    # !SECTION

    # SECTION: Class Methods

    @classmethod
    def resume(
        cls: type[Self],
        path: str | Path,
        snapshot: str | Path,
    ) -> ProofSession:
        """
        Restore a session after checking the source lock.

        Parameters
        ----------
        path : str or Path
            Original ontology file.
        snapshot : str or Path
            Saved session file.

        Returns
        -------
        'ProofSession'
            Session with restored steps and focus.

        Raises
        ------
        ValueError
            If the lock, format, or proof steps are invalid.
        """
        session = cls(path)
        doc = json.loads(Path(snapshot).read_text(encoding='utf8'))
        require(
            isinstance(doc, dict)
            and doc.get('format') == 'MODEL-session/1'
            and doc.get('lock') == session._base['lock'],
            'session source or format mismatch',
        )
        groups = doc.get('steps')
        require(
            type(groups) is list
            and len(groups) == len(session._claims)
            and type(doc.get('focus')) is int,
            'invalid session',
        )
        for i, steps in enumerate(groups, 1):
            session.focus(i)
            require(type(steps) is list, 'invalid step list')
            for step in steps:
                for j, option in enumerate(session._options(), 1):
                    if json.dumps(option) == json.dumps(step):
                        session.apply(j)
                        break
                else:
                    raise ValueError('invalid saved application')
        session.focus(doc['focus'])
        return session

    # !SECTION

    # SECTION: Properties

    @property
    def complete(self: Self) -> bool:
        """
        Check all proof obligations.

        Returns
        -------
        bool
            True when every conclusion has been reached.
        """
        return all(map(self._done, self._claims))

    @property
    def lock(self: Self) -> str:
        """
        Identify the underlying proof inputs.

        Returns
        -------
        str
            Source lock digest.
        """
        lock = self._base['lock']
        assert isinstance(lock, str)
        return lock

    # !SECTION

    # SECTION: Instance Methods

    def apply(
        self: Self,
        key: int | str,
    ) -> str:
        """
        Replay and append a single rule application.

        Parameters
        ----------
        key : int or str
            One-based number or unambiguous name.

        Returns
        -------
        str
            Rendered conclusion.

        Raises
        ------
        ValueError
            If the option is invalid or replay fails.
        """
        options = self._options()
        i = select(key, [s[0] for s in options], 'application')
        rule, references, conclusion = options[i]
        step: ProofStep = [rule, references, conclusion]
        steps = self._active['steps']
        self._replay(steps + [step], conclusion)
        steps.append(step)
        return render(conclusion)

    def certificate(self: Self) -> dict[str, object]:
        """
        Package and replay the finished proof.

        Returns
        -------
        dict[str,object]
            Verified certificate for all claims.

        Raises
        ------
        ValueError
            If goals are incomplete or replay fails.
        """
        require(self.complete, 'unfinished proof obligations')
        return pack(dict(self._base, claims=self._claims))

    def choices(self: Self) -> list[dict[str, object]]:
        """
        List applicable rule instances.

        Returns
        -------
        list[dict[str,object]]
            Numbered applications with their supporting rows.
        """
        return [
            dict(
                number=i,
                rule=name,
                rows=[j + 1 for j in refs],
                conclusion=render(atom),
            )
            for i, (name, refs, atom) in enumerate(self._options(), 1)
        ]

    def context(self: Self) -> list[dict[str, object]]:
        """
        Inspect available premises for the active goal.

        Returns
        -------
        list[dict[str,object]]
            Numbered facts, assumptions, and conclusions.
        """
        c = self._active
        labels = (
            ['fact'] * len(self._base['facts'])
            + ['given'] * len(c['given'])
            + [s[0] for s in c['steps']]
        )
        return [
            dict(row=i, statement=render(a), source=label)
            for i, (a, label) in enumerate(zip(self._rows(c), labels, strict=False), 1)
        ]

    def focus(
        self: Self,
        key: int | str,
    ) -> None:
        """
        Select the active goal.

        Parameters
        ----------
        key : int or str
            One-based number or unambiguous name.

        Raises
        ------
        ValueError
            If the goal is absent or ambiguous.
        """
        names = [c['name'] for c in self._claims]
        i = select(key, names, 'goal')
        self.current = i + 1

    def goals(self: Self) -> list[dict[str, object]]:
        """
        List the proof obligations.

        Returns
        -------
        list[dict[str,object]]
            Numbered goals with progress and completion flags.
        """
        return [
            dict(
                number=i,
                name=c['name'],
                goal=render(c['goal']),
                steps=len(c['steps']),
                done=self._done(c),
            )
            for i, c in enumerate(self._claims, 1)
        ]

    def hint(self: Self) -> dict[str, object] | None:
        """
        Replay a possible completion without changing the proof.

        Returns
        -------
        dict[str,object] or None
            Next suggested step or None when no hint is available.

        Raises
        ------
        ValueError
            If the replayed step is unavailable.
        """
        c = self._active
        if self._done(c):
            return None
        tail = completion(self._rows(c), self._rules, c['goal'])
        if tail is None:
            return None
        self._replay(c['steps'] + tail, c['goal'])
        conclusion = tail[0][2]
        assert isinstance(conclusion, tuple)
        for option in self.choices():
            if (option['rule'], option['conclusion']) == (
                tail[0][0],
                render(conclusion),
            ):
                return dict(option, remaining=len(tail))
        raise ValueError('replayed step unavailable')

    def reset(self: Self) -> None:
        """
        Discard steps for the active goal only.
        """
        self._active['steps'].clear()

    def save(
        self: Self,
        path: str | Path,
    ) -> None:
        """
        Save the current proof state without overwriting a file.

        Parameters
        ----------
        path : str or Path
            New snapshot location.
        """
        save_new(
            path,
            dict(
                format='MODEL-session/1',
                lock=self._base['lock'],
                focus=self.current,
                steps=[c['steps'] for c in self._claims],
            ),
        )

    def undo(self: Self) -> None:
        """
        Remove the latest step of the active proof.

        Raises
        ------
        ValueError
            If there is no step to undo.
        """
        require(self._active['steps'], 'no step to undo')
        self._active['steps'].pop()

    def verify(
        self: Self,
        doc: dict[str, object],
    ) -> None:
        """
        Replay another proof against these source obligations.

        Parameters
        ----------
        doc : dict
            Certificate containing the same premises and goals.

        Raises
        ------
        ValueError
            If the proof is invalid or belongs to different claims.
        """
        payload = deepcopy(replay(doc))
        for claim in payload['claims']:
            claim['steps'] = []
        require(
            payload == json.loads(json.dumps(self._base)),
            'certificate does not match source obligations',
        )

    # !SECTION

    # SECTION: Protected Properties

    @property
    def _active(self: Self) -> dict[str, Any]:
        """
        Locate the obligation currently in focus.

        Returns
        -------
        dict
            Mutable claim record for the current goal.
        """
        return self._claims[self.current - 1]

    # !SECTION

    # SECTION: Protected Instance Methods

    def _done(
        self: Self,
        claim: dict[str, Any],
    ) -> bool:
        """
        Check whether the target is present among the available rows.

        Parameters
        ----------
        claim : dict
            Proof obligation with its assumptions and derived steps.

        Returns
        -------
        bool
            Whether the goal is among the established rows.
        """
        return claim['goal'] in self._rows(claim)

    def _options(self: Self) -> list[tuple[str, list[int], Atom]]:
        """
        Enumerate distinct applicable steps for the current obligation.

        Returns
        -------
        list
            Possible next steps, empty for a completed claim.
        """
        if self._done(self._active):
            return []
        rows = self._rows(self._active)
        ids = {a: i for i, a in enumerate(rows)}
        index = predicate_index(ids)
        options: dict[tuple[str, Atom], tuple[str, list[int], Atom]] = {}
        for rule in self._rules:
            for result, parents in rule.conclusions(index):
                if result not in ids:
                    options.setdefault(
                        (rule.name, result),
                        (rule.name, [ids[p] for p in parents], result),
                    )
        return list(options.values())

    def _replay(
        self: Self,
        steps: list[ProofStep],
        goal: Atom,
    ) -> None:
        """
        Replay the selected steps against the specified goal.

        Parameters
        ----------
        steps : sequence
            Recorded applications in proof order.
        goal : tuple
            Ground conclusion to derive.
        """
        claim = dict(self._active, steps=steps, goal=goal)
        pack(dict(self._base, claims=[claim]))

    def _rows(
        self: Self,
        claim: dict[str, Any],
    ) -> list[Atom]:
        """
        Collect base facts, assumptions, and derived rows in proof order.

        Parameters
        ----------
        claim : dict
            Proof obligation with its assumptions and derived steps.

        Returns
        -------
        list
            Available rows in the order used by step numbers.
        """
        return [*self._base['facts'], *claim['given'], *(s[2] for s in claim['steps'])]

    # !SECTION


# !SECTION


# SECTION: FUNCTIONS


def command(
    argv: list[str],
) -> int:
    """
    Run the proof construction command.

    Parameters
    ----------
    argv : list[str]
        Command-line arguments following the command name.

    Returns
    -------
    int
        Process exit status, with zero indicating success.
    """
    parser = argparse.ArgumentParser(
        prog='model construct',
        description=(
            'Construct signed Horn proofs interactively and replay them independently.'
        ),
        epilog=HELP,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument('file', type=Path)
    parser.add_argument(
        '--resume',
        type=Path,
        metavar='SESSION',
        help='replay a saved draft',
    )
    parser.add_argument(
        '--do',
        action='append',
        metavar='COMMAND',
        help='run one proof command per option, in order, until quit or an error',
    )
    parser.add_argument(
        '--check',
        type=Path,
        metavar='CERTIFICATE',
        help='replay a proof of exactly these source claims',
    )
    args = parser.parse_args(argv)
    try:
        if args.check:
            require(
                not args.resume and not args.do,
                '--check must be used alone with the source',
            )
            ProofSession(args.file).verify(
                json.loads(args.check.read_text(encoding='utf8')),
            )
            print('VERIFIED against source obligations')
            return 0
        session = (
            ProofSession.resume(args.file, args.resume)
            if args.resume
            else ProofSession(args.file)
        )
        show(session)
        if args.do:
            for line in args.do:
                if not execute(session, line):
                    break
        else:
            print('Type :help for commands. Use context, choices or hint to begin.')
            while True:
                try:
                    if not execute(session, input('proof> ')):
                        break
                except (EOFError, KeyboardInterrupt):
                    break
                except (ValueError, OSError) as e:
                    print('Error:', e, file=sys.stderr)
        return 0 if session.complete else 1
    except (ValueError, OSError, RecursionError) as e:
        print('model construct:', e, file=sys.stderr)
        return 2


def describe(
    o: dict[str, Any],
) -> str:
    """
    Format a numbered rule application and its premises.

    Parameters
    ----------
    o : dict
        Rule application to display.

    Returns
    -------
    str
        Numbered description of a possible step.
    """
    return f'{o['number']}. {o['rule']} on rows {', '.join(map(str, o['rows']))} → {o['conclusion']}'


def execute(
    session: ProofSession,
    line: str,
) -> bool:
    """
    Apply an interactive command to the current proof session.

    Parameters
    ----------
    session : ProofSession
        Active proof workspace.
    line : str
        Input line to interpret.

    Returns
    -------
    bool
        False for quit, True to continue the session.

    Raises
    ------
    ValueError
        If the command or its arguments are invalid.
    """
    parts = line.strip().split(maxsplit=1)
    if not parts:
        return True
    op = parts[0]
    arg = parts[1] if len(parts) > 1 else ''
    if op in ('help', ':help'):
        from .repl_help import lookup

        print(lookup(arg, HELP) if arg else HELP)
        return True
    if op in ('apply', 'focus', 'save', 'export'):
        require(arg, 'expected an argument for ' + op)
    else:
        require(not arg, 'unexpected argument')
    if op == 'quit':
        return False
    if op == 'context':
        for row in session.context():
            print(row['row'], row['statement'], '·', row['source'])
    elif op == 'choices':
        print('\n'.join(map(describe, session.choices())) or 'No new applications')
    elif op in ('hint', 'next'):
        option = session.hint()
        if option is None:
            print(
                'Already proved'
                if session.goals()[session.current - 1]['done']
                else 'No proof in signed Horn closure',
            )
        else:
            print(describe(option), '· verified path length', option['remaining'])
            if op == 'next':
                number = option['number']
                assert isinstance(number, int)
                session.apply(number)
                show(session)
    elif op in ('goals', 'focus', 'undo', 'reset', 'apply'):
        if op == 'focus':
            session.focus(arg)
        if op == 'undo':
            session.undo()
        if op == 'reset':
            session.reset()
        if op == 'apply':
            print('Derived', session.apply(arg))
        show(session)
    elif op == 'save':
        session.save(arg)
        print('Saved', arg)
    elif op == 'export':
        save_new(arg, session.certificate())
        print('Exported', arg)
    else:
        raise ValueError('unknown command, type :help')
    return True


def save_new(
    path: str | Path,
    data: dict[str, Any],
) -> None:
    """
    Write a new session file without overwriting an existing file.

    Parameters
    ----------
    path : str or Path
        Destination for the draft or certificate.
    data : dict
        Structured data to encode as JSON.

    Raises
    ------
    FileExistsError
        If the destination already exists.
    OSError
        If the new session cannot be written.
    """
    text = json.dumps(data, ensure_ascii=False, indent=2) + '\n'
    with Path(path).open('x', encoding='utf8', newline='\n') as stream:
        stream.write(text)


def select(
    key: int | str,
    names: list[str],
    what: str,
) -> int:
    """
    Resolve a name or one-based selection to a zero-based index.

    Parameters
    ----------
    key : int or str
        One-based number or unambiguous name.
    names : sequence
        Names available for lookup.
    what : str
        Item category used in selection diagnostics.

    Returns
    -------
    int
        Index into the supplied choices.

    Raises
    ------
    ValueError
        If the selector is invalid or does not identify one choice.
    """
    if isinstance(key, bool) or not isinstance(key, (int, str)):
        raise ValueError(f'expected {what} number or name')
    if isinstance(key, int) or key.isdecimal():
        number = int(key)
        require(1 <= number <= len(names), 'invalid ' + what + ' number')
        return number - 1
    hits = [
        i for i, name in enumerate(names) if name == key or name.endswith('.' + key)
    ]
    require(len(hits) == 1, 'expected one matching ' + what + '; use its number')
    return hits[0]


def show(
    session: ProofSession,
) -> None:
    """
    Print the active goal and available proof steps.

    Parameters
    ----------
    session : ProofSession
        Active proof workspace.
    """
    for g in session.goals():
        print(
            '>' if g['number'] == session.current else ' ',
            g['number'],
            'PROVED' if g['done'] else 'OPEN',
            g['name'],
            '·',
            g['goal'],
        )
    if session.complete:
        session.certificate()
        print('VERIFIED all obligations')


# !SECTION
