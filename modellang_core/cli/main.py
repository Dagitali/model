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
from pathlib import Path

from ..language.diagnostics import SourceError, error, lint
from ..language.repairs import report, revision
from ..language.syntax import (
    CURRENT_HEADERS,
    document_level,
    dump_ir,
    parse,
    serialize,
    source_header,
)
from ..natural_language.basic import decode, encode
from ..runtime.execution import execute_commands as execute_commands
from ..runtime.execution import run as run
from ..version import runtime_version
from .arguments import parse_arguments, parse_file_arguments
from .help import INSPECTION, show_help
from .registry import COMMAND_MODULES, SUBCOMMANDS, command_module

# SECTION: PROTECTED FUNCTIONS


def _dispatch(
    argv: list[str],
) -> int:
    """
    Route a request to a registered adapter or a file operation.

    Parameters
    ----------
    argv : list of str
        Command and operands without the program name.

    Returns
    -------
    int
        Status of the selected operation.

    Raises
    ------
    SystemExit
        If a delegated parser handles help or rejects the request.
    """
    from ..distribution.packages import COMMANDS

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
    if show_help(argv, description, COMMANDS):
        return 0

    action = argv[0]
    if action == 'repl':
        from .repl import command as start_shell

        return start_shell(argv[1:])
    if action == 'dictionary':
        return dictionary_command(argv[1:])
    if action in COMMAND_MODULES:
        return dispatch_registered(argv)
    if argv == ['lsp']:
        from ..editor.server import serve

        return serve()
    if action in COMMANDS:
        from ..distribution.packages import command

        return command(argv, runner=run)

    cli, args = parse_file_arguments(argv, release, description, COMMANDS, SUBCOMMANDS)
    path = None if args.file == '-' else Path(args.file)
    src = ''
    try:
        if path is None:
            src = sys.stdin.read()
        elif args.action == 'lint' or args.json:
            src = path.read_bytes().decode()
        else:
            src = path.read_text(encoding='utf8')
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
        if args.action in ('describe', 'trace', 'counterexample') or (
            args.json and args.action == 'check'
        ):
            from .agents import inspect_program

            print(json.dumps(inspect_program(args, src, path), ensure_ascii=False))
            return 0
        if (
            args.action in ('verify', 'compile', 'explain')
            or args.certificate
            or args.fmt == 'lean'
        ):
            from .verification import dispatch

            dispatch(args, src, path)
            return 0
        if args.action in ('import', 'export', 'graph', 'diff'):
            fmt = args.fmt or (
                path.suffix[1:].lower() if args.action == 'import' and path else 'ttl'
            )
            if args.action == 'import':
                from ..interop import structured

                if fmt in structured.FORMATS:
                    if not args.mapping:
                        raise ValueError(f'{fmt} import requires --mapping FILE')
                    mapping = args.mapping.read_text(encoding='utf8')
                    print(structured.import_data(src, fmt, mapping))
                    return 0
                if args.mapping:
                    raise ValueError(
                        '--mapping requires csv, json, sql, or sparql results',
                    )
            from ..interop import exchange, graphview

            if fmt not in exchange.FORMATS:
                raise ValueError('unknown format, specify --format')
            if args.action == 'import':
                losses: list[str] = []
                restored = exchange.restore(
                    exchange.read_graph(src, fmt),
                    omitted=losses if args.project else None,
                )
                if losses:
                    print(
                        'Omitted RDF annotations: ' + '; '.join(losses),
                        file=sys.stderr,
                    )
                print(restored)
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
            from ..natural_language.translation import (
                compare,
                normalize,
                review,
                review_claim,
            )

            if args.action == 'review' and args.claim is not None:
                claim_report = review_claim(
                    src,
                    args.accept,
                    args.claim,
                    args.name,
                    args.vocab,
                )
                print(json.dumps(claim_report, ensure_ascii=False, indent=2))
            elif args.action == 'review':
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
            if args.toon:
                from .agents import diagnostics

                print(diagnostics(warnings, src))
            elif args.json:
                digest = revision(src)
                print(
                    json.dumps(
                        [report(w, src, digest) for w in warnings],
                        ensure_ascii=False,
                    ),
                )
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
        if not (
            args.json
            or args.toon
            or args.action in ('trace', 'describe', 'counterexample')
        ):
            cli.error('nesting exceeds supported depth')
        cause: Exception = ValueError('nesting exceeds supported depth')
        diagnostic = error(cause, src, path)
    except (ValueError, OSError) as e:
        cause = e
        diagnostic = error(e, src, path)
        if isinstance(e, SourceError) and (
            not path or not e.path or Path(e.path).resolve() != path.resolve()
        ):
            src = e.source
    if args.toon:
        from .agents import diagnostics

        print(diagnostics([diagnostic], src, cause))
    elif args.json or args.action in ('describe', 'trace', 'counterexample'):
        if args.action != 'lint':
            print(
                json.dumps(
                    dict(
                        status='ERROR',
                        diagnostics=[report(diagnostic, src, cause=cause)],
                    ),
                ),
            )
        else:
            print(
                json.dumps([report(diagnostic, src, cause=cause)], ensure_ascii=False),
            )
    else:
        print(diagnostic.render(), file=sys.stderr)
    return 2


# !SECTION


# SECTION: FUNCTIONS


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
    args = parse_arguments(parser, argv)
    if isinstance(args, int):
        return args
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


def dispatch_registered(
    argv: list[str],
) -> int:
    """
    Invoke a registered adapter, retaining verbs for shared handlers.

    Parameters
    ----------
    argv : list of str
        Registered command followed by its arguments.

    Returns
    -------
    int
        Exit status returned by the adapter.
    """
    action = argv[0]
    handler: Callable[[list[str]], int] = command_module(action).command
    if action in INSPECTION or action in {
        'diagnose',
        'explain-error',
        'fix',
        'guide',
        'schema',
        'understand',
        'equivalent',
        'discover',
        'conjecture',
        'refute',
    }:
        return handler(argv)
    return handler(argv[1:])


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
    """
    try:
        return _dispatch(list(sys.argv[1:] if argv is None else argv))
    except SystemExit as exc:
        # File-option validation and delegated parsers can call argparse.error.
        return exc.code if isinstance(exc.code, int) else 2


# !SECTION


# SECTION: MAIN ENTRY POINT


if __name__ == '__main__':
    sys.exit(main())


# !SECTION
