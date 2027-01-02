"""
:mod:`modellang_core.cli.agents` module.

Expose offline discovery and evidence for local clients.
"""

import argparse
import json
from dataclasses import astuple
from pathlib import Path

from ..language.diagnostics import Diagnostic
from ..language.records import Facts
from ..language.repairs import report, revision
from ..language.serialization import dump_ir
from ..language.source import CURRENT_HEADERS
from ..language.validation import prepare
from ..logic.arguments import argument_reports
from ..logic.truth_tables import DEFAULT_MAX_ROWS, RowLimit
from ..verification.certificates import certificate
from ..version import runtime_version
from .arguments import parse_arguments
from .guide import TOPICS, topic
from .help import HELP_TOPICS, INSPECTION

# SECTION: FUNCTIONS


def command(
    argv: list[str],
) -> int:
    """
    Export the guide or a schema for the checked representation.

    Parameters
    ----------
    argv : list of str
        Discovery command and options.

    Returns
    -------
    int
        Parser status or zero on success.
    """
    action = argv[0]
    parser = argparse.ArgumentParser(prog='model ' + action)
    if action == 'guide':
        parser.add_argument(
            'topic',
            nargs='?',
            choices=sorted({*HELP_TOPICS, *TOPICS, *INSPECTION, 'implication'}),
        )
        parser.add_argument('--json', action='store_true')
        parser.add_argument(
            '--run',
            action='store_true',
            help='validate both examples for a language topic or all topics',
        )
    args = parse_arguments(parser, argv[1:])
    if isinstance(args, int):
        return args
    if action == 'schema':
        fields = dict(
            ontology=dict(type='string'),
            **{
                key: dict(type='array')
                for key in ('classes', 'facts', 'rules', 'commands')
            },
        )
        print(
            json.dumps(
                {
                    '$schema': 'https://json-schema.org/draft/2020-12/schema',
                    'title': 'MODEL checked ontology',
                    'type': 'object',
                    'required': list(fields),
                    'properties': {
                        **fields,
                        'version': dict(type='string'),
                        'propositions': dict(type='array', items=dict(type='string')),
                        'formulas': dict(
                            type='array',
                            items=dict(type='array', minItems=3, maxItems=3),
                        ),
                    },
                },
            ),
        )
        return 0
    if args.topic == 'implication':
        args.topic = 'logic'
    if args.run:
        if args.topic is not None and args.topic not in TOPICS:
            parser.error('--run requires a language topic or no topic')
        return run_examples(
            [args.topic] if args.topic else list(TOPICS),
            as_json=args.json,
        )
    if args.topic in TOPICS:
        record = topic(args.topic)
        if args.json:
            print(json.dumps(record, ensure_ascii=False))
        else:
            print(record['topic'], record['semantics'], record['grammar'], sep='\n')
            if signature := record.get('signature'):
                print(
                    signature['symbol'],
                    ', '.join(signature['inputs']),
                    '→',
                    signature['output'],
                )
                print('Aliases', ', '.join(signature['aliases']))
            print('Common mistake', record['common_mistake'])
            print('Related', ', '.join(record['related']))
            print('Inference engines', ', '.join(record['engines']) or 'none required')
            for example in record['examples']:
                print(example['command'], example['source'], sep='\n', end='')
                print(
                    'Expected',
                    example['expected']['status'],
                    'exit',
                    example['expected']['exit_code'],
                )
        return 0
    commands = HELP_TOPICS | INSPECTION
    topics = {args.topic: commands[args.topic]} if args.topic else commands
    sample = """ontology: Converse
version: 1
propositions:
  - P
  - Q
axioms:
  observed: Q
  implication: P → Q
theorems:
  converse: P
"""
    examples = [
        'model check FILE --json',
        'model describe FILE',
        'model schema',
        'model trace FILE',
        'model counterexample FILE --max-rows 1024',
        'model verify PROOF --against FILE --json',
    ]
    if args.json:
        print(
            json.dumps(
                dict(
                    version=runtime_version(),
                    headers=CURRENT_HEADERS,
                    commands=topics,
                    topics=list(TOPICS),
                    run_examples='model guide --run --json',
                    queries=list(INSPECTION),
                    sample=sample,
                    examples=examples,
                    max_rows=DEFAULT_MAX_ROWS,
                ),
            ),
        )
    else:
        print(*topics.values(), sep='\n\n')
        if not args.topic:
            print('Topics', *TOPICS)
            print('Run examples with model guide [TOPIC] --run')
            print('Queries', *INSPECTION)
            print('\nExamples', *examples, sep='\n')
            print('\nSample FILE', sample, sep='\n')
    return 0


def diagnostics(
    rows: list[Diagnostic],
    source: str,
    cause: BaseException | None = None,
) -> str:
    """
    Render uniform lint records as a TOON table with quoted strings.

    Parameters
    ----------
    rows : list of Diagnostic
        Lint findings or a source error.
    source : str
        Original text including line endings.
    cause : BaseException, optional
        Compiler error with resolution details.

    Returns
    -------
    str
        Tabular diagnostics in field order.
    """
    if not rows:
        return 'diagnostics[0]:'
    lines = [f'diagnostics[{len(rows)}]{{path,line,column,code,message,source}}:']
    for row in rows:
        lines.append(
            '  ' + ','.join(json.dumps(v, ensure_ascii=False) for v in astuple(row)),
        )
    digest = revision(source)
    lines.append(
        f'repairs[{len(rows)}]{{reason_code,end_line,end_column,expected_kind,candidates,revision,review_policy,start_line,start_column}}:',
    )
    for row in rows:
        record = report(row, source, digest, cause)
        end = record['range']['end']
        values = (
            record['reason_code'],
            end['line'],
            end['column'],
            record['expected_kind'],
            json.dumps(record['candidates'], ensure_ascii=False),
            digest,
            record['review_policy'],
            record['range']['start']['line'],
            record['range']['start']['column'],
        )
        lines.append('  ' + ','.join(json.dumps(v, ensure_ascii=False) for v in values))
    return '\n'.join(lines)


def inspect_program(
    args: argparse.Namespace,
    source: str,
    path: Path | None,
) -> dict[str, object]:
    """
    Inspect validated declarations without executing user commands.

    Parameters
    ----------
    args : argparse.Namespace
        Operation and optional truth-table limit.
    source : str
        Source text.
    path : Path or None
        Import base or standard input.

    Returns
    -------
    dict
        Validation, checked representation, or proof evidence.

    Raises
    ------
    ValueError
        For unsupported obligations or malformed source.
    """
    prepared = prepare(source, path)
    program = prepared.program
    name, facts, rules, commands = program
    if args.action == 'check':
        return dict(
            status='VALID',
            ontology=name,
            facts=len(facts),
            rules=len(rules),
            warnings=list(prepared.prover.class_conflicts()) if prepared.prover else [],
        )
    if args.action == 'describe':
        return dict(json.loads(dump_ir(program)))
    if isinstance(facts, Facts) and getattr(facts, 'schema', {}).get('formulas'):
        if commands or facts.schema.get('induction'):
            raise ValueError('separate propositional and other proof requests')
        limit = DEFAULT_MAX_ROWS if args.max_rows is None else args.max_rows
        try:
            results = argument_reports(facts, formal=True, max_rows=limit)
        except RowLimit as exc:
            return dict(status='INCONCLUSIVE', reason=str(exc), max_rows=limit)
        if args.action == 'counterexample':
            return dict(
                ontology=name,
                results=[
                    {key: value for key, value in row.items() if key != 'steps'}
                    for row in results
                ],
            )
        return dict(ontology=name, results=results)
    if args.action == 'counterexample' or args.max_rows is not None:
        raise ValueError('counterexample and --max-rows require propositional formulas')
    return certificate(program)


def run_examples(
    names: list[str],
    *,
    as_json: bool,
) -> int:
    """
    Validate built-in sources with the same checker as check --json.

    Parameters
    ----------
    names : list of str
        Selected language topics.
    as_json : bool
        Emit a single structured report.

    Returns
    -------
    int
        Zero when every actual outcome matches its published expectation.
    """
    rows = []
    for name in names:
        for index, example in enumerate(topic(name)['examples'], 1):
            message = ''
            try:
                prepare(example['source'], None)
            except ValueError as exc:
                actual = dict(status='ERROR', exit_code=2)
                message = str(exc)
            else:
                actual = dict(status='VALID', exit_code=0)
            expected = example['expected']
            matched = actual == expected
            rows.append(
                dict(
                    topic=name,
                    example=index,
                    expected=expected,
                    actual=actual,
                    matched=matched,
                    diagnostic=message,
                ),
            )
            if not as_json:
                print(
                    'PASS' if matched else 'FAIL',
                    name,
                    index,
                    'expected',
                    expected['status'],
                    'got',
                    actual['status'],
                )
                if message:
                    print(' ', message)
    passed = all(row['matched'] for row in rows)
    if as_json:
        print(json.dumps(dict(passed=passed, results=rows), ensure_ascii=False))
    return int(not passed)


# !SECTION
