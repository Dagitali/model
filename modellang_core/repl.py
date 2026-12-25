"""
:mod:`modellang_core.repl` module.

Interactive MODEL ontology workspace with transactional edits.
"""

import argparse
import sys
from copy import deepcopy
from pathlib import Path
from typing import Self

from .construct import ProofSession, execute, show
from .conversation import answer, temporary
from .discourse import Clarify, Context, resolve, vocabulary
from .kernel import require
from .learning import Proposal, assumptions, diagnose, propose, supported
from .logic import Command, Program, Rule, close
from .repl_help import HELP, lookup
from .revision import Snapshot, conflict_report, without
from .syntax import compact, tree
from .validation import checked

# SECTION: FUNCTIONS (1 of 2)


def merge(
    source: str,
    fragment: str,
) -> str:
    """
    Merge new statements into native sections while retaining indentation.

    Parameters
    ----------
    source : str
        Source text to interpret.
    fragment : str
        New declarations to merge into the source.

    Returns
    -------
    str
        Updated ontology text with existing indentation preserved.
    """
    entries = list(tree(fragment).mapping())
    require(entries, 'empty edit')
    rows = source.splitlines()
    lines = fragment.splitlines()
    for i, (key, value, node) in enumerate(entries):
        require(
            not value and key not in ('ontology', 'version', 'namespace'),
            'use :replace for headers',
        )
        end = entries[i + 1][2].line - 1 if i + 1 < len(entries) else len(lines)
        body = lines[node.line : end]
        match = next(
            (
                j
                for j, line in enumerate(rows)
                if line.split('#')[0].strip() == key + ':' and not line.startswith(' ')
            ),
            None,
        )
        if match is None:
            rows.extend([key + ':', *body])
        else:
            pos = next(
                (
                    j
                    for j in range(match + 1, len(rows))
                    if rows[j].strip() and not rows[j].startswith((' ', '#'))
                ),
                len(rows),
            )
            rows[pos:pos] = body
    return '\n'.join(rows) + '\n'


# !SECTION


# SECTION: CLASSES


class Repl:
    """Interactive ontology session with checked edits and undo history."""

    def __init__(
        self: Self,
        path: str | Path | None = None,
    ) -> None:
        """
        Start a scratch session or open an ontology.

        Parameters
        ----------
        path : str or Path, optional
            File to load on startup.

        Raises
        ------
        ValueError
            If the initial ontology is invalid.
        """
        self.history = []
        self.context = Context()
        self.words = {}
        self.pending = None
        self.clear_answer()
        self.path = None
        self.source = 'ontology: Scratch\nversion: 1\ndeclarations: implicit\n'
        self.block = None
        self.proof = None
        self.snapshot = Snapshot.build(checked(self.source, None))
        self.watched = set()
        self.changes = []
        self.conflict = None
        if path:
            self.load(path)

    def clear_answer(self: Self) -> None:
        """
        Forget the previous explanation and learning proposals.
        """
        self.explanation = None
        self.unresolved = None
        self.proposals = []

    def load(
        self: Self,
        path: str | Path,
        *,
        reset: bool = True,
    ) -> None:
        """
        Read and validate a file before replacing session state.

        Parameters
        ----------
        path : str or Path
            File to open.
        reset : bool, optional
            Clear watched claims on success.

        Raises
        ------
        ValueError
            If validation fails.
        """
        p = Path(path).expanduser().resolve()
        self.commit(p.read_text(encoding='utf8'), p, fresh=True, reset=reset)

    def remember(
        self: Self,
        reset: bool = False,
    ) -> None:
        """
        Save the current document and context for undo.

        Parameters
        ----------
        reset : bool, optional
            Include the set of watched claims.
        """
        self.history.append(
            (
                self.source,
                self.path,
                deepcopy(self.context),
                self.watched.copy() if reset else None,
            ),
        )

    def inspect(
        self: Self,
        text: str,
        path: Path | None,
        watched: set[tuple[str, str]],
    ) -> Snapshot:
        """
        Check a prospective edit and re-evaluate watched claims.

        Parameters
        ----------
        text : str
            Proposed source.
        path : Path, optional
            Location used for imports and diagnostics.
        watched : set
            Question kinds and expressions to recheck.

        Returns
        -------
        Snapshot
            Snapshot of the proposed knowledge state.

        Raises
        ------
        ValueError
            If validation fails.
        """
        try:
            program = checked(text, path)
            snapshot = Snapshot.build(program)
        except ValueError as error:
            if any(
                word in str(error).lower()
                for word in (
                    'contradiction',
                    'inconsistent premises',
                    'cardinality',
                    'incompatible values',
                )
            ):
                self.conflict = conflict_report(text, path, error, self.source)
                raise ValueError(self.conflict) from error
            raise
        for kind, arg in sorted(watched):
            try:
                candidate, request = self.request(text, kind, arg, path)
                status, _ = answer(candidate, request)
            except (ValueError, OSError):
                status = 'UNAVAILABLE'
            snapshot.claims['Question · ' + arg] = status
        return snapshot

    def commit(
        self: Self,
        text: str,
        path: Path | None,
        *,
        fresh: bool = False,
        reset: bool = False,
        number: str | None = None,
        undo: bool = False,
    ) -> None:
        """
        Validate an edit before updating the active document.

        Parameters
        ----------
        text : str
            Replacement source.
        path : Path, optional
            Location used for imports and diagnostics.
        fresh : bool, optional
            Start a new discourse context.
        reset : bool, optional
            Clear watched claims.
        number : str, optional
            Retracted assumption number.
        undo : bool, optional
            Restore the saved context instead of adding history.

        Raises
        ------
        ValueError
            If the replacement is invalid.
        """
        watched = set() if reset else self.watched
        if undo:
            _, _, context, previous = self.history[-1]
            if previous is not None:
                watched = previous
        after = self.inspect(text, path, watched)
        changes = self.snapshot.report(after, number)
        words = vocabulary(after.program)
        if undo:
            self.history.pop()
            self.context = context
        else:
            self.remember(reset)
            if fresh:
                self.context = Context()
            self.context.focus = ()
        self.clear_answer()
        self.source, self.path = text, path
        self.words = words
        self.watched = watched
        self.snapshot = after
        self.changes = changes
        self.conflict = None
        if number:
            print('RETRACTED assumption', number)
            print('\n'.join(changes) or 'No conclusions changed.')
        elif not reset:
            for row in changes:
                if ' → ' in row and not row.startswith(
                    ('ADDED', 'NO LONGER DERIVED', 'NEW '),
                ):
                    print(row)

    def revise(
        self: Self,
        number: str,
        preview: bool,
    ) -> None:
        """
        Preview or apply an assumption retraction.

        Parameters
        ----------
        number : str
            One-based assumption number as text.
        preview : bool
            Show the impact without changing the document.

        Raises
        ------
        ValueError
            If the proposed retraction is invalid.
        """
        text = without(self.source, number)
        if preview:
            trial = self.inspect(text, self.path, self.watched)
            print('Preview without assumption', number)
            print(
                '\n'.join(self.snapshot.report(trial, number))
                or 'No conclusions changed.',
            )
        else:
            self.commit(text, self.path, number=number)

    def beliefs(self: Self) -> None:
        """
        Print the current facts and tracked claims.
        """
        for atom, (label, parents) in sorted(self.snapshot.ground.items()):
            print('DERIVED' if parents else 'GIVEN', compact(atom), '·', label)
        for claim, status in sorted(self.snapshot.claims.items()):
            print(status, claim)
        if not self.snapshot.claims and not self.snapshot.ground:
            print('No facts or tracked claims.')

    @staticmethod
    def request(
        source: str,
        kind: str,
        arg: str,
        path: Path | None,
    ) -> tuple[Program, Command]:
        """
        Bind a temporary question against a validated program.

        Parameters
        ----------
        source : str
            Current ontology contents.
        kind : str
            Question operation such as prove or select.
        arg : str
            Expression to bind.
        path : Path, optional
            Base location for resolving imports.

        Returns
        -------
        tuple
            Checked program and its bound command.

        Raises
        ------
        ValueError
            If the temporary request cannot be resolved.
        """
        text = merge(source, temporary(source, kind, arg))
        program = checked(text, path)
        commands = program[3]
        lookup = 'select' if kind == 'theorem' else kind
        items = [c for c in commands if c[0] == lookup]
        require(items, 'unsupported temporary request')
        request = items[-1]
        if kind == 'theorem' and request[0] == 'select':
            # Resolve both predicates using the loaded ontology's query binder.
            # No result rows are consulted for the universal claim.
            _, (premise, goal) = request[1]
            request = ('theorem', Rule('repl_universal', (premise,), goal))
        return program, request

    def question(
        self: Self,
        kind: str,
        arg: str,
        *,
        english: bool = False,
    ) -> None:
        """
        Answer a question using a temporary command.

        Parameters
        ----------
        kind : str
            Question operation.
        arg : str
            Expression to resolve.
        english : bool, optional
            Use controlled English presentation.

        Raises
        ------
        ValueError
            If the command cannot be bound.
        """
        from .cli import execute_commands
        from .prover import Prover

        self.clear_answer()
        program, request = self.request(self.source, kind, arg, self.path)
        _, facts, rules, _ = program
        if request[0] != 'select':
            status, self.explanation = answer(program, request)
            self.watched.add((kind, arg))
            self.snapshot.claims['Question · ' + arg] = status
            evidence = [
                line.split(' · ')[0]
                for line in self.explanation.splitlines()
                if line.startswith('ASSUMPTION ')
            ]
            print(status, arg + (' [' + ', '.join(evidence) + ']' if evidence else ''))
            if status == 'UNKNOWN':
                self.unresolved = (kind, arg)
                if supported(facts):
                    print('Use :learn to investigate missing premises.')
            if not english:
                print(self.explanation)
            return
        prover = (
            Prover(facts, rules) if 'formulas' in getattr(facts, 'schema', {}) else None
        )
        base, index = close(facts, rules)
        execute_commands(facts, rules, [request], base, index, prover)

    def evaluate(
        self: Self,
        proposal: Proposal,
    ) -> tuple[str, str]:
        """
        Try a learning proposal on a copy of the source.

        Parameters
        ----------
        proposal : Proposal
            Suggested assumption to test.

        Returns
        -------
        tuple[str,str]
            Proposed source and explanation.

        Raises
        ------
        ValueError
            If the proposal fails to establish the claim.
        """
        source = merge(self.source, proposal.fragment(self.source))
        checked(source, self.path)
        program, request = self.request(source, *self.unresolved, self.path)
        status, detail = answer(program, request)
        require(status == 'PROVED', 'The proposed change no longer proves this claim.')
        return source, detail

    def learn(
        self: Self,
        custom: str | None = None,
    ) -> None:
        """
        List trial assumptions for the last unknown claim.

        Parameters
        ----------
        custom : str, optional
            Candidate fact or rule supplied by the user.

        Raises
        ------
        ValueError
            If no pending claim exists or a supplied trial fails.
        """
        require(self.unresolved, 'Ask a question with an UNKNOWN answer first.')
        self.proposals = []
        program, request = self.request(self.source, *self.unresolved, self.path)
        for proposal in propose(program, request, custom):
            try:
                self.evaluate(proposal)
            except ValueError:
                if custom is not None:
                    raise
                continue
            self.proposals.append(proposal)
            print(f'{len(self.proposals)}. {proposal.reason}')
            print('   Proposed assumption ·', proposal.statement)
            if len(self.proposals) >= 5:
                break
        if self.proposals:
            print(
                'Each proposal suffices in a trial proof. Is one true in your domain? Use :approve N or :reject.',
            )
        else:
            print(diagnose(program, request))
            print(
                'No single supported change found. Which independent fact or rule establishes',
                self.unresolved[1] + '? Try :propose FACT_OR_RULE.',
            )

    def approve(
        self: Self,
        arg: str,
    ) -> None:
        """
        Apply a selected assumption after rechecking it.

        Parameters
        ----------
        arg : str
            One-based proposal number as text.

        Raises
        ------
        ValueError
            If the proposal is unavailable or fails validation.
        """
        require(
            arg.isdecimal() and 1 <= int(arg) <= len(self.proposals),
            'Use :learn and select a listed number.',
        )
        proposal = self.proposals[int(arg) - 1]
        source, detail = self.evaluate(proposal)
        focus = self.context.focus
        _, goal = self.unresolved
        self.commit(source, self.path)
        self.context.focus = focus
        self.explanation = detail
        print('ASSUMED', proposal.statement)
        print('PROVED', goal, 'under the approved assumption')

    def sentence(
        self: Self,
        line: str,
        bindings: dict[str, str] | None = None,
    ) -> None:
        """
        Resolve and process one controlled sentence.

        Parameters
        ----------
        line : str
            Sentence to interpret.
        bindings : dict, optional
            Clarified references keyed by slot.

        Raises
        ------
        ValueError
            If interpretation or validation fails.
        """
        self.clear_answer()
        bindings = bindings or {}
        self.pending = None
        try:
            op, arg, focus = resolve(line, self.context, self.words, bindings)
        except Clarify as question:
            self.pending = (line, bindings, question.slot, question.options)
            print(question)
            return
        if op in ('prove', 'theorem', 'select'):
            self.question(op, arg, english=True)
            self.context.focus = focus
            return
        if op == 'rule':
            index = 1
            while f'english_{index}' in self.source:
                index += 1
            fragment = f'rules:\n  english_{index}: {arg}'
        elif op == 'pair':
            fragment = 'facts:\n  - ' + '\n  - '.join(arg)
            arg = ' ∧ '.join(arg)
        else:
            fragment = f'facts:\n  - {arg}'
        self.commit(merge(self.source, fragment), self.path)
        self.context.focus = focus
        print('Accepted', arg)

    def feed(
        self: Self,
        line: str,
    ) -> bool | None:
        """
        Process one line of interactive input.

        Parameters
        ----------
        line : str
            Command, sentence or block fragment.

        Returns
        -------
        bool or None
            False requests exit. Other commands normally return None.

        Raises
        ------
        ValueError
            If the input is invalid.
        """
        from .cli import run

        require('\n' not in line and '\r' not in line, 'enter one line at a time')
        command = line.strip().split(maxsplit=1)
        if (
            not self.proof
            and command
            and (
                command[0] == ':help'
                or (self.block is None and line.strip().casefold() == 'help')
            )
        ):
            print(lookup(command[1]) if len(command) > 1 else HELP)
            return
        if self.block is not None:
            if line.strip() == ':cancel':
                self.block = None
            elif line.strip() == ':end':
                lines, self.block = self.block, None
                chunk = '\n'.join(lines[1:]) + '\n'
                self.commit(
                    merge(self.source, chunk) if lines[0] == ':begin' else chunk,
                    self.path,
                    fresh=lines[0] == ':replace',
                )
                print('Accepted')
            else:
                self.block.append(line)
            return
        line = line.strip()
        if not line or line.startswith('#'):
            return
        if line == ':quit':
            return False
        if self.proof:
            if line in (':back', 'quit'):
                self.proof = None
            else:
                execute(self.proof, line)
            return
        if line.split(maxsplit=1)[0] == ':modal':
            import json

            from .modal_language import inspect_frame

            result = inspect_frame(self.snapshot.program, line.split()[1:])
            print(json.dumps(result, ensure_ascii=False, indent=2))
            return
        if line.split(maxsplit=1)[0] == ':infer':
            from .reasoning import command as infer_command

            infer_command(line.split()[1:], self)
            return
        if line.split(maxsplit=1)[0] == ':information':
            from .information import describe

            print(describe(self.snapshot.program, line.split()[1:]))
            return
        if line.split(maxsplit=1)[0] == ':fuzzy':
            from .fuzzy import describe

            print(describe(self.snapshot.program, line.split()[1:]))
            return
        if line.split(maxsplit=1)[0] == ':causal':
            from .causal import describe

            print(describe(self.snapshot.program, line.split()[1:]))
            return
        if line.split(maxsplit=1)[0] == ':category':
            from .category import evaluate

            print(evaluate(line.split()[1:], self.snapshot.program))
            return
        if line.split(maxsplit=1)[0] == ':computer-science':
            from .computer_science import evaluate

            print(evaluate(line.split()[1:], self.snapshot.program))
            return
        if line.split(maxsplit=1)[0] == ':astronomy':
            from .astronomy import evaluate

            print(evaluate(line.split()[1:], self.snapshot.program))
            return
        if line.split(maxsplit=1)[0] == ':meteorology':
            from .meteorology import evaluate

            print(evaluate(line.split()[1:], self.snapshot.program))
            return
        if line.split(maxsplit=1)[0] == ':geology':
            from .geology import evaluate

            print(evaluate(line.split()[1:], self.snapshot.program))
            return
        if line.split(maxsplit=1)[0] == ':biology':
            from .biology import describe

            args = line.split()
            require(len(args) == 3, 'Use :help biology for commands.')
            print(describe(self.snapshot.program, args[1], args[2]))
            return
        if line.split(maxsplit=1)[0] == ':chemistry':
            from .chemistry import evaluate as chemistry_evaluate

            args = line.split(maxsplit=2)
            require(len(args) == 3, 'Use :help chemistry for commands.')
            print(chemistry_evaluate(args[1], args[2]))
            return
        if line.split(maxsplit=1)[0] == ':physics':
            from .physics import evaluate as physics_evaluate

            args = line.split(maxsplit=2)
            require(len(args) > 1, 'Use :help physics for commands.')
            symbols = getattr(self.snapshot.program[1], 'physics_symbols', None)
            print(physics_evaluate(args[1], args[2] if len(args) > 2 else '', symbols))
            return
        if line.split(maxsplit=1)[0] == ':si':
            import shlex

            from .si import evaluate

            args = shlex.split(line)[1:]
            interval = '--interval' in args
            if interval:
                args.remove('--interval')
            require(args, 'Use :help si to list unit commands.')
            print(evaluate(args[0], args[1:], interval))
            return
        if line == ':context':
            self.context.describe()
            return
        if self.pending:
            if line == ':cancel':
                self.pending = None
                return
            original, bindings, slot, options = self.pending
            n = line.removeprefix(':choose ').strip()
            require(
                n.isdecimal() and 1 <= int(n) <= len(options),
                'Choose a listed number or use :cancel.',
            )
            self.sentence(original, bindings | {slot: options[int(n) - 1]})
            return
        if line.startswith(':alias '):
            new = deepcopy(self.context)
            new.alias(line[7:].strip())
            self.remember()
            self.context = new
            self.clear_answer()
            self.context.describe()
            return
        if line.casefold() in ('why?', 'why', ':why'):
            require(self.explanation, 'Ask a yes/no question first.')
            print(self.explanation)
            return
        if not line.startswith(':') and line.endswith(('.', '?')):
            self.sentence(line)
            return
        if not line.startswith(':'):
            line = ':fact ' + line
        op, _, arg = line.partition(' ')
        arg = arg.strip()
        require(
            bool(arg)
            == (
                op
                in (
                    ':fact',
                    ':rule',
                    ':ask',
                    ':select',
                    ':save',
                    ':load',
                    ':graph',
                    ':impact',
                    ':retract',
                    ':approve',
                    ':propose',
                )
            ),
            'check arguments with :help',
        )
        if op in (':impact', ':retract'):
            self.revise(arg, op == ':impact')
        elif op == ':beliefs':
            self.beliefs()
        elif op == ':changes':
            print('\n'.join(self.changes) or 'No conclusions changed.')
        elif op == ':conflicts':
            print(self.conflict or 'No rejected contradiction on record.')
        elif op == ':propose':
            self.learn(arg)
        elif op == ':learn':
            self.learn()
        elif op == ':approve':
            self.approve(arg)
        elif op == ':reject':
            require(self.proposals, 'No pending proposals.')
            self.proposals = []
            print('No change made.')
        elif op == ':assumptions':
            print(
                '\n'.join(
                    f'ASSUMPTION {n} · {body}'
                    for _, n, body in assumptions(self.source)
                )
                or 'No approved learning assumptions.',
            )
        elif op in (':begin', ':replace'):
            self.block = [op]
        elif op == ':new':
            self.commit(
                'ontology: Scratch\nversion: 1\ndeclarations: implicit\n',
                None,
                fresh=True,
                reset=True,
            )
        elif op == ':load':
            self.load(arg)
        elif op == ':reload':
            require(self.path, 'no loaded file')
            self.load(self.path, reset=False)
        elif op == ':show':
            print(self.source, end='' if self.source.endswith('\n') else '\n')
        elif op == ':undo':
            require(self.history, 'nothing to undo')
            self.commit(*self.history[-1][:2], undo=True)
        elif op in (':rule', ':fact'):
            fragment = ('rules:\n  ' if op == ':rule' else 'facts:\n  - ') + arg
            self.commit(merge(self.source, fragment), self.path)
            print('Accepted')
        elif op in (':ask', ':select'):
            self.question('prove' if op == ':ask' else 'select', arg)
        elif op in (':check', ':run', ':prove'):
            run(
                self.source,
                self.path,
                check_only=op == ':check',
                prove_only=op == ':prove',
            )
        elif op == ':proof':
            self.proof = ProofSession(
                self.path or Path.cwd() / 'Scratch.model',
                source=self.source,
            )
            show(self.proof)
            print('Use :help for proof commands or :back to leave proof mode.')
        elif op in (':save', ':graph'):
            dest = Path(arg).expanduser().absolute()
            if op == ':graph':
                from .explorer import explore, explorer_html

                require(dest.suffix == '.html', 'expected .html output')
                text = explorer_html(
                    explore(
                        self.path or Path.cwd() / 'Scratch.model',
                        source=self.source,
                    ),
                )
            else:
                require(dest.suffix == '.model', 'expected .model output')
                checked(self.source, dest)
                text = self.source
            with dest.open('x', encoding='utf8') as f:
                f.write(text)
            print('Saved', dest)
        else:
            raise ValueError('unknown command, use :help')


# !SECTION


# SECTION: FUNCTIONS (2 of 2)


def command(
    argv: list[str],
) -> int:
    """
    Run the interactive command.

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
        prog='model repl',
        description='Interactive MODEL ontology workspace with transactional edits.',
        epilog=HELP,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument('file', nargs='?', type=Path)
    args = parser.parse_args(argv)
    try:
        session = Repl(args.file)
    except (OSError, ValueError, RecursionError) as exc:
        print(exc, file=sys.stderr)
        return 2
    interactive = sys.stdin.isatty()
    if interactive:
        try:
            import readline  # noqa: F401
        except ImportError:
            pass
        print(
            'MODEL · Try “Every square is a rectangle.” · :help for commands · :quit to exit',
        )
    failed = False
    while True:
        try:
            prompt = (
                '... '
                if session.block is not None
                else 'proof> '
                if session.proof
                else 'model> '
            )
            if session.feed(input(prompt if interactive else '')) is False:
                break
        except EOFError:
            if session.pending:
                print('Unresolved clarification discarded', file=sys.stderr)
                return 2
            if session.block is not None:
                print('Unfinished block discarded', file=sys.stderr)
                return 2
            break
        except KeyboardInterrupt:
            session.pending = None
            session.block = None
            print()
        except (ValueError, OSError, RecursionError) as exc:
            failed = True
            print('Error:', exc, file=sys.stderr)
    return 2 if failed and not interactive else 0


# !SECTION
