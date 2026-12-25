"""
:mod:`modellang_core.repl` module.

Interactive MODEL ontology workspace with transactional edits.
"""

import argparse
import sys
from copy import deepcopy
from importlib import import_module
from pathlib import Path
from typing import Self

from . import discourse
from .construct import ProofSession, execute, show
from .conversation import answer, temporary
from .kernel import require
from .learning import Proposal, assumptions, diagnose, propose, supported
from .logic import Command, Program, Rule, close
from .repl_help import HELP, lookup
from .revision import Snapshot, conflict_report, without
from .syntax import compact, tree
from .validation import checked

# SECTION: CONSTANTS


SCRATCH = 'ontology: Scratch\nversion: 1\ndeclarations: implicit\n'
WITH_ARGUMENT = frozenset(
    ':fact :rule :ask :select :save :load :graph :impact :retract :approve :propose'.split(),
)
DESCRIBE = {':information', ':fuzzy', ':causal'}
EVALUATE = {':category', ':computer-science', ':astronomy', ':meteorology', ':geology'}


# !SECTION


# SECTION: FUNCTIONS (1 of 2)


def _choice[T](
    options: list[T],
    text: str,
    message: str,
) -> T:
    """
    Resolve a one-based choice without accepting negative indexes.

    Parameters
    ----------
    options : list
        Items in display order.
    text : str
        User's selection.
    message : str
        Diagnostic for an invalid selection.

    Returns
    -------
    T
        Selected item.
    """
    number = int(text) if text.isdecimal() else 0
    require(1 <= number <= len(options), message)
    return options[number - 1]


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
        self.history: list[
            tuple[str, Path | None, discourse.Context, set[tuple[str, str]] | None]
        ] = []
        self.context = discourse.Context()
        self.words: discourse.Vocabulary = {}
        self.pending: (
            tuple[str, discourse.Bindings, str, list[discourse.Referent]] | None
        ) = None
        self.clear_answer()
        self.path: Path | None = None
        self.source = SCRATCH
        self.block: list[str] | None = None
        self.proof: ProofSession | None = None
        self.snapshot = Snapshot.build(checked(self.source, None))
        self.watched: set[tuple[str, str]] = set()
        self.changes: list[str] = []
        self.conflict: str | None = None
        if path:
            self.load(path)

    def clear_answer(self: Self) -> None:
        """
        Forget the previous explanation and learning proposals.
        """
        self.explanation: str | None = None
        self.unresolved: tuple[str, str] | None = None
        self.proposals: list[Proposal] = []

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
        words = discourse.vocabulary(after.program)
        if undo:
            self.history.pop()
            self.context = context
        else:
            self.remember(reset)
            if fresh:
                self.context = discourse.Context()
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

    @property
    def _question(self: Self) -> tuple[str, str]:
        """
        Return the unresolved question for a learning operation.

        Returns
        -------
        tuple
            Question kind and expression.

        Raises
        ------
        ValueError
            If no question is pending.
        """
        if self.unresolved is None:
            raise ValueError('Ask a question with an UNKNOWN answer first.')
        return self.unresolved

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
        program, request = self.request(source, *self._question, self.path)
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
        kind, expression = self._question
        self.proposals = []
        program, request = self.request(self.source, kind, expression, self.path)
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
                expression + '? Try :propose FACT_OR_RULE.',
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
        proposal = _choice(
            self.proposals,
            arg,
            'Use :learn and select a listed number.',
        )
        source, detail = self.evaluate(proposal)
        focus = self.context.focus
        _, goal = self._question
        self.commit(source, self.path)
        self.context.focus = focus
        self.explanation = detail
        print('ASSUMED', proposal.statement)
        print('PROVED', goal, 'under the approved assumption')

    def sentence(
        self: Self,
        line: str,
        bindings: discourse.Bindings | None = None,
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
            op, arg, focus = discourse.resolve(line, self.context, self.words, bindings)
        except discourse.Clarify as question:
            self.pending = (line, bindings, question.slot, question.options)
            print(question)
            return
        if isinstance(arg, str) and op in ('prove', 'theorem', 'select'):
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
        from .cli import COMMAND_MODULES, run

        require('\n' not in line and '\r' not in line, 'enter one line at a time')
        stripped = line.strip()
        parts = stripped.split(maxsplit=1)
        op = parts[0] if parts else ''
        arg = parts[1] if len(parts) > 1 else ''
        if not self.proof and (
            op == ':help' or (self.block is None and stripped.casefold() == 'help')
        ):
            print(lookup(arg) if arg else HELP)
            return None
        if self.block is not None:
            if stripped == ':cancel':
                self.block = None
            elif stripped == ':end':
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
            return None
        line = stripped
        if not line or line.startswith('#'):
            return None
        if line == ':quit':
            return False
        if self.proof:
            if line in (':back', 'quit'):
                self.proof = None
            else:
                execute(self.proof, line)
            return None
        if op in DESCRIBE or op in EVALUATE:
            # Resolve only registered domain commands, keeping imports lazy.
            module = import_module(COMMAND_MODULES[op[1:]], __package__)
            program = self.snapshot.program
            terms = arg.split()
            print(
                module.describe(program, terms)
                if op in DESCRIBE
                else module.evaluate(terms, program),
            )
            return None
        if op == ':modal':
            import json

            from .modal_language import inspect_frame

            result = inspect_frame(self.snapshot.program, arg.split())
            print(json.dumps(result, ensure_ascii=False, indent=2))
            return None
        if op == ':infer':
            from .reasoning import command as infer_command

            infer_command(arg.split(), self)
            return None
        if op == ':biology':
            from .biology import describe

            terms = arg.split()
            require(len(terms) == 2, 'Use :help biology for commands.')
            print(describe(self.snapshot.program, *terms))
            return None
        if op in (':chemistry', ':physics'):
            terms = arg.split(maxsplit=1)
            if op == ':chemistry':
                from .chemistry import evaluate as chemistry_evaluate

                require(len(terms) == 2, 'Use :help chemistry for commands.')
                print(chemistry_evaluate(*terms))
            else:
                from .physics import evaluate as physics_evaluate

                require(terms, 'Use :help physics for commands.')
                symbols = getattr(self.snapshot.program[1], 'physics_symbols', None)
                print(
                    physics_evaluate(
                        terms[0],
                        terms[1] if len(terms) > 1 else '',
                        symbols,
                    ),
                )
            return None
        if op == ':si':
            import shlex

            from .si import evaluate

            args = shlex.split(arg)
            interval = '--interval' in args
            if interval:
                args.remove('--interval')
            require(args, 'Use :help si to list unit commands.')
            print(evaluate(args[0], args[1:], interval))
            return None
        if line == ':context':
            self.context.describe()
            return None
        if self.pending:
            if line == ':cancel':
                self.pending = None
                return None
            original, bindings, slot, options = self.pending
            selected = _choice(
                options,
                arg if op == ':choose' else line,
                'Choose a listed number or use :cancel.',
            )
            self.sentence(original, bindings | {slot: selected})
            return None
        if op == ':alias' and arg:
            new = deepcopy(self.context)
            new.alias(arg)
            self.remember()
            self.context = new
            self.clear_answer()
            self.context.describe()
            return None
        if line.casefold() in ('why?', 'why', ':why'):
            require(self.explanation, 'Ask a yes/no question first.')
            print(self.explanation)
            return None
        if not line.startswith(':') and line.endswith(('.', '?')):
            self.sentence(line)
            return None
        if not line.startswith(':'):
            op, arg = ':fact', line
        require(bool(arg) == (op in WITH_ARGUMENT), 'check arguments with :help')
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
            self.commit(SCRATCH, None, fresh=True, reset=True)
        elif op == ':load':
            self.load(arg)
        elif op == ':reload':
            if self.path is None:
                raise ValueError('no loaded file')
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
        return None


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
