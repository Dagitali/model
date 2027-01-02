"""
:mod:`modellang_core.cli.arguments` module.

Build command parsers and validate options before reading input.
"""

import argparse
from functools import partial
from pathlib import Path

from .help import ACTIONS

# SECTION: FUNCTIONS


def file_operations(
    parser: argparse.ArgumentParser,
    **descriptions: str,
) -> dict[str, argparse.ArgumentParser]:
    """
    Register report operations that take an ontology path first.

    Parameters
    ----------
    parser : argparse.ArgumentParser
        Parent command parser.
    **descriptions : str
        Help text keyed by operation in display order.

    Returns
    -------
    dict
        Child parsers ready for operation-specific arguments.
    """
    commands = parser.add_subparsers(dest='op', required=True)
    operations = {}
    for name, description in descriptions.items():
        child = commands.add_parser(name, help=description, description=description)
        child.add_argument('file', type=Path)
        # Collect positional operands in the same order as the evaluator.
        child.set_defaults(terms=[])
        operations[name] = child
    return operations


def parse_arguments(
    parser: argparse.ArgumentParser,
    argv: list[str],
) -> argparse.Namespace | int:
    """
    Parse arguments without terminating the calling process.

    Parameters
    ----------
    parser : argparse.ArgumentParser
        Parser responsible for usage and error formatting.
    argv : list of str
        Arguments following the command name.

    Returns
    -------
    argparse.Namespace or int
        Parsed arguments, or the exit status for help or invalid input.
    """
    try:
        return parser.parse_args(argv)
    except SystemExit as exc:
        return exc.code if isinstance(exc.code, int) else 2


def parse_file_arguments(
    argv: list[str],
    release: str,
    description: str,
    project_commands: tuple[str, ...],
    subcommands: list[str],
) -> tuple[argparse.ArgumentParser, argparse.Namespace]:
    """
    Parse a file request and retain the parser for usage diagnostics.

    Parameters
    ----------
    argv : list of str
        Arguments including the file command.
    release : str
        Version text for the version flag.
    description : str
        Versioned program description.
    project_commands : tuple of str
        Project operations listed in extended usage.
    subcommands : list of str
        Specialized commands in registration order.

    Returns
    -------
    tuple of argparse.ArgumentParser and argparse.Namespace
        Parser and validated options.
    """
    cli = argparse.ArgumentParser(
        prog='model',
        description=description + '\nRun model without arguments to start the REPL. '
        'Use model COMMAND --help for a topic.',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog='Interactive and specialized commands\n  '
        + ' '.join(subcommands)
        + ' lsp\nProject commands\n  '
        + ', '.join(project_commands)
        + '\nExamples\n  model\n  model repl --help\n'
        '  model analogy verify --help\n  model prove shapes.model',
    )
    flag = partial(cli.add_argument, action='store_true')
    cli.add_argument('action', choices=ACTIONS)
    cli.add_argument('--version', action='version', version=release)
    flag('--table', help='use tables in encode or format')
    flag('--legacy', help='encode period-terminated statements')
    cli.add_argument('file', help='UTF-8 source or - for standard input')
    cli.add_argument('--name', default='Example', help='ontology name for encode')
    flag('--json', help='machine-readable results and diagnostics')
    flag('--toon', help='tabular lint diagnostics')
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
        help='graph formats, csv/json/sql/sparql (import), lean (export), '
        'text or latex (explain)',
    )
    cli.add_argument(
        '--mapping',
        type=Path,
        help='JSON column mapping for structured results',
    )
    flag(
        '--project',
        help='report and omit unsupported MODEL premises or RDF annotations',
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
    cli.add_argument(
        '--claim',
        type=int,
        help='test an accepted row without asserting it',
    )
    flag('--concepts', help='encode or decode controlled English class descriptions')
    flag(
        '--advanced',
        help='translate controlled English with quantifiers '
        'and mathematical constraints',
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
    if args.claim is not None and args.action != 'review':
        cli.error('--claim requires review')
    if args.certificate and args.action != 'prove':
        cli.error('--certificate requires prove')
    if args.against and args.action != 'verify':
        cli.error('--against requires verify')
    if args.max_rows is not None and args.action not in (
        'explain',
        'trace',
        'counterexample',
    ):
        cli.error('--max-rows requires explain, trace or counterexample')
    if args.level and args.action != 'explain':
        cli.error('--level requires explain')
    if args.action == 'explain' and args.fmt not in (None, 'latex', 'text'):
        cli.error('explain supports text or latex')
    if args.mapping and (args.action != 'import' or args.project):
        cli.error('--mapping requires import without --project')
    if args.fmt == 'lean' and (args.action != 'export' or args.project):
        cli.error('Lean requires export without --project')
    if (args.action in ('compare', 'diff')) != bool(args.other):
        cli.error('compare and diff require a second file')
    for option, value, allowed in (
        ('format', args.fmt, ('import', 'export', 'explain')),
        ('project', args.project, ('import', 'export', 'graph')),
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
    if args.toon and (args.action != 'lint' or args.json):
        cli.error('--toon requires lint without --json')
    if args.json and args.action not in (
        'lint',
        'check',
        'verify',
        'explain',
        'describe',
        'trace',
        'counterexample',
    ):
        cli.error(
            '--json requires lint, check, verify, explain, describe, trace, '
            'or counterexample',
        )
    if args.legacy and (args.table or args.action != 'encode'):
        cli.error('--legacy requires encode without --table')
    if args.table and args.action not in ('encode', 'format'):
        cli.error('--table requires encode or format')
    return cli, args


# !SECTION
