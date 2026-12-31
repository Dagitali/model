"""
:mod:`modellang_core.cli.main` module.

Dispatch MODEL commands for compilation, inference, and proof checking.

Notes
-----
Running ``model`` without arguments opens the interactive workspace.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from collections.abc import Callable
from dataclasses import asdict
from functools import partial
from importlib import import_module
from pathlib import Path
from types import ModuleType

from ..diagnostics import error, lint
from ..execution import execute_commands as execute_commands
from ..execution import run as run
from ..language.syntax import (
    CURRENT_HEADERS,
    document_level,
    dump_ir,
    parse,
    serialize,
    source_header,
)
from ..lexical import HORN_TERM, ID
from ..logic.horn import Atom
from ..rendering import ADJECTIVES, RELATIONAL_VERBS, complement
from ..version import runtime_version

# SECTION: CONSTANTS


FILE_HELP = {
    'encode': (
        'FILE [--lang en|es] [--name NAME] [--table] [--vocab FILE] [--legacy | --semantic | --concepts | --advanced]',
        'Compile controlled text into MODEL.',
    ),
    'decode': (
        'FILE [--lang en|es] [--concepts | --advanced]',
        'Render an ontology as controlled text.',
    ),
    'format': ('FILE [--table]', 'Print canonical MODEL source.'),
    'ir': ('FILE', 'Inspect the intermediate representation.'),
    'translate': (
        'FILE --to en|es [--lang en|es] [--vocab FILE] [--semantic]',
        'Translate controlled sentences.',
    ),
    'suggest': (
        'FILE --adapter PATH [--lang en|es] [--vocab FILE] [--semantic]',
        'Review proposals from a trusted local adapter.',
    ),
    'import': ('FILE [--format FORMAT]', 'Read a supported RDF graph.'),
    'export': (
        'FILE [--format FORMAT] [--project]',
        'Export a graph or Lean source. For a partial RDF graph, use --project.',
    ),
    'diff': ('FILE OTHER', 'Compare two ontologies within the RDF graph profile.'),
    'graph': (
        'FILE [--project]',
        'Print an HTML view of the RDF graph. Use --project to allow omissions.',
    ),
    'compile': ('FILE', 'Write an intermediate representation and module lock.'),
    'roundtrip': ('FILE', 'Check a language round trip.'),
    'reason': ('FILE', 'Explain class membership consequences.'),
    'normalize': ('FILE [--lang en|es] [--vocab FILE]', 'Normalize controlled text.'),
    'compare': (
        'FILE OTHER [--lang en|es] [--to en|es] [--vocab FILE]',
        'Compare controlled texts.',
    ),
    'review': (
        'FILE --accept 1,2 [--vocab FILE]',
        'Accept numbered translation proposals.',
    ),
}
HELP_TOPICS = {
    'lsp': 'usage: model lsp\nStart the MODEL language server on standard input and output.',
    'prove': 'usage: model prove FILE [--certificate]\nCheck proof obligations. Add --certificate for signed Horn proofs or supported formula deductions.',
    'run': "usage: model run FILE\nExecute the ontology's queries, evaluations, and proofs.",
    'check': 'usage: model check FILE\nValidate syntax and premises without requiring every goal to hold.',
    'lint': 'usage: model lint FILE [--json]\nReport problems and warnings in a source file.',
    'verify': (
        'usage: model verify PROOF [--against SOURCE]\n'
        '       model verify LOCK --against SOURCE\n'
        'Replay a Horn or deduction certificate or compare a module lock with its source.\n'
        'For proofs, --against requires the regenerated payload, including the proof steps.\n'
        'Use model construct SOURCE --check PROOF to check an alternative Horn derivation.'
    ),
    'explain': (
        'usage: model explain FILE [--level beginner|formal] [--format text|latex] [--max-rows N]\n'
        'Show Horn proof steps or explain propositional arguments and counterexamples.\n'
        'LaTeX is available only for Horn proofs. --max-rows applies only to propositional arguments.\n'
        'A completed explanation exits with status 0, even for an INVALID argument.'
    ),
}
ACTIONS = [name for name in HELP_TOPICS if name != 'lsp'] + list(FILE_HELP)
HELP_TOPICS.update(
    {
        name: f'usage: model {name} {args}\n{detail}'
        for name, (args, detail) in FILE_HELP.items()
    },
)

# Only import registered modules. Most handlers consume the command name here.
COMMAND_MODULES = {
    'repl': '..interactive.repl',
    'si': '..science.si',
    'physics': '..science.physics',
    'chemistry': '..science.chemistry',
    'biology': '..science.biology',
    'geology': '..science.geology',
    'meteorology': '..science.meteorology',
    'astronomy': '..science.astronomy',
    'computer-science': '..tech.computer_science',
    'category': '..math.category',
    'causal': '..math.causal',
    'fuzzy': '..logic.fuzzy',
    'information': '..math.information',
    'infer': '..reasoning.execution',
    'truth-table': '..logic.truth_tables',
    'sdk': '..protocol',
    'self-test': '.selftest',
    'construct': '..interactive.construct',
    'explore': '..interactive.explorer',
    'analogy': '.analogy',
    'document': '.documents',
    'lean': '..interop.lean',
    'search': '.search',
    'discover': '..discovery_cli',
    'conjecture': '..discovery_cli',
    'refute': '..discovery_cli',
    'probability': '..natural_language.probability',
    'modal': '..natural_language.modal',
    'understand': '..natural_language.passages',
    'equivalent': '..natural_language.passages',
    'db': '.database',
}
SUBCOMMANDS = [*COMMAND_MODULES, 'dictionary']


# !SECTION


# SECTION: FUNCTIONS


def command_module(
    action: str,
) -> ModuleType:
    """
    Resolve a registered CLI or shell command from the package root.

    Parameters
    ----------
    action : str
        Command name without the shell's leading colon.

    Returns
    -------
    ModuleType
        Lazily imported implementation of the registered command.
    """
    return import_module(COMMAND_MODULES[action], __package__)


def decode(
    source: str,
    path: Path | None = None,
) -> str:
    """
    Render the simple controlled English subset.

    Parameters
    ----------
    source : str
        MODEL ontology text including its language header.
    path : Path, optional
        Location of the source for resolving imports.

    Returns
    -------
    str
        Statements and questions in English.

    Raises
    ------
    ValueError
        If the program exceeds the supported subset.
    """
    _, facts, rules, commands = parse(source, path)

    if hasattr(facts, 'module'):
        raise ValueError('typed schemas exceed the controlled English subset')

    def phrase(
        atom: Atom,
    ) -> str:
        """
        Render an atomic predicate as an English verb phrase.

        Parameters
        ----------
        atom : tuple
            Predicate, subject, and object of the assertion.

        Returns
        -------
        str
            Text suitable for inclusion in a sentence.
        """
        p, x, y = atom
        if p == 'isa' and y.lower() in ADJECTIVES:
            return f'is {y}'
        if p in RELATIONAL_VERBS:
            return f'{p} {y}'
        return f'is {complement(y)}' if p == 'isa' else f'has {p} {y}'

    lines = [f'{a[1]} {phrase(a)}.' for a in facts]
    for r in rules:
        p, x, y = r.body[0]
        if (
            len(r.body) != 1
            or p != 'isa'
            or not x.startswith('?')
            or r.head[1] != x
            or r.head[2].startswith('?')
        ):
            raise ValueError(f'{r.name} exceeds the English subset')
        lines.append(f'Every {y} {phrase(r.head)}.')
    for command in commands:
        if command[0] != 'prove':
            raise ValueError('only ground questions have English translations')
        a = command[1]
        p, x, y = a
        if p in RELATIONAL_VERBS:
            lines.append(f'Does {x} {RELATIONAL_VERBS[p]} {y}?')
            continue
        lines.append(
            f'Is {x} {phrase(a)[3:]}?' if p == 'isa' else f'Does {x} have {p} {y}?',
        )
    return '\n'.join(lines)


def dictionary_command(
    argv: list[str],
) -> int:
    """
    Search bundled or locked project terms and locate definitions.

    Parameters
    ----------
    argv : list of str
        Arguments after the dictionary command.

    Returns
    -------
    int
        Zero for a completed lookup or two for a diagnostic.
    """
    from ..ontology.standard_library import search

    parser = argparse.ArgumentParser(
        prog='model dictionary',
        description='Search bundled or locked project dictionaries without inference.',
    )
    parser.add_argument(
        'query',
        nargs='?',
        default='',
        help='name, phrase, or qualified ID',
    )
    parser.add_argument('--project', type=Path, help='search a locked project offline')
    parser.add_argument('--module', help='restrict to one std.NAME or pkg.NAME import')
    parser.add_argument('--define', action='store_true', help='require one exact match')
    parser.add_argument('--json', action='store_true', help='print a JSON array')
    args = parser.parse_args(argv)
    try:
        if args.project is None:
            matches = search(args.query, module=args.module, define=args.define)
        else:
            from ..distribution.packages import installed

            project = installed(args.project.resolve())
            matches = project.dictionary(args.query, args.module, args.define)
    except (ValueError, OSError) as exc:
        print(exc, file=sys.stderr)
        return 2
    if args.json:
        print(
            json.dumps(
                [asdict(term) | {'name': term.name} for term in matches],
                ensure_ascii=False,
            ),
        )
    else:
        for term in matches:
            print(term.describe() if args.define else term.summary())
    return 0


def encode(
    source: str,
    name: str,
) -> str:
    """
    Compile simple English facts, rules, and questions.

    Parameters
    ----------
    source : str
        One supported sentence per line.
    name : str
        Identifier for the legacy ontology.

    Returns
    -------
    str
        Period-terminated legacy source.

    Raises
    ------
    ValueError
        If a sentence or the ontology name is unsupported.
    """
    if not re.fullmatch(ID, name):
        raise ValueError('invalid ontology name')
    from ..natural_language.passages import ADJECTIVE, THIRD_PERSON, concept

    lines = [f'ontology {name}.', 'version: 1']
    for n, raw in enumerate(source.splitlines(), 1):
        s = ' '.join(raw.split())
        if not s:
            continue
        if m := re.fullmatch(rf'Every ({ID}) is (?:a|an) ({ID})\.', s):
            a, b = m.groups()
            out = f'rule english_{n}: if ?x is a {a} then ?x is a {b}.'
        elif m := re.fullmatch(rf'Every ({ID}) has ({ID}) ({HORN_TERM})\.', s):
            a, p, y = m.groups()
            out = f'rule english_{n}: if ?x is a {a} then ?x has {p} {y}.'
        elif m := re.fullmatch(rf'Is ({HORN_TERM}) (?:a|an) ({ID})\?', s):
            out = f'prove {m[1]} is a {m[2]}.'
        elif m := re.fullmatch(rf'Does ({HORN_TERM}) have ({ID}) ({HORN_TERM})\?', s):
            out = f'prove {m[1]} has {m[2]} {m[3]}.'
        elif re.fullmatch(
            rf'{HORN_TERM} (?:is (?:a|an) {ID}|has {ID} {HORN_TERM})\.',
            s,
        ):
            out = s.replace(' is an ', ' is a ')
        elif m := re.fullmatch(rf'All ({ID}) are ({ID})\.', s):
            a, b = (concept(word, True) for word in m.groups())
            if m[1].islower():
                a = a.lower()
            if m[2].islower():
                b = b.lower()
            out = f'rule english_{n}: if ?x is a {a} then ?x is a {b}.'
        elif m := re.fullmatch(rf'Every ({ID}) is ({ADJECTIVE})\.', s, re.I):
            out = f'rule english_{n}: if ?x is a {m[1]} then ?x is a {m[2]}.'
        elif m := re.fullmatch(rf'Is ({ID}) ({ADJECTIVE})\?', s, re.I):
            out = f'prove {m[1]} is a {m[2]}.'
        elif m := re.fullmatch(rf'({ID}) is ({ADJECTIVE})\.', s, re.I):
            out = f'{m[1]} is a {m[2]}.'
        elif (m := re.fullmatch(rf'({ID}) ({ID}) ({ID})\.', s)) and m[
            2
        ] in RELATIONAL_VERBS:
            out = f'{m[1]} has {m[2]} {m[3]}.'
        elif (m := re.fullmatch(rf'Does ({ID}) ({ID}) ({ID})\?', s)) and m[
            2
        ] in THIRD_PERSON:
            out = f'prove {m[1]} has {THIRD_PERSON[m[2]]} {m[3]}.'
        else:
            raise ValueError(f'line {n}: unsupported English sentence')
        if '?' in s.rstrip('?'):
            raise ValueError(f'line {n}: variables are not English names')
        lines.append(out)
    result = '\n'.join(lines)
    parse(result)
    return result


def main(
    argv: list[str] | None = None,
) -> int:
    """
    Dispatch MODEL commands and report diagnostics.

    Parameters
    ----------
    argv : list of str, optional
        Command arguments. Defaults to the process arguments.

    Returns
    -------
    int
        Process exit status for the selected command.

    Raises
    ------
    ValueError
        Handled internally when the requested format is unknown.
    """
    from ..distribution.packages import COMMANDS

    argv = list(sys.argv[1:] if argv is None else argv)
    if not argv:
        argv = ['repl']
    if argv[0] == 'help':
        print(
            "model: unknown command 'help'. Try 'model --help' or 'model COMMAND --help'.",
            file=sys.stderr,
        )
        return 2
    release = f'MODEL {runtime_version()}'
    description = f'{release} — ontology compiler, inference and proof checking.'
    if argv in (['-h'], ['--help']):
        print(description)
        print(
            """usage: model [COMMAND [OPTIONS] ...]
  model                     Start the conversational REPL
  model repl [FILE]         Start empty or load an ontology
  model -h, model --help    Show this overview
  model COMMAND --help      Show command usage and options
  model --version           Print the installed version

Proofs and exploration
  construct  explore  search  truth-table  discover  conjecture  refute  analogy
Language and data
  si  physics  chemistry  biology  geology  meteorology  astronomy  computer-science
  category  causal  fuzzy  information  infer  sdk  self-test
  dictionary  document  understand  equivalent  probability  modal  db  lean  lsp
File commands
  prove  run  check  lint  verify  explain  compile  format  ir
  encode  decode  translate  suggest  normalize  compare  review
  import  export  diff  graph  roundtrip  reason
Project commands
  """
            + '  '.join(COMMANDS)
            + '\n\nExamples\n  model repl --help\n  model prove --help\n  model analogy verify --help',
        )
        return 0
    if argv[0] in HELP_TOPICS and any(
        x in ('--help', '-h')
        for x in argv[1 : argv.index('--') if '--' in argv else None]
    ):
        print(HELP_TOPICS[argv[0]])
        return 0

    action = argv[0]
    if action == 'dictionary':
        return dictionary_command(argv[1:])
    if action in COMMAND_MODULES:
        handler = command_module(action).command
        # Multi-command handlers use the original verb to select an operation.
        if action in {'understand', 'equivalent', 'discover', 'conjecture', 'refute'}:
            return handler(argv)
        return handler(argv[1:])
    if argv == ['lsp']:
        from ..editor.server import serve

        return serve()
    if action in COMMANDS:
        from ..distribution.packages import command

        return command(argv)

    cli = argparse.ArgumentParser(
        prog='model',
        description=description
        + '\nRun model without arguments to start the REPL. Use model COMMAND --help for a topic.',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog='Interactive and specialized commands\n  '
        + ' '.join(SUBCOMMANDS)
        + ' lsp\nProject commands\n  '
        + ', '.join(COMMANDS)
        + '\nExamples\n  model\n  model repl --help\n  model analogy verify --help\n  model prove shapes.model',
    )
    flag = partial(cli.add_argument, action='store_true')
    cli.add_argument('action', choices=ACTIONS)
    cli.add_argument('--version', action='version', version=release)
    flag('--table', help='use tables in encode or format')
    flag('--legacy', help='encode period-terminated statements')
    cli.add_argument('file', help='UTF-8 source or - for standard input')
    cli.add_argument('--name', default='Example', help='ontology name for encode')
    flag('--json', help='machine-readable lint diagnostics')
    cli.add_argument(
        '--lang',
        choices=('en', 'es'),
        help='input grammar for encode/translate/suggest, output grammar for decode',
    )
    cli.add_argument(
        '--to',
        choices=('en', 'es'),
        help='target language for translate or right input of compare',
    )
    cli.add_argument('--vocab', type=Path, help='controlled-language vocabulary file')
    cli.add_argument(
        '--adapter',
        type=Path,
        help='trusted local provider program for suggest',
    )
    cli.add_argument('other', nargs='?', help='second file for diff or compare')
    cli.add_argument(
        '--format',
        dest='fmt',
        help='graph formats, lean (export), text or latex (explain)',
    )
    flag(
        '--project',
        help='omit unsupported declarations and premises from graph output',
    )
    cli.add_argument(
        '--against',
        type=Path,
        help='compare certificate or lock against this source',
    )
    flag('--certificate', help='write a replayable .modelproof')
    cli.add_argument('--max-rows', type=int, help='propositional explanation row limit')
    cli.add_argument('--level', choices=['beginner', 'formal'])
    flag('--semantic', help='enable contextual translation')
    cli.add_argument('--accept', help='numbered review selections, e.g. 1,3')
    flag('--concepts', help='encode or decode controlled English class descriptions')
    flag(
        '--advanced',
        help='translate controlled English with quantifiers and mathematical constraints',
    )
    args = cli.parse_args(argv)
    if (args.advanced or args.concepts) and (
        args.action not in ('encode', 'decode')
        or (args.advanced and args.concepts)
        or args.lang not in (None, 'en')
        or args.vocab
        or args.semantic
        or args.table
        or args.legacy
    ):
        mode = '--advanced' if args.advanced else '--concepts'
        cli.error(f'{mode} requires plain English encode or decode')
    if args.semantic and args.action not in ('encode', 'translate', 'suggest'):
        cli.error('--semantic requires encode, translate or suggest')
    if bool(args.accept) != (args.action == 'review'):
        cli.error('review requires --accept 1,2 and only review accepts this option')
    if args.certificate and args.action != 'prove':
        cli.error('--certificate requires prove')
    if args.against and args.action != 'verify':
        cli.error('--against requires verify')
    if args.max_rows is not None and args.action != 'explain':
        cli.error('--max-rows requires explain')
    if args.level and args.action != 'explain':
        cli.error('--level requires explain')
    if args.action == 'explain' and args.fmt not in (None, 'latex', 'text'):
        cli.error('explain supports text or latex')
    if args.fmt == 'lean' and (args.action != 'export' or args.project):
        cli.error('Lean requires export without --project')
    if (args.action in ('compare', 'diff')) != bool(args.other):
        cli.error('compare and diff require a second file')
    for option, value, allowed in (
        ('format', args.fmt, ('import', 'export', 'explain')),
        ('project', args.project, ('export', 'graph')),
        (
            'lang',
            args.lang,
            ('encode', 'decode', 'translate', 'suggest', 'normalize', 'compare'),
        ),
        (
            'vocab',
            args.vocab,
            ('encode', 'translate', 'suggest', 'normalize', 'compare', 'review'),
        ),
    ):
        if value and args.action not in allowed:
            cli.error(f'--{option} requires {', '.join(allowed[:-1])} or {allowed[-1]}')
    if args.action != 'compare' and bool(args.to) != (args.action == 'translate'):
        cli.error('translate requires --to, which applies only to translate')
    if bool(args.adapter) != (args.action == 'suggest'):
        cli.error('suggest requires --adapter, which applies only to suggest')
    if args.legacy and (args.lang or args.vocab or args.semantic):
        cli.error('--legacy cannot be used with vocabulary translation')
    if args.json and args.action != 'lint':
        cli.error('--json requires lint')
    if args.legacy and (args.table or args.action != 'encode'):
        cli.error('--legacy requires encode without --table')
    if args.table and args.action not in ('encode', 'format'):
        cli.error('--table requires encode or format')
    path = None if args.file == '-' else Path(args.file)
    src = ''
    try:
        src = sys.stdin.read() if path is None else path.read_text(encoding='utf8')
        header = source_header(src)
        level = document_level(src)
        public = header in CURRENT_HEADERS and level >= 3
        if args.action == 'encode' and args.advanced:
            from ..natural_language.passages import compile_passage

            print(compile_passage(src, args.name)['model'])
            return 0
        if args.action == 'encode' and args.concepts:
            from ..natural_language.concepts import encode as encode_concepts

            print(encode_concepts(src, args.name))
            return 0
        if args.action == 'reason':
            from ..natural_language.concepts import reasons

            print(reasons(src, path))
            return 0
        if args.action in ('decode', 'roundtrip'):
            plain = args.lang in (None, 'en') and not args.vocab
            implicit = public and not re.search(r'(?m)^vocabulary *:', src)
            decoder: Callable[[str, Path | None], str] | None = None
            if level == 19 or public and re.search(r'(?m)^timeline *:', src):
                from ..natural_language import time

                decoder = time.decode_time
            elif (
                args.advanced
                or plain
                and (
                    level == 18
                    or implicit
                    and re.search(
                        r'(?m)^(?:constraints|goals|axioms|uncertain|theorems) *:',
                        src,
                    )
                )
            ):
                from ..natural_language import passages

                decoder = passages.decode
            elif (
                args.concepts
                or args.action == 'roundtrip'
                or plain
                and (level == 17 or implicit and re.search(r'(?m)^classes *:', src))
            ):
                from ..natural_language import concepts

                decoder = concepts.decode
            if decoder is not None:
                english = decoder(src, path)
                print(
                    'VERIFIED semantic round trip'
                    if args.action == 'roundtrip'
                    else english,
                )
                return 0
        if (
            args.action in ('verify', 'compile', 'explain')
            or args.certificate
            or args.fmt == 'lean'
        ):
            from ..verification_cli import dispatch

            dispatch(args, src, path)
            return 0
        if args.action in ('import', 'export', 'graph', 'diff'):
            from ..interop import exchange, graphview

            fmt = args.fmt or (
                path.suffix[1:].lower() if args.action == 'import' and path else 'ttl'
            )
            if fmt not in exchange.FORMATS:
                raise ValueError('unknown format, specify --format')
            if args.action == 'import':
                print(exchange.restore(exchange.read_graph(src, fmt)))
                return 0
            graph, omitted = exchange.build(src, path, args.project)
            if omitted:
                print('Omitted premises: ' + ', '.join(omitted), file=sys.stderr)
            if args.action == 'diff':
                other = Path(args.other)
                new, _ = exchange.build(other.read_text(encoding='utf8'), other)
                print(
                    json.dumps(
                        graphview.diff(graph, new),
                        indent=2,
                        ensure_ascii=False,
                    ),
                )
            elif args.action == 'graph':
                print(graphview.html(graph))
            else:
                print(exchange.encode(graph, fmt))
            return 0
        if args.action in ('normalize', 'compare', 'review'):
            from ..natural_language.translation import compare, normalize, review

            if args.action == 'review':
                print(review(src, args.accept, args.name, args.vocab))
            else:
                result = (
                    normalize(src, args.lang or 'en', args.vocab)
                    if args.action == 'normalize'
                    else compare(
                        src,
                        Path(args.other).read_text(encoding='utf8'),
                        args.lang or 'en',
                        args.to,
                        args.vocab,
                    )
                )
                print(json.dumps(result, ensure_ascii=False, indent=2))
            return 0
        if (
            args.semantic
            or args.action in ('translate', 'suggest')
            or args.lang
            or args.vocab
            or (args.action == 'decode' and level >= 8)
        ):
            from ..natural_language.translation import (
                adapter,
                compile_text,
                render_text,
                suggest,
                translate,
            )

            lang = args.lang or 'en'
            if args.action == 'translate':
                print(translate(src, lang, args.to, args.vocab, semantic=args.semantic))
            elif args.action == 'suggest':
                print(
                    json.dumps(
                        suggest(
                            src,
                            lang,
                            adapter(args.adapter),
                            args.vocab,
                            semantic=args.semantic,
                        ),
                        ensure_ascii=False,
                        indent=2,
                    ),
                )
            elif args.action == 'encode':
                print(
                    compile_text(
                        src,
                        lang,
                        args.name,
                        args.vocab,
                        args.table,
                        semantic=args.semantic,
                    ),
                )
            else:
                print(render_text(src, lang, path))
            return 0
        if args.action == 'lint':
            parse(src, path)
            warnings = lint(src, path)
            if args.json:
                print(json.dumps([asdict(w) for w in warnings], ensure_ascii=False))
            else:
                for w in warnings:
                    print(w.render())
            return int(bool(warnings))
        if args.action in ('run', 'check', 'prove'):
            return (
                0
                if run(
                    src,
                    path,
                    args.action == 'check',
                    prove_only=args.action == 'prove',
                )
                else 1
            )
        if args.action == 'encode':
            src = encode(src, args.name)
            if args.legacy:
                print(src)
                return 0
        if args.action == 'decode':
            print(decode(src, path))
        elif args.action == 'ir':
            print(dump_ir(parse(src, path)))
        else:
            print(serialize(parse(src, path), args.table))
        return 0
    except RecursionError:
        cli.error('nesting exceeds supported depth')
    except (ValueError, OSError) as e:
        diagnostic = error(e, src, path)
        if args.json:
            print(json.dumps([asdict(diagnostic)], ensure_ascii=False))
        else:
            print(diagnostic.render(), file=sys.stderr)
        return 2


# !SECTION


# SECTION: MAIN ENTRY POINT


if __name__ == '__main__':
    sys.exit(main())


# !SECTION
