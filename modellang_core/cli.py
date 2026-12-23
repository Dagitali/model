"""
:mod:`modellang_core.cli` module.

Dispatch MODEL commands for compilation, inference and proof checking.

Notes
-----
Running ``model`` without arguments opens the interactive workspace.
"""

import argparse
import json
import re
import sys
from dataclasses import asdict
from pathlib import Path

from .diagnostics import error, lint
from .logic import (
    ID,
    TERM,
    close,
    counterexample,
    explain,
    matches,
    opposite,
    render,
    substitute,
    variables,
    verify,
)
from .syntax import (
    CURRENT_HEADERS,
    document_level,
    dump_ir,
    parse,
    serialize,
    source_header,
)

# SECTION: CONSTANTS


_DESCRIPTION = 'MODEL 0.1.0 — ontology compiler, inference and proof checking.'


# !SECTION


# SECTION: FUNCTIONS (1 of 2)


def run(
    source: str,
    path: Path | None = None,
    check_only: bool = False,
    *,
    prove_only: bool = False,
) -> bool:
    """
    Validate an ontology and print the requested results.

    Parameters
    ----------
    source : str
        MODEL ontology text including its language header.
    path : Path, optional
        Location of the source for resolving imports.
    check_only : bool, optional
        Stop after checking consistency.
    prove_only : bool, optional
        Require proof obligations and suppress unrelated output.

    Returns
    -------
    bool
        Whether the requested checks and proof obligations succeeded.

    Raises
    ------
    ValueError
        If validation or execution fails.
    """
    from .modules import validate

    name, facts, rules, commands = parse(source, path)
    base, index = close(facts, rules)
    verify(base, facts, rules)
    validate(facts, base)
    prover = None
    if 'formulas' in getattr(facts, 'schema', {}):
        from .prover import Prover

        prover = Prover(facts, rules)
        prover.consistent()
    print(
        f'{name} | {len(facts)} facts, {len(rules)} rules, {len(base) - len(facts)} inferred',
    )
    if prover:
        print(f'First-order logic | {len(facts.schema['formulas'])} named formulas')
    for label, reading in getattr(facts, 'weather', {}).items():
        print(f'{label} — {reading.describe()}')
    for label, category in getattr(facts, 'categories', {}).items():
        print(f'{label} — {category.summary()}')
    for label, run in getattr(facts, 'search_runs', {}).items():
        print(f'{label} — {run.summary()}')
    for label, reading in getattr(facts, 'astronomy', {}).items():
        print(f'{label} — {reading}')
    for label, result in getattr(facts, 'geology_results', {}).items():
        print(f'{label} {result}')
    for label, result in getattr(facts, 'chemistry_results', {}).items():
        print(f'{label} · {result}')
    for label, result in getattr(facts, 'physics_results', {}).items():
        print(f'MATCH {label} · {result}')
    if check_only:
        print('VALID')
        return True
    scoped = getattr(getattr(facts, 'module', None), 'context_results', []) + getattr(
        facts,
        'temporal_results',
        [],
    )
    modal_results = getattr(facts, 'modal_results', [])
    schema = getattr(facts, 'schema', {})
    prob = schema.get('probability', {}).get(schema.get('namespace'), {})
    fuzzy = schema.get('fuzzy', {}).get(schema.get('namespace'), {})
    obligations = prob.get('proofs', []) + fuzzy.get('proofs', [])
    induction = (
        schema.get('induction', {}).get(schema.get('namespace'), {}).get('proofs', [])
    )
    analogy = schema.get('analogy')
    if prove_only:
        commands = [(k, v) for k, v in commands if k != 'select']
        if (
            not commands
            and not analogy
            and not induction
            and not obligations
            and not modal_results
            and not scoped
            and not (prover and prover.goals)
        ):
            raise ValueError('no proof obligations in entry file')
    else:
        for label, value in getattr(facts, 'schema', {}).get('evaluate', []):
            print(f'{label} = {value}')
        for domain in (prob, fuzzy):
            for key, item in domain.get('evaluations', {}).items():
                print(f'{key} = {item['value']} [{item['method']}]')
        for key, item in prob.get('bayesian', {}).items():
            print(f'{key} / {item['hypothesis']} = {item['value']} [exact Bayes]')
            for step in item['steps']:
                print(
                    f'  {step['evidence']}: {step['prior']} × {step['likelihood']} = {step['joint']}',
                )
                print(
                    f'  evidence mass: {step['joint']} + {step['other_joint']} = {step['normalizer']}',
                )
                print(
                    f'  posterior: ({step['joint']}) / ({step['normalizer']}) = {step['posterior']}',
                )
    ok = True
    if analogy:
        from .analogy import display

        display(analogy)
        ok = analogy['status'] == 'VERIFIED' and ok
    for item in induction:
        print(f'{item['status']} {item['name']} [{item['method']}] {item['statement']}')
        for case in item['cases']:
            print(f'  {case['case']} [{case['status']}] {case['detail']}')
        if 'counterexample' in item:
            print('  Counterexample', json.dumps(item['counterexample']))
        ok = ok and item['status'] == 'PROVED'
    for item in obligations:
        print(f'{item['status']} goal {item['expression']} [{item['method']}]')
        print('  support: ' + json.dumps(item['trace'], ensure_ascii=False))
        ok = ok and item['status'] == 'PROVED'
    for status, goal, support in scoped:
        print(f'{status} goal {goal}')
        if support:
            print('  support: ' + ', '.join(support))
        ok = ok and status == 'PROVED'
    for item in modal_results:
        print(
            f'{item['status']} {item.get('kind', 'goal')} {item['world']} / {item['formula']}',
        )
        if item.get('support'):
            print('  support: ' + ', '.join(item['support']))
        for step in item.get('alternatives', []):
            print(
                f'  {step['world']} / {step['agent']} {step['operator']} → {', '.join(step['worlds'])}',
            )
        if 'countermodel' in item:
            print(
                '  countermodel: '
                + json.dumps(item['countermodel'], ensure_ascii=False),
            )
        if 'reason' in item:
            print('  ' + item['reason'])
        ok = ok and item['status'] == 'PROVED'
    if prover:
        for goal in prover.goals:
            ok = prover.prove(*goal) and ok
    return (
        execute_commands(
            facts=facts,
            rules=rules,
            commands=commands,
            base=base,
            index=index,
            prover=prover,
        )
        and ok
    )


def execute_commands(
    facts,
    rules,
    commands,
    base,
    index,
    prover,
):
    """
    Execute pending queries and proofs and track overall success.

    Parameters
    ----------
    facts : dict
        Ground assertions and associated schema metadata.
    rules : sequence
        Horn clauses available for inference.
    commands : sequence
        Pending operations in source order.
    base : object
        Starting context for the operation.
    index : object
        Lookup structure for derived facts.
    prover : Prover
        Reasoning context with the current premises.

    Returns
    -------
    bool
        Whether the requested checks succeeded.
    """
    ok = True
    for kind, arg in commands:
        if kind == 'select':
            if hasattr(arg, 'label'):
                print(arg.label)
            cols, body = arg
            print(' | '.join(cols))
            rows = (
                prover.query(cols, body)
                if prover
                else {tuple(env[c] for c in cols) for env, _ in matches(body, index)}
            )
            for row in sorted(rows):
                print(' | '.join(row))
            print(f'({len(rows)} rows)')
            continue
        if prover:
            if kind == 'theorem':
                ok = prover.prove(kind, arg.name, prover.rule(arg)) and ok
            else:
                ok = prover.prove('goal', render(arg), prover.atom(arg, {})) and ok
            continue
        if kind == 'theorem':
            # @ cannot occur in source, so these constants are arbitrary and fresh.
            fresh = {v: '@' + v[1:] for v in variables(arg.body)}
            local = facts.copy()
            for a in arg.body:
                local.setdefault(substitute(a, fresh), 'assumption')
            proof, _ = close(local, rules)
            verify(proof, local, rules)
            goal, title = substitute(arg.head, fresh), str(arg)
        else:
            proof, goal, title = base, arg, render(arg)
        if goal in proof:
            print('PROVED', title)
            explain(goal, proof)
        else:
            witness = (
                counterexample(index, arg)
                if kind == 'theorem'
                else (opposite(goal),)
                if opposite(goal) in base
                else None
            )
            if witness:
                print('DISPROVED', title)
                for literal in witness:
                    explain(literal, base)
            else:
                print('UNKNOWN', title)
            ok = False
    return ok


def encode(
    source: str,
    name: str,
) -> str:
    """
    Compile simple English facts, rules and questions.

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
    lines = [f'ontology {name}.', 'version: 1']
    for n, raw in enumerate(source.splitlines(), 1):
        s = ' '.join(raw.split())
        if not s:
            continue
        if m := re.fullmatch(rf'Every ({ID}) is (?:a|an) ({ID})\.', s):
            a, b = m.groups()
            out = f'rule english_{n}: if ?x is a {a} then ?x is a {b}.'
        elif m := re.fullmatch(rf'Every ({ID}) has ({ID}) ({TERM})\.', s):
            a, p, y = m.groups()
            out = f'rule english_{n}: if ?x is a {a} then ?x has {p} {y}.'
        elif m := re.fullmatch(rf'Is ({TERM}) (?:a|an) ({ID})\?', s):
            out = f'prove {m[1]} is a {m[2]}.'
        elif m := re.fullmatch(rf'Does ({TERM}) have ({ID}) ({TERM})\?', s):
            out = f'prove {m[1]} has {m[2]} {m[3]}.'
        elif re.fullmatch(rf'{TERM} (?:is (?:a|an) {ID}|has {ID} {TERM})\.', s):
            out = s.replace(' is an ', ' is a ')
        else:
            raise ValueError(f'line {n}: unsupported English sentence')
        if '?' in s.rstrip('?'):
            raise ValueError(f'line {n}: variables are not English names')
        lines.append(out)
    result = '\n'.join(lines)
    parse(result)
    return result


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
        atom,
    ):
        """
        Render an atomic predicate as an English verb phrase.

        Parameters
        ----------
        atom : tuple
            Predicate, subject and object of the assertion.

        Returns
        -------
        str
            Text suitable for inclusion in a sentence.
        """
        p, x, y = atom
        article = 'an' if y[0].lower() in 'aeiou' else 'a'
        return f'is {article} {y}' if p == 'isa' else f'has {p} {y}'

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
    for kind, a in commands:
        if kind != 'prove':
            raise ValueError('only ground questions have English translations')
        p, x, y = a
        lines.append(
            f'Is {x} {phrase(a)[3:]}?' if p == 'isa' else f'Does {x} have {p} {y}?',
        )
    return '\n'.join(lines)


# !SECTION


# SECTION: COMMAND REGISTRY


FILE_HELP = {
    'encode': (
        'FILE [--lang en|es] [--name NAME] [--table] [--vocab FILE] [--legacy | --semantic | --concepts | --advanced]',
        'Compile controlled text into MODEL.',
    ),
    'decode': (
        'FILE [--lang en|es] [--vocab FILE] [--semantic | --concepts | --advanced]',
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
    'export': ('FILE [--format FORMAT] [--project]', 'Export a graph or Lean source.'),
    'diff': ('FILE OTHER', 'Show changes between ontology graphs.'),
    'graph': ('FILE [--project]', 'Print an HTML view of the RDF graph.'),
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
    'prove': 'usage: model prove FILE [--certificate]\nCheck proof obligations. Add --certificate for a portable Horn proof.',
    'run': "usage: model run FILE\nExecute the ontology's queries, evaluations and proofs.",
    'check': 'usage: model check FILE\nValidate syntax and premises without requiring every goal to hold.',
    'lint': 'usage: model lint FILE [--json]\nReport problems and warnings in a source file.',
    'verify': 'usage: model verify PROOF [--against SOURCE]\nReplay a certificate or check it against the original source.',
    'explain': 'usage: model explain FILE [--level beginner|formal] [--format text|latex]\nShow the steps of a Horn proof.',
}
ACTIONS = [name for name in HELP_TOPICS if name != 'lsp'] + list(FILE_HELP)
HELP_TOPICS.update(
    {
        name: f'usage: model {name} {args}\n{detail}'
        for name, (args, detail) in FILE_HELP.items()
    },
)
SUBCOMMANDS = 'repl si physics chemistry biology geology meteorology astronomy computer-science category causal fuzzy information infer sdk self-test construct explore analogy document lean search discover conjecture refute probability modal understand equivalent db'.split()


# !SECTION


# SECTION: FUNCTIONS (2 of 2)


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
    from .packages import COMMANDS

    argv = list(sys.argv[1:] if argv is None else argv)
    if not argv:
        argv = ['repl']
    if argv[0] == 'help':
        print(
            "model: unknown command 'help'. Try 'model --help' or 'model COMMAND --help'.",
            file=sys.stderr,
        )
        return 2
    if argv in (['-h'], ['--help']):
        print(_DESCRIPTION)
        print(
            """usage: model [COMMAND [OPTIONS] ...]
  model                     Start the conversational REPL
  model repl [FILE]         Start empty or load an ontology
  model -h, model --help    Show this overview
  model COMMAND --help      Show command usage and options
  model --version           Print the installed version

Proofs and exploration
  construct  explore  search  discover  conjecture  refute  analogy
Language and data
  si  physics  chemistry  biology  geology  meteorology  astronomy  computer-science
  category  causal  fuzzy  information  infer  sdk  self-test
  document  understand  equivalent  probability  modal  db  lean  lsp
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

    if argv[:1] == ['self-test']:
        from .selftest import command as self_test

        return self_test(argv[1:])
    if argv[:1] == ['infer']:
        from .reasoning import command as infer_command

        return infer_command(argv[1:])
    if argv[:1] == ['information']:
        from .information import command as info_command

        return info_command(argv[1:])
    if argv[:1] == ['fuzzy']:
        from .fuzzy import command as fuzzy_command

        return fuzzy_command(argv[1:])
    if argv[:1] == ['causal']:
        from .causal import command as causal_command

        return causal_command(argv[1:])
    if argv[:1] == ['sdk']:
        from .protocol import command as sdk_command

        return sdk_command(argv[1:])
    if argv[:1] == ['category']:
        from .category import command as category_command

        return category_command(argv[1:])
    if argv[:1] == ['computer-science']:
        from .computer_science import command as cs_command

        return cs_command(argv[1:])
    if argv[:1] == ['astronomy']:
        from .astronomy import command as astronomy_command

        return astronomy_command(argv[1:])
    if argv[:1] == ['meteorology']:
        from .meteorology import command as weather_command

        return weather_command(argv[1:])
    if argv[:1] == ['geology']:
        from .geology import command as geology_command

        return geology_command(argv[1:])
    if argv[:1] == ['biology']:
        from .biology import command as biology_command

        return biology_command(argv[1:])

    if argv[:1] == ['chemistry']:
        from .chemistry import command as chemistry_command

        return chemistry_command(argv[1:])

    if argv[:1] == ['physics']:
        from .physics import command as physics_command

        return physics_command(argv[1:])

    if argv[:1] == ['si']:
        from .si import command as si_command

        return si_command(argv[1:])

    if argv[:1] == ['repl']:
        from .repl import command as repl_command

        return repl_command(argv[1:])

    if argv[:1] == ['construct']:
        from .construct import command as construct_command

        return construct_command(argv[1:])

    if argv[:1] == ['explore']:
        from .explorer import command as explore_command

        return explore_command(argv[1:])

    if argv[:1] == ['analogy']:
        from .analogy import command as analogy_command

        return analogy_command(argv[1:])
    if argv[:1] == ['document']:
        from .document import command as document_command

        return document_command(argv[1:])
    if argv[:1] == ['lean']:
        from .lean import command as lean_command

        return lean_command(argv[1:])
    if argv[:1] == ['search']:
        from .search import command as search_command

        return search_command(argv[1:])
    if argv and argv[0] in ('discover', 'conjecture', 'refute'):
        from .discovery import command

        return command(argv)
    if argv[:1] == ['probability']:
        from .probability_language import command as probability_command

        return probability_command(argv[1:])
    if argv[:1] == ['modal']:
        from .modal_language import command as modal_command

        return modal_command(argv[1:])
    if argv[:1] in (['understand'], ['equivalent']):
        from .advanced import command as advanced_command

        return advanced_command(argv)
    if argv[:1] == ['db']:
        from .dbcli import command

        return command(argv[1:])
    if argv == ['lsp']:
        from .server import serve

        return serve()
    from .packages import command

    if argv and argv[0] in COMMANDS:
        return command(argv)
    cli = argparse.ArgumentParser(
        prog='model',
        description=_DESCRIPTION
        + '\nRun model without arguments to start the REPL. Use model COMMAND --help for a topic.',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog='Interactive and specialized commands\n  '
        + ' '.join(SUBCOMMANDS)
        + ' lsp\nProject commands\n  '
        + ', '.join(COMMANDS)
        + '\nExamples\n  model\n  model repl --help\n  model analogy verify --help\n  model prove shapes.model',
    )
    cli.add_argument('action', choices=ACTIONS)
    cli.add_argument('--version', action='version', version='MODEL 0.1.0')
    cli.add_argument(
        '--table',
        action='store_true',
        help='use tables in encode or format',
    )
    cli.add_argument(
        '--legacy',
        action='store_true',
        help='encode period-terminated statements',
    )
    cli.add_argument('file', help='UTF-8 source or - for standard input')
    cli.add_argument('--name', default='Example', help='ontology name for encode')
    cli.add_argument(
        '--json',
        action='store_true',
        help='machine-readable lint diagnostics',
    )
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
    cli.add_argument(
        '--project',
        action='store_true',
        help='omit unsupported premises from graph output',
    )
    cli.add_argument(
        '--against',
        type=Path,
        help='compare certificate or lock against this source',
    )
    cli.add_argument(
        '--certificate',
        action='store_true',
        help='write a replayable .modelproof',
    )
    cli.add_argument('--level', choices=['beginner', 'formal'])
    cli.add_argument(
        '--semantic',
        action='store_true',
        help='enable contextual translation',
    )
    cli.add_argument('--accept', help='numbered review selections, e.g. 1,3')
    cli.add_argument(
        '--concepts',
        action='store_true',
        help='encode or decode controlled English class descriptions',
    )
    cli.add_argument(
        '--advanced',
        action='store_true',
        help='translate controlled English with quantifiers and mathematical constraints',
    )
    args = cli.parse_args(argv)
    if args.advanced and (
        args.action not in ('encode', 'decode')
        or args.concepts
        or args.vocab
        or args.semantic
        or args.legacy
        or args.table
        or args.lang not in (None, 'en')
    ):
        cli.error('--advanced requires plain English encode or decode')
    if args.concepts and (
        args.action not in ('encode', 'decode')
        or args.lang not in (None, 'en')
        or args.vocab
        or args.semantic
        or args.table
        or args.legacy
    ):
        cli.error('--concepts requires plain English encode or decode')
    if args.semantic and args.action not in ('encode', 'translate', 'suggest'):
        cli.error('--semantic requires encode, translate or suggest')
    if bool(args.accept) != (args.action == 'review'):
        cli.error('review requires --accept 1,2 and only review accepts this option')
    if args.certificate and args.action != 'prove':
        cli.error('--certificate requires prove')
    if args.against and args.action != 'verify':
        cli.error('--against requires verify')
    if args.level and args.action != 'explain':
        cli.error('--level requires explain')
    if args.action == 'explain' and args.fmt not in (None, 'latex', 'text'):
        cli.error('explain supports text or latex')
    if args.fmt == 'lean' and (args.action != 'export' or args.project):
        cli.error('Lean requires export without --project')
    if (args.action in ('compare', 'diff')) != bool(args.other):
        cli.error('compare and diff require a second file')
    if args.fmt and args.action not in ('import', 'export', 'explain'):
        cli.error('--format requires import or export')
    if args.project and args.action not in ('export', 'graph'):
        cli.error('--project requires export or graph')
    if args.lang and args.action not in (
        'encode',
        'decode',
        'translate',
        'suggest',
        'normalize',
        'compare',
    ):
        cli.error('--lang requires encode, decode, translate or suggest')
    if args.vocab and args.action not in (
        'encode',
        'translate',
        'suggest',
        'normalize',
        'compare',
        'review',
    ):
        cli.error('--vocab requires encode, translate or suggest')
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
        src = (
            sys.stdin.read()
            if args.file == '-'
            else Path(args.file).read_text(encoding='utf8')
        )
        header = source_header(src)
        level = document_level(src)
        public = header in CURRENT_HEADERS and level >= 3
        if args.action in ('roundtrip', 'decode') and (
            level == 19 or public and re.search(r'(?m)^timeline *:', src)
        ):
            from .time_language import decode_time

            english = decode_time(src, path)
            print(
                'VERIFIED semantic round trip'
                if args.action == 'roundtrip'
                else english,
            )
            return 0
        if args.advanced or (
            args.action in ('decode', 'roundtrip')
            and args.lang in (None, 'en')
            and not args.vocab
            and (
                level == 18
                or public
                and not re.search(r'(?m)^vocabulary *:', src)
                and re.search(
                    r'(?m)^(?:constraints|goals|axioms|uncertain|theorems) *:',
                    src,
                )
            )
        ):
            from . import advanced

            if args.action == 'encode':
                print(advanced.compile_passage(src, args.name)['model'])
            else:
                english = advanced.decode(src, path)
                print(
                    'VERIFIED semantic round trip'
                    if args.action == 'roundtrip'
                    else english,
                )
            return 0
        if (
            args.concepts
            or args.action in ('reason', 'roundtrip')
            or (
                args.action == 'decode'
                and not args.vocab
                and args.lang in (None, 'en')
                and (
                    level == 17
                    or public
                    and not re.search(r'(?m)^vocabulary *:', src)
                    and re.search(r'(?m)^classes *:', src)
                )
            )
        ):
            from . import concept_language

            if args.action == 'encode':
                print(concept_language.encode(src, args.name))
            elif args.action == 'reason':
                print(concept_language.reasons(src, path))
            else:
                english = concept_language.decode(src, path)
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
            from .certificates import dispatch

            dispatch(args, src, path)
            return 0
        if args.action in ('import', 'export', 'graph', 'diff'):
            from . import exchange, graphview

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
            from .semantics import compare, normalize, review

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
            from .language import adapter, compile_text, render_text, suggest, translate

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
