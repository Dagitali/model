"""Construct positive Horn proofs interactively and replay them independently."""

import argparse
import json
import sys
from copy import deepcopy
from pathlib import Path

from .certificates import checked, completion, horn_payload, pack
from .kernel import replay, require
from .logic import matches, render, substitute


def save_new(path, data):
    text = json.dumps(data, ensure_ascii=False, indent=2) + '\n'
    with Path(path).open('x', encoding='utf8') as stream:
        stream.write(text)


class ProofSession:
    """A fresh context for every source obligation. Public indices start at 1."""

    def __init__(self, path, *, source=None):
        path = Path(path)
        program = checked(
            path.read_text(encoding='utf8') if source is None else source, path
        )
        self._base = horn_payload(program)
        self._rules = program[2]
        self._claims = deepcopy(self._base['claims'])
        self.current = next(
            (i for i, c in enumerate(self._claims, 1) if not self._done(c)), 1
        )

    @property
    def lock(self):
        return self._base['lock']

    @property
    def _active(self):
        return self._claims[self.current - 1]

    def _rows(self, claim):
        return [*self._base['facts'], *claim['given'], *(s[2] for s in claim['steps'])]

    def _done(self, claim):
        return claim['goal'] in self._rows(claim)

    @property
    def complete(self):
        return all(map(self._done, self._claims))

    def goals(self):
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

    def focus(self, key):
        names = [c['name'] for c in self._claims]
        i = select(key, names, 'goal')
        self.current = i + 1

    def context(self):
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

    def _options(self):
        if self._done(self._active):
            return []
        rows = self._rows(self._active)
        ids = {a: i for i, a in enumerate(rows)}
        index = {}
        for atom in ids:
            index.setdefault(atom[0], []).append(atom)
        options = {}
        for rule in self._rules:
            for env, parents in matches(rule.body, index):
                result = substitute(rule.head, env)
                if result not in ids:
                    options.setdefault(
                        (rule.name, result),
                        [rule.name, [ids[p] for p in parents], result],
                    )
        return list(options.values())

    def choices(self):
        return [
            dict(
                number=i, rule=name, rows=[j + 1 for j in refs], conclusion=render(atom)
            )
            for i, (name, refs, atom) in enumerate(self._options(), 1)
        ]

    def _replay(self, steps, goal):
        claim = dict(self._active, steps=steps, goal=goal)
        pack(dict(self._base, claims=[claim]))

    def apply(self, key):
        options = self._options()
        i = select(key, [s[0] for s in options], 'application')
        step = options[i]
        steps = self._active['steps']
        self._replay(steps + [step], step[2])
        steps.append(step)
        return render(step[2])

    def hint(self):
        """Return the first step of a replayed completion without changing state."""
        c = self._active
        if self._done(c):
            return None
        tail = completion(self._rows(c), self._rules, c['goal'])
        if tail is None:
            return None
        self._replay(c['steps'] + tail, c['goal'])
        for option in self.choices():
            if (option['rule'], option['conclusion']) == (
                tail[0][0],
                render(tail[0][2]),
            ):
                return dict(option, remaining=len(tail))
        raise ValueError('replayed step unavailable')

    def undo(self):
        require(self._active['steps'], 'no step to undo')
        self._active['steps'].pop()

    def reset(self):
        self._active['steps'].clear()

    def certificate(self):
        require(self.complete, 'unfinished proof obligations')
        return pack(dict(self._base, claims=self._claims))

    def verify(self, doc):
        """Allow a different proof path but require exactly the source claims."""
        payload = deepcopy(replay(doc))
        for claim in payload['claims']:
            claim['steps'] = []
        require(
            payload == json.loads(json.dumps(self._base)),
            'certificate does not match source obligations',
        )

    def save(self, path):
        save_new(
            path,
            dict(
                format='MODEL-session/1',
                lock=self._base['lock'],
                focus=self.current,
                steps=[c['steps'] for c in self._claims],
            ),
        )

    @classmethod
    def resume(cls, path, snapshot):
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


def select(key, names, what):
    key = str(key)
    if key.isdecimal():
        number = int(key)
        require(1 <= number <= len(names), 'invalid ' + what + ' number')
        return number - 1
    hits = [
        i for i, name in enumerate(names) if name == key or name.endswith('.' + key)
    ]
    require(len(hits) == 1, 'expected one matching ' + what + '; use its number')
    return hits[0]


HELP = """:help [TOPIC]      list proof commands or explain one
goals              list obligations and their status
focus NAME|N       select an obligation
context            list available facts, assumptions and derived rows
choices            list applicable rules with premise rows and conclusions
apply RULE|N       derive one conclusion
hint               show a verified next step without applying it
next               apply just the suggested step
undo               remove the last step
reset              remove all steps of this goal
save PATH          save progress to a new file
export PATH        write a replayed certificate for all goals
quit               leave the session"""


def show(session):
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


def describe(o):
    return f'{o["number"]}. {o["rule"]} on rows {", ".join(map(str, o["rows"]))} → {o["conclusion"]}'


def execute(session, line):
    op, _, arg = line.strip().partition(' ')
    arg = arg.strip()
    if op in ('help', ':help'):
        from .repl_help import lookup

        print(lookup(arg, HELP) if arg else HELP)
        return
    if op in ('apply', 'focus', 'save', 'export'):
        require(arg, 'expected an argument for ' + op)
    else:
        require(not arg, 'unexpected argument')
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
                else 'No proof in positive Horn closure'
            )
        else:
            print(describe(option), '· verified path length', option['remaining'])
            if op == 'next':
                session.apply(option['number'])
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


def command(argv):
    parser = argparse.ArgumentParser(
        prog='model construct',
        description=__doc__,
        epilog=HELP,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument('file', type=Path)
    parser.add_argument('--resume', type=Path, metavar='SESSION')
    parser.add_argument(
        '--do',
        action='append',
        metavar='COMMAND',
        help='run a command in batch mode, repeatable',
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
                json.loads(args.check.read_text(encoding='utf8'))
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
                execute(session, line)
        else:
            print('Type :help for commands. Use context, choices or hint to begin.')
            while True:
                try:
                    line = input('proof> ').strip()
                    if line == 'quit':
                        break
                    if line:
                        execute(session, line)
                except (EOFError, KeyboardInterrupt):
                    break
                except (ValueError, OSError) as e:
                    print('Error:', e, file=sys.stderr)
        return 0 if session.complete else 1
    except (ValueError, OSError, RecursionError) as e:
        print('model construct:', e, file=sys.stderr)
        return 2
