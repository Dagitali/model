"""
:mod:`modellang_core.natural_language.passages` module.

Deterministic English statements, provenance, and bidirectional entailment.
"""

from __future__ import annotations

import re
from collections import defaultdict
from functools import partial
from pathlib import Path
from typing import TYPE_CHECKING, Any

from ..language.syntax import CURRENT_HEADERS, dump_ir, parse, source_level, typed_facts
from ..language.validation import validated_closure
from ..lexical import ID, POSITIVE
from ..logic.proofs.prover import Prover
from ..math.symbolic import INT, operands
from ..presentation.rendering import ADJECTIVES, RELATIONAL_VERBS, complement

if TYPE_CHECKING:
    import z3  # type: ignore[import-untyped]

# SECTION: CONSTANTS


ADJECTIVE = '(?:' + '|'.join(sorted(ADJECTIVES)) + ')'
ARTICLE = r'(?:(?:a|an) )?'
MATH = [
    (rf'({INT}) is greater than ({INT})', '{} > {}'),
    (rf'({INT}) is less than ({INT})', '{1} > {0}'),
    (rf'({INT}) is divisible by ({POSITIVE})', '{1} ∣ {0}'),
    (rf'({POSITIVE}) divides ({INT})', '{} ∣ {}'),
    (rf'({INT}) belongs to ({ID})', '{} ∈ {}'),
    (rf'({INT}) is an element of ({ID})', '{} ∈ {}'),
    (rf'({ID}) is a subset of ({ID})', '{} ⊆ {}'),
    (rf'({INT}) is (?:an )?even(?: integer)?', 'Even({})'),
    (rf'({INT}) is (?:a )?prime(?: number)?', 'Prime({})'),
]
THIRD_PERSON = {base: verb for verb, base in RELATIONAL_VERBS.items()}
WORDS = {'only if': '⇒', 'if': '⇒', 'if and only if': '⇔', 'or': '∨', 'and': '∧'}


# !SECTION


# SECTION: FUNCTIONS


def analyze(
    text: str,
) -> list[dict[str, Any]]:
    """
    Group the sentences and their evidence in reading order.

    Parameters
    ----------
    text : str
        Source text to interpret.

    Returns
    -------
    list
        Statement records in source order.

    Raises
    ------
    ValueError
        If a statement lacks a terminator or cannot be interpreted.
    """
    if not text.strip().endswith(('.', '?')):
        raise ValueError('end each statement with a period')
    named: set[str] = set()
    records = []
    for number, raw in enumerate(re.findall(r'[^.?]*[.?]', text), 1):
        s = ' '.join(raw[:-1].split())
        goal = raw.endswith('?') or s.lower().startswith('prove that ')
        if raw.endswith('?'):
            try:
                s = question(s)
            except ValueError as exc:
                raise ValueError(f'sentence {number}: {exc}: {s}') from None
        elif goal:
            s = s[11:]
        ref = None
        if m := re.match(r'(he|she|it|they)\b', s, re.I):
            if len(named) != 1 or m[1].lower() == 'they':
                raise ValueError(
                    f'sentence {number}: clarification required for {m[1]}. Name one individual. Candidates: {', '.join(sorted(named)) or 'none'}',
                )
            ref = next(iter(named))
            s = ref + s[m.end() :]
        try:
            op, a, b = statement(s)
        except ValueError as exc:
            raise ValueError(f'sentence {number}: {exc}: {s}') from None
        tentative = op in ('possible', 'likely')
        if goal and tentative:
            raise ValueError('tentative claims cannot be goals')
        if op in (
            'fact',
            'relation',
            'deny_relation',
            'negative',
            'xor',
            'or',
            'possible',
            'likely',
        ) and a.lower() in {
            'i',
            'we',
            'you',
            'someone',
            'something',
            'nobody',
            'everyone',
            'everybody',
            'somebody',
            'anyone',
            'one',
            'this',
            'that',
            'there',
        }:
            raise ValueError(
                f'sentence {number}: clarification required. Use a named individual.',
            )
        if not goal and op in ('fact', 'negative', 'xor', 'or', 'possible', 'likely'):
            named.add(a)
        if not goal and op in ('relation', 'deny_relation'):
            named.update((a, b[1]))
        records.append(
            dict(
                sentence=number,
                text=raw.strip(),
                status='goal'
                if goal
                else 'tentative'
                if tentative
                else 'contextual'
                if ref
                else 'explicit',
                referent=ref,
                statement=(op, a, b),
            ),
        )
    return records


def command(
    argv: list[str],
) -> int:
    """
    Run the controlled English command.

    Parameters
    ----------
    argv : list[str]
        Command-line arguments following the command name.

    Returns
    -------
    int
        Process exit status, with zero indicating success.
    """
    import argparse
    import json
    import sys

    parser = argparse.ArgumentParser(prog='model ' + argv[0])
    parser.add_argument('file', type=Path)
    compare = argv[0] == 'equivalent'
    if compare:
        parser.add_argument('other', type=Path)
    else:
        parser.add_argument('--name', default='Example')
        parser.add_argument('--report', action='store_true')
        parser.add_argument(
            '--temporal',
            action='store_true',
            help='translate dated roles',
        )
        parser.add_argument('--today', help='reference day for currently (YYYY-MM-DD)')
    args = parser.parse_args(argv[1:])

    def read(
        p: Path,
    ) -> str:
        """
        Read the selected file or standard input.

        Parameters
        ----------
        p : Path
            Input path, with a dash denoting standard input.

        Returns
        -------
        str
            Decoded passage text.
        """
        return sys.stdin.read() if str(p) == '-' else p.read_text(encoding='utf8')

    result: object
    try:
        if compare:
            if str(args.file) == str(args.other) == '-':
                parser.error('only one file may be stdin')
            result = equivalent(read(args.file), read(args.other))
        else:
            text = read(args.file)
            if (
                args.temporal
                or args.today
                or re.search(r'\b(?:was|became|is currently)\b', text, re.I)
            ):
                from .time import compile_time

                report = compile_time(text, args.name, args.today)
            else:
                report = compile_passage(text, args.name)
            result = report if args.report else report['model']
        print(
            result
            if isinstance(result, str)
            else json.dumps(result, ensure_ascii=False, indent=2),
        )
        return 0
    except (OSError, ValueError, RecursionError) as exc:
        print(str(exc), file=sys.stderr)
        return 2


def compile_passage(
    text: str,
    name: str = 'Example',
) -> dict[str, object]:
    """
    Compile a controlled passage into MODEL.

    Parameters
    ----------
    text : str
        Controlled-language sentences to compile.
    name : str, optional
        Identifier for the generated ontology.

    Returns
    -------
    dict[str, object]
        Generated ontology and source records.

    Raises
    ------
    ValueError
        If the input or requested ontology name is invalid.
    """
    records = analyze(text)
    source = render(records, name)
    _, facts, rules, _ = parse(source)
    proof, _ = validated_closure(facts, rules)
    Prover(facts, rules).consistent()
    derived = [
        dict(status='derived', atom=a, rule=r, premises=p)
        for a, (r, p) in proof.items()
        if p
    ]
    return dict(records=records, derived=derived, model=source)


def concept(
    word: str,
    plural: bool = False,
) -> str:
    """
    Normalize a singular or plural noun to a class name.

    Parameters
    ----------
    word : str
        Word from the controlled vocabulary.
    plural : bool, optional
        Whether the input denotes a plural noun.

    Returns
    -------
    str
        Capitalized class identifier.

    Raises
    ------
    ValueError
        If the word has no valid class name.
    """
    if plural and word.lower() not in ADJECTIVES:
        special = {
            'people': 'person',
            'children': 'child',
            'men': 'man',
            'women': 'woman',
            'mice': 'mouse',
            'geese': 'goose',
            'teeth': 'tooth',
            'feet': 'foot',
            'oxen': 'ox',
            'wolves': 'wolf',
            'leaves': 'leaf',
            'knives': 'knife',
        }
        if word.lower() in special:
            word = special[word.lower()]
        elif word.endswith('ies'):
            word = word[:-3] + 'y'
        elif word.endswith(('sses', 'xes', 'ches', 'shes')):
            word = word[:-2]
        elif word.endswith('s') and not word.endswith(('ss', 'us', 'is')):
            word = word[:-1]
    if not word:
        raise ValueError('empty class name')
    return word[0].upper() + word[1:]


def decode(
    source: str,
    path: Path | None = None,
) -> str:
    """
    Recover controlled English for a passage.

    Parameters
    ----------
    source : str
        MODEL ontology text including its language header.
    path : Path, optional
        Location of the source for resolving imports.

    Returns
    -------
    str
        English text for the supported fragment.

    Raises
    ------
    ValueError
        If the source cannot be rendered without loss.
    """
    program = parse(source, path)
    name, facts, rules, commands = program
    facts = typed_facts(facts, 'expected a typed ontology', 'schema')
    header = facts.schema.get('version')
    if header not in CURRENT_HEADERS and source_level(header) != 18:
        raise ValueError('expected a typed ontology')
    lines = []
    for r in rules:
        if not r.name.startswith(name + '.is_a('):
            raise ValueError('unsupported advanced rule')
        lines.append(f'Every {short(r.body[0][2])} is {complement(short(r.head[2]))}')
    for p, x, y in facts:
        if p != 'isa':
            raise ValueError('unsupported advanced predicate')
        lines.append(f'{short(x)} is {complement(short(y))}')
    for level, x, y in facts.schema['uncertain'].values():
        lines.append(
            f'{short(x)} {'may be' if level == 'possible' else 'is probably'} {complement(short(y))}',
        )
    for kind, _, expr in facts.schema['formulas']:
        try:
            line = say(expr)
        except (IndexError, KeyError, TypeError, AttributeError):
            raise ValueError('outside advanced English') from None
        lines.append(('Prove that ' if kind == 'theorem' else '') + line)
    for cmd in commands:
        if cmd[0] == 'prove' and short(cmd[1][0]) in RELATIONAL_VERBS:
            lines.append('Prove that ' + say(('atom', *cmd[1])))
            continue
        if cmd[0] != 'prove' or cmd[1][0] != 'isa':
            raise ValueError('unsupported proof request')
        _, subject, concept = cmd[1]
        lines.append(f'Prove that {short(subject)} is {complement(short(concept))}')
    english = '\n'.join(re.sub(r'\ba (?=[AEIOU])', 'an ', s) + '.' for s in lines)
    model = compile_passage(english, name)['model']
    if not isinstance(model, str) or dump_ir(parse(model)) != dump_ir(program):
        raise ValueError('advanced English cannot preserve this program')
    return english


def equivalent(
    left: str,
    right: str,
) -> dict[str, object]:
    """
    Compare two passages by checking both entailment directions.

    Parameters
    ----------
    left : str
        First passage.
    right : str
        Second passage.

    Returns
    -------
    dict[str, object]
        Comparison result, explanation, and individual checks.

    Raises
    ------
    ValueError
        If either input contains tentative statements or goals.
    """
    import z3

    types: dict[str, str] = {}

    def side(
        text: str,
    ) -> z3.BoolRef:
        """
        Compile one side of the equivalence check into a conjunction.

        Parameters
        ----------
        text : str
            Source text to interpret.

        Returns
        -------
        z3.ExprRef
            Conjunction of premises for this side.

        Raises
        ------
        ValueError
            If the passage cannot be compared as a set of assertions.
        """
        records = analyze(text)
        if any(r['status'] in ('tentative', 'goal') for r in records):
            raise ValueError(
                'comparison requires assertions without tentative statements or goals',
            )
        _, facts, rules, _ = parse(render(records, 'Comparison'))
        facts = typed_facts(facts, 'expected a typed ontology')
        p = Prover(facts, rules)
        for symbol, kind in facts.module.symbols.items():
            if types.setdefault(symbol, kind) != kind:
                raise ValueError('incompatible symbol types')

        for _, _, expr in facts.schema['formulas']:
            if expr[0] == 'symbolic':
                for t, kind in operands(expr):
                    if '.' in t and types.setdefault(short(t), kind) != kind:
                        raise ValueError('incompatible symbol types')
        return z3.And(*p.premises)

    try:
        a, b = side(left), side(right)
    except ValueError as exc:
        return dict(result='UNKNOWN', reason=str(exc))
    checks = {}
    for label, q in (
        ('left', a),
        ('right', b),
        ('left_without_right', z3.And(a, z3.Not(b))),
        ('right_without_left', z3.And(b, z3.Not(a))),
        ('both', z3.And(a, b)),
    ):
        solver = z3.Solver()
        solver.set(timeout=3000)
        solver.add(q)
        status = solver.check()
        checks[label] = dict(status=str(status))
        if status == z3.unknown:
            return dict(result='UNKNOWN', reason=solver.reason_unknown(), checks=checks)
        if status == z3.sat and label not in ('left', 'right'):
            checks[label]['witness'] = str(solver.model())
        if status == z3.unsat and label in ('left', 'right'):
            return dict(
                result='UNKNOWN',
                reason=f'{label} is internally inconsistent',
                checks=checks,
            )
    ab = checks['left_without_right']['status'] == 'unsat'
    ba = checks['right_without_left']['status'] == 'unsat'
    result = (
        'EQUIVALENT'
        if ab and ba
        else 'IMPLIES'
        if ab
        else 'IMPLIED_BY'
        if ba
        else 'CONTRADICTORY'
        if checks['both']['status'] == 'unsat'
        else 'INDEPENDENT'
    )
    explanations = {
        'EQUIVALENT': 'Neither statement can be true without the other.',
        'IMPLIES': 'The left entails the right. The right_without_left witness disproves the converse.',
        'IMPLIED_BY': 'The right entails the left. The left_without_right witness disproves the converse.',
        'CONTRADICTORY': 'Each side has a model, but no model satisfies both.',
        'INDEPENDENT': 'The statements can hold together. Each can also hold without the other.',
    }
    return dict(result=result, explanation=explanations[result], checks=checks)


def expression(
    op: str,
    a: str,
    b: str | tuple[str, str],
) -> str:
    """
    Translate a quantified relation into MODEL syntax.

    Parameters
    ----------
    op : str
        Operation or operator to apply.
    a : str
        Subject or symbolic assertion.
    b : str or tuple
        Predicate name or pair of alternatives.

    Returns
    -------
    str
        Formula with the requested quantifier.
    """
    if op == 'symbolic':
        return a
    if op in ('fact', 'negative'):
        return ('¬' if op == 'negative' else '') + f'{b}({a})'
    if op in ('or', 'xor'):
        x, y = (f'{c}({a})' for c in b)
        return f'({x} ∨ {y})' + (f' ∧ ¬({x} ∧ {y})' if op == 'xor' else '')
    x, y = f'{a}(?x)', f'{b}(?x)'
    return {
        'all': f'∀ ?x. {x} ⇒ {y}',
        'none': f'∀ ?x. {x} ⇒ ¬{y}',
        'some': f'∃ ?x. {x} ∧ {y}',
        'exception': f'∃ ?x. {x} ∧ ¬{y}',
        'iff': f'∀ ?x. {x} ⇔ {y}',
    }[op]


def question(
    text: str,
) -> str:
    """
    Convert a supported question to declarative word order.

    Parameters
    ----------
    text : str
        Question without its final question mark.

    Returns
    -------
    str
        Assertion for the statement parser.

    Raises
    ------
    ValueError
        If the question has no supported reading.
    """
    match = partial(re.fullmatch, string=text, flags=re.I | re.ASCII)
    if m := match(rf'Is every ({ADJECTIVE}) thing an? ({ID})'):
        return f'Every {m[1]} is a {m[2]}'
    if m := match(rf'Is every ({ID}) (an? {ID}|{ADJECTIVE})'):
        return f'Every {m[1]} is {m[2]}'
    if m := match(rf'Is ({ID}) ((?:not )?(?:an? {ID}|{ADJECTIVE}))'):
        return f'{m[1]} is {m[2]}'
    if m := match(rf'Does ({ID}) (not )?({ID}) ({ID})'):
        base = m[3].lower()
        if base in THIRD_PERSON:
            verb = 'does not ' + base if m[2] else THIRD_PERSON[base]
            return f'{m[1]} {verb} {m[4]}'
    raise ValueError('unsupported English question')


def render(
    records: list[dict[str, Any]],
    name: str,
) -> str:
    """
    Assemble an ontology from the analyzed statements.

    Parameters
    ----------
    records : sequence
        Analyzed statements in source order.
    name : str
        Identifier to look up or declare.

    Returns
    -------
    str
        Complete native ontology text.

    Raises
    ------
    ValueError
        If the ontology name or statement sequence is invalid.
    """
    if not re.fullmatch(ID, name):
        raise ValueError('invalid ontology name')
    parents: defaultdict[str, set[str]] = defaultdict(set)
    individuals: set[str] = set()
    relations: set[str] = set()
    blocks = defaultdict(list)
    for goal, (op, a, b) in sorted(
        {(r['status'] == 'goal', r['statement']) for r in records},
    ):
        if op in ('relation', 'deny_relation'):
            verb, obj = b
            relations.add(verb)
            individuals.update((a, obj))
            sign = '¬' if op == 'deny_relation' else ''
            if goal and not sign:
                blocks['prove'].append(f'- {a} has_a {verb} {obj}')
            else:
                section = 'theorems' if goal else 'axioms'
                label = f'{section}_{len(blocks[section]) + 1}'
                blocks[section].append(f'{label}: {sign}{verb}({a}, {obj})')
            continue
        if op in ('fact', 'negative', 'likely', 'possible', 'or', 'xor'):
            individuals.add(a)
            for c in b if isinstance(b, tuple) else (b,):
                parents[c]
        elif op != 'symbolic':
            parents[a]
            parents[b]
        if op == 'all' and not goal:
            parents[a].add(b)
        elif op == 'fact':
            blocks['prove' if goal else 'facts'].append(f'- {a} instance_of {b}')
        else:
            if op in ('possible', 'likely'):
                section, value = 'uncertain', f'{op} {a} is_a {b}'
            else:
                section = (
                    ('goals' if goal else 'constraints')
                    if op == 'symbolic'
                    else ('theorems' if goal else 'axioms')
                )
                value = expression(op, a, b)
            blocks[section].append(f'{section}_{len(blocks[section]) + 1}: {value}')
    lines = [f'ontology: {name}', 'version: 1', '']
    if relations:
        if 'EnglishEntity' in parents or 'EnglishEntity' in individuals:
            raise ValueError('EnglishEntity is reserved for relational verbs')
        parents['EnglishEntity']
    if parents:
        lines.append('classes:')
        for c, ps in sorted(parents.items()):
            if not ps:
                lines.append('  - ' + c)
            else:
                lines.extend(
                    [
                        f'  {c}:',
                        '    is: '
                        + (
                            next(iter(ps))
                            if len(ps) == 1
                            else '[' + ', '.join(sorted(ps)) + ']'
                        ),
                    ],
                )
    if relations:
        lines.append('relations:')
        for verb in sorted(relations):
            lines.extend(
                [f'  {verb}:', '    domain: EnglishEntity', '    range: EnglishEntity'],
            )
    if individuals:
        blocks['individuals'] = ['- ' + n for n in sorted(individuals)]
    for key in (
        'individuals',
        'facts',
        'uncertain',
        'axioms',
        'constraints',
        'prove',
        'theorems',
        'goals',
    ):
        if blocks[key]:
            lines.extend([key + ':', *('  ' + line for line in blocks[key])])
    return '\n'.join(lines)


def say(
    tree: tuple[Any, ...],
) -> str:
    """
    Render a supported formula in controlled English.

    Parameters
    ----------
    tree : tuple
        Parsed expression with its operator and operands.

    Returns
    -------
    str
        English clause with its logical scope preserved.

    Raises
    ------
    ValueError
        If the formula has no supported English rendering.
    """
    if tree[0] == 'symbolic':
        _, op, *args = tree
        return {
            'gt': '{} is greater than {}',
            'divides': '{} divides {}',
            'member': '{} belongs to {}',
            'subset': '{} is a subset of {}',
            'even': '{} is an even integer',
            'prime': '{} is a prime number',
            'prop': '{}',
            'not': 'Not {}',
            '⇒': '{} only if {}',
            '⇔': '{} if and only if {}',
            '∨': 'Either {} or {}',
            '⊕': 'Either {} or {}, but not both',
            '∧': '{} and {}',
        }[op].format(*map(short, args))
    match tree:
        case ('atom', p, x, y) if short(p) in RELATIONAL_VERBS:
            return f'{short(x)} {short(p)} {short(y)}'
        case ('¬', ('atom', p, x, y)) if short(p) in RELATIONAL_VERBS:
            return f'{short(x)} does not {RELATIONAL_VERBS[short(p)]} {short(y)}'
        case ('¬', ('atom', 'isa', x, c)):
            return f'{short(x)} is not {complement(short(c))}'
        case (q, ('?x',), (link, ('atom', 'isa', '?x', x), right)) if q in ('∀', '∃'):
            neg = right[0] == '¬'
            y = short((right[1] if neg else right)[3])
            x = short(x)
            if link == '⇔':
                return (
                    f'Something is {complement(x)} if and only if it is {complement(y)}'
                )
            prefix = {
                ('∀', False): 'Every',
                ('∀', True): 'No',
                ('∃', False): 'Some',
                ('∃', True): 'Not every',
            }[q, neg]
            return f'{prefix} {x} is {complement(y)}'
        case ('∨', ('atom', 'isa', a, x), ('atom', 'isa', _, y)):
            return (
                f'{short(a)} is either {complement(short(x))} or {complement(short(y))}'
            )
        case ('∧', ('∨', _, _) as clause, _):
            return say(clause) + ', but not both'
    raise ValueError('unsupported formula in advanced English')


def short(
    symbol: str,
) -> str:
    """
    Strip the namespace from a symbol.

    Parameters
    ----------
    symbol : str
        Declared identifier or unit symbol.

    Returns
    -------
    str
        Unqualified symbol.
    """
    return symbol.rsplit('.', 1)[-1]


def statement(
    s: str,
) -> tuple[str, str, str | tuple[str, str]]:
    """
    Classify a sentence and extract its logical operands.

    Parameters
    ----------
    s : str
        Source text to interpret.

    Returns
    -------
    tuple
        Statement kind and its operands.

    Raises
    ------
    ValueError
        If the sentence falls outside the supported English syntax.
    """

    match = partial(re.fullmatch, string=s, flags=re.I | re.ASCII)

    for pattern, template in MATH:
        if m := match(pattern):
            return 'symbolic', template.format(*m.groups()), ''
    if m := match(rf'(?:Every|Each) ({ID}) is {ARTICLE}({ID})'):
        return 'all', concept(m[1]), concept(m[2])
    if m := match(rf'All ({ID}) are ({ID})'):
        return 'all', concept(m[1], True), concept(m[2], True)
    if m := match(rf'An? ({ID}) is a kind of {ARTICLE}({ID})'):
        return 'all', concept(m[1]), concept(m[2])
    if m := match(rf'If something is {ARTICLE}({ID}),? then it is {ARTICLE}({ID})'):
        return 'all', concept(m[1]), concept(m[2])
    if m := match(rf'(Some|No|Not every) ({ID}) (is|are) {ARTICLE}({ID})'):
        op = {'some': 'some', 'no': 'none', 'not every': 'exception'}[m[1].lower()]
        a, b = (concept(m[i], m[3].lower() == 'are') for i in (2, 4))
        if op != 'exception':
            a, b = sorted((a, b))
        return op, a, b
    if m := match(
        rf'Something is {ARTICLE}({ID}) (only if|if|if and only if) it is {ARTICLE}({ID})',
    ):
        a, b = concept(m[1]), concept(m[3])
        if m[2].lower() == 'if':
            a, b = b, a
        if m[2].lower() == 'if and only if':
            left, right = sorted((a, b))
            return 'iff', left, right
        return 'all', a, b
    if m := match(
        rf'({ID}) (?:is|has been) (?:either )?{ARTICLE}({ID}) or {ARTICLE}({ID})(,? but not both)?',
    ):
        a, b = sorted((concept(m[2]), concept(m[3])))
        return 'xor' if m[4] else 'or', m[1], (a, b)
    if m := match(
        rf'({ID}) (may be|might be|is possibly|is probably|is not|is) {ARTICLE}({ID})',
    ):
        op = {'is': 'fact', 'is not': 'negative', 'is probably': 'likely'}.get(
            m[2].lower(),
            'possible',
        )
        return op, m[1], concept(m[3])
    if m := match(rf'(?:Either )?({ID}) or ({ID})(,? but not both)?'):
        a, b = sorted(m.groups()[:2])
        return 'symbolic', f'{a} {'⊕' if m[3] else '∨'} {b}', ''
    if m := match(rf'({ID}) (only if|if|if and only if|and) ({ID})'):
        a, op, b = m[1], m[2].lower(), m[3]
        if op == 'if':
            a, b = b, a
        if op in ('and', 'if and only if'):
            a, b = sorted((a, b))
        return 'symbolic', f'{a} {WORDS[op]} {b}', ''
    if m := match(rf'Not ({ID})'):
        return 'symbolic', '¬' + m[1], ''
    if m := match(rf'({ID}) (does not )?({ID}) ({ID})'):
        verb = m[3].lower()
        if m[4].lower() in {'he', 'she', 'it', 'they', 'him', 'her', 'them'}:
            raise ValueError('name the object explicitly')
        if m[2] and verb in THIRD_PERSON:
            return 'deny_relation', m[1], (THIRD_PERSON[verb], m[4])
        if not m[2] and verb in RELATIONAL_VERBS:
            return 'relation', m[1], (verb, m[4])
    if re.fullmatch('[A-Z]', s):
        return 'symbolic', s, ''
    raise ValueError('unsupported English statement')


# !SECTION
