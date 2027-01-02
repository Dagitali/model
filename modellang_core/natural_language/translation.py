"""
:mod:`modellang_core.natural_language.translation` module.

Compile, render, compare, and review controlled passages.
"""

from __future__ import annotations

import json
import re
from collections.abc import Callable
from functools import partial
from pathlib import Path
from typing import TYPE_CHECKING, TypedDict

from ..language.source import CURRENT_HEADERS, tree
from ..language.syntax import Facts, append_section, parse, serialize
from ..language.validation import validated_closure
from ..lexical import ID
from ..logic.proofs.prover import Prover
from ..ontology.vocabulary import clean
from .lexicon import Lexicon, Statement, dictionary, local_name
from .semantics import (
    approved_proposals,
    canonical,
    check_proposal,
    parse_sentence,
    read,
    say,
)
from .semantics import is_sentence_line as is_sentence_line

if TYPE_CHECKING:
    from ..language.records import Module
    from ..logic.horn import Program

# SECTION: PROTECTED CONSTANTS


_SEMANTIC_TEMPLATES = {
    'en': (
        'Bea might be a teacher.',
        'Every student except Bea is a teacher.',
        'A occurs before B.',
    ),
    'es': (
        'Bea podría ser un docente.',
        'Cada estudiante excepto Bea es un docente.',
        'A ocurre antes de B.',
    ),
}
_TEMPLATES = {
    'en': (
        'Every square is a rectangle.',
        'S is a square.',
        'S has 4 sides.',
        'Is S a rectangle?',
        'No square is a circle.',
    ),
    'es': (
        'Cada cuadrado es un rectángulo.',
        'S es un cuadrado.',
        'S tiene 4 lados.',
        '¿Es S un rectángulo?',
        'Ningún cuadrado es un círculo.',
    ),
}


# !SECTION


# SECTION: PROTECTED TYPED DICTIONARIES


class _Proposal(TypedDict):
    """Keep the original wording beside its checked interpretation."""

    number: int
    original: str
    proposal: str
    normalized: list[str]


# !SECTION


# SECTION: PROTECTED FUNCTIONS


def _render(
    items: list[Statement],
    lex: Lexicon,
    name: str,
    semantic: bool,
    claim: Statement | None = None,
) -> str:
    """
    Render resolved statements with an optional separate proof obligation.

    Parameters
    ----------
    items : list of Statement
        Resolved statements for the ontology.
    lex : Lexicon
        Vocabulary supplying labels and signatures.
    name : str
        Ontology identifier.
    semantic : bool
        Enable the semantic temporal profile.
    claim : Statement or None, optional
        Translation to emit only as a proof request or theorem.

    Returns
    -------
    str
        Generated source awaiting parsing and consistency checks.

    Raises
    ------
    ValueError
        If the ontology or proof obligation is invalid.
    """
    if not re.fullmatch(ID, name):
        raise ValueError('invalid ontology name')
    m = lex.module
    people: set[str] = set()
    classes: set[str] = set()
    roles: set[str] = set()
    pending: list[str] = []
    rules: list[str] = []
    facts: list[str] = []
    axioms: list[str] = []
    goals: list[str] = []
    proofs: list[str] = []
    rows = items if claim is None else [*items, claim]
    for index, (mode, x, p, y) in enumerate(rows):
        is_goal = index == len(items)
        # Axioms and the withheld theorem share a formula namespace.
        ordinal = len(axioms) + 1
        formulas = goals if is_goal else axioms
        if is_goal:
            if mode == 'all' and p != 'isa':
                raise ValueError('expected a class inclusion claim')
            mode = {'fact': 'ask', 'all': 'ask_all'}.get(mode, mode)
        universal = mode in (
            'all',
            'none',
            'some',
            'ask_all',
            'some_not',
        ) or mode.startswith('except:')
        if mode == 'distinct':
            people.update((x, y))
            formulas.append(f'distinct_{ordinal}: {x} ≠ {y}')
            continue
        (classes if universal else people).add(x)
        if p == 'isa':
            classes.add(y)
            value = 'is_a ' + y
        else:
            roles.add(p)
            value = f'has_a {p} {y}'
            sig = m.signatures[m.namespace + '.' + p]
            classes.add(local_name(sig.domain))
            if sig.kind == 'relation':
                classes.add(local_name(sig.range))
                people.add(y)
        if mode in ('possible', 'likely'):
            pending.append(f'claim_{len(pending) + 1}: {mode} {x} is_a {y}')
        elif mode.startswith('except:'):
            excluded = mode.split(':')[1]
            people.add(excluded)
            formulas.append(
                f'exception_{ordinal}: ∀ ?x. ({x}(?x) ∧ ?x ≠ {excluded}) ⇒ {y}(?x)',
            )
        elif mode == 'deny_rel':
            formulas.append(f'denial_{ordinal}: ¬{p}({x},{y})')
        elif mode == 'some_not':
            formulas.append(f'counterexample_{ordinal}: ∃ ?x. {x}(?x) ∧ ¬{y}(?x)')
        elif mode == 'some':
            formulas.append(f'witness_{ordinal}: ∃ ?x. {x}(?x) ∧ {y}(?x)')
        elif mode == 'ask_all':
            goals.append(f'question_{len(goals) + 1}: ∀ ?x. {x}(?x) ⇒ {y}(?x)')
        elif mode in ('none', 'deny'):
            atom = f'∀ ?x. {x}(?x) ⇒ ¬{y}(?x)' if universal else f'¬{y}({x})'
            formulas.append(f'negative_{ordinal}: {atom}')
        elif universal:
            rules.append(f'english_{len(rules) + 1}: ?x is_a {x} ⇒ ?x {value}')
        else:
            (proofs if mode == 'ask' else facts).append(f'- {x} {value}')
    if semantic and 'before' in roles and lex.kinds.get('before') == 'relation':
        rules.append('temporal_order: ?x before ?y ∧ ?y before ?z ⇒ ?x before ?z')
        axioms.append('strict_time: ∀ ?x. ¬before(?x,?x)')
    out = [f'ontology: {name}', 'version: 1']

    section = partial(append_section, out)
    section('classes', ['- ' + c for c in sorted(classes)])
    section('individuals', ['- ' + x for x in sorted(people)])
    for kind in ('attribute', 'relation'):
        lines = []
        for role in sorted(roles):
            sig = m.signatures[m.namespace + '.' + role]
            if sig.kind != kind:
                continue
            hi = '*' if sig.maximum is None else str(sig.maximum)
            lines.extend(
                [
                    role + ':',
                    '  domain: ' + local_name(sig.domain),
                    '  range: ' + local_name(sig.range),
                    f'  cardinality: {sig.minimum}..{hi}',
                ],
            )
        section(kind + 's', lines)
    labels = []
    for symbol in sorted((classes | people | roles) & m.labels.keys()):
        labels.append(symbol + ':')
        labels.extend(
            f'  {locale}: {' | '.join(words)}'
            for locale, words in sorted(m.labels[symbol].items())
        )
    section('vocabulary', labels)
    section('uncertain', pending)
    section('rules', rules)
    section('facts', facts)
    section('axioms', axioms)
    section('theorems', goals)
    section('proofs', proofs)
    return '\n'.join(out)


# !SECTION


# SECTION: FUNCTIONS


def adapter(
    path: Path,
) -> Callable[[dict[str, object]], object]:
    """
    Prepare an external translation adapter for JSON requests.

    Parameters
    ----------
    path : Path
        Local adapter executable or script.

    Returns
    -------
    callable
        Function accepting one structured request.

    Raises
    ------
    ValueError
        If the path does not identify a trusted adapter.
    """
    import subprocess
    import sys

    target = Path(path).resolve(strict=True)
    if not target.is_file():
        raise ValueError('expected a trusted adapter file')

    def send(
        payload: dict[str, object],
    ) -> object:
        """
        Send one JSON request and decode the adapter response.

        Parameters
        ----------
        payload : dict
            Structured request or proof data.

        Returns
        -------
        object
            Decoded JSON reply for validation by the caller.

        Raises
        ------
        ValueError
            If the adapter times out or returns an invalid response.
        """
        cmd = [str(target)]
        if target.suffix == '.py':
            cmd.insert(0, sys.executable)
        try:
            proc = subprocess.run(
                cmd,
                input=json.dumps(payload, ensure_ascii=False),
                capture_output=True,
                encoding='utf-8',
                timeout=60,
                check=False,
            )
        except subprocess.TimeoutExpired:
            raise ValueError('adapter timed out') from None
        if proc.returncode:
            raise ValueError(f'adapter failed with exit code {proc.returncode}')
        return json.loads(proc.stdout)

    return send


def compare(
    left: str,
    right: str,
    lang: str = 'en',
    to: str | None = None,
    vocab: str | Path | None = None,
) -> dict[str, object]:
    """
    Compare normalized statement sets across languages.

    Parameters
    ----------
    left : str
        First passage.
    right : str
        Second passage.
    lang : str
        Language code for the input vocabulary.
    to : str, optional
        Language of the second passage. Defaults to lang.
    vocab : str or Path, optional
        Vocabulary file. Omit to use the bundled vocabulary.

    Returns
    -------
    dict[str, object]
        Equivalence flag and statements unique to either side.

    Raises
    ------
    ValueError
        If either passage cannot be normalized.
    """
    lex = dictionary(vocab, lang)
    _, first = compile_passage(left, lex, semantic=True)
    other = Lexicon(lex.module, to) if to and to != lang else lex
    _, second = compile_passage(right, other, semantic=True)
    a, b = set(first), set(second)
    return dict(equivalent=a == b, only_left=sorted(a - b), only_right=sorted(b - a))


def compile_passage(
    source: str,
    lex: Lexicon,
    name: str = 'Example',
    table: bool = False,
    *,
    semantic: bool = False,
) -> tuple[str, list[Statement]]:
    """
    Compile a passage and retain its resolved statements for comparison.

    Parameters
    ----------
    source : str
        Controlled passage.
    lex : Lexicon
        Vocabulary shared by all stages of the request.
    name : str, optional
        Ontology identifier.
    table : bool, optional
        Serialize facts as tables.
    semantic : bool, optional
        Resolve discourse references before compilation.

    Returns
    -------
    tuple
        Checked ontology and the ordered statements that produced it.

    Raises
    ------
    ValueError
        If the name, passage, or generated ontology is invalid.
    """
    items = read(source, lex) if semantic else statements(source, lex)
    formatted = _render(items, lex, name, semantic)
    try:
        formatted = serialize(parse(formatted), table)
        validate_program(parse(formatted))
    except ValueError as exc:
        from ..language.diagnostics import SourceError

        raise SourceError('<generated>', formatted, str(exc)) from None
    return formatted, items


def compile_text(
    source: str,
    lang: str = 'en',
    name: str = 'Example',
    vocab: str | Path | None = None,
    table: bool = False,
    *,
    semantic: bool = False,
) -> str:
    """
    Compile controlled language against a vocabulary.

    Parameters
    ----------
    source : str
        Passage to compile.
    lang : str
        Language code for the input vocabulary.
    name : str, optional
        Identifier for the generated ontology.
    vocab : str or Path, optional
        Vocabulary file. Omit to use the bundled vocabulary.
    table : bool, optional
        Prefer a tabular representation.
    semantic : bool, optional
        Enable discourse resolution and semantic templates.

    Returns
    -------
    str
        Checked MODEL source.

    Raises
    ------
    ValueError
        If parsing or vocabulary lookup fails.
    """
    ontology, _ = compile_passage(
        source,
        dictionary(vocab, lang),
        name,
        table,
        semantic=semantic,
    )
    return ontology


def normalize(
    source: str,
    lang: str = 'en',
    vocab: str | Path | None = None,
) -> list[list[str]]:
    """
    Resolve discourse and validate a controlled passage.

    Parameters
    ----------
    source : str
        Text to normalize.
    lang : str
        Language code for the input vocabulary.
    vocab : str or Path, optional
        Vocabulary file. Omit to use the bundled vocabulary.

    Returns
    -------
    list[list[str]]
        Normalized statement tokens.

    Raises
    ------
    ValueError
        If discourse or vocabulary resolution fails.
    """
    _, items = compile_passage(source, dictionary(vocab, lang), semantic=True)
    return [list(t) for t in items]


def recover(
    source: str,
    path: Path | None = None,
) -> tuple[Module, set[Statement]]:
    """
    Recover the module and its translatable statements.

    Parameters
    ----------
    source : str
        Source text to interpret.
    path : Path, optional
        Location of the source or artifact.

    Returns
    -------
    tuple
        Owning module and recovered statements.

    Raises
    ------
    ValueError
        If the program cannot be rendered without losing information.
    """
    allowed = {
        'ontology',
        'version',
        'namespace',
        'uncertain',
        'classes',
        'individuals',
        'attributes',
        'relations',
        'vocabulary',
        'is_a',
        'has_a',
        'instances',
        'properties',
        'facts',
        'proofs',
        'rules',
        'axioms',
        'theorems',
    }
    for k, _, node in tree(source).mapping():
        node.check(
            re.split(r'[\[{]', k)[0] in allowed,
            f'{k} exceeds the translation subset',
        )
    program = parse(source, path)
    _, facts, _, _ = program
    if (
        not isinstance(facts, Facts)
        or not hasattr(facts, 'module')
        or (not facts.module.labels and facts.module.minor < 11)
    ):
        raise ValueError('expected an ontology with vocabulary labels')
    module = facts.module
    validate_program(program)
    _, local, rules, commands = module.program
    items: set[Statement] = {('fact', x, p, y) for p, x, y in local}
    before = module.signatures.get(f'{module.namespace}.before')
    timed = module.minor >= 11 and before is not None and before.kind == 'relation'
    order_rule = order_axiom = False
    for r in rules:
        if (
            timed
            and r.body == (('before', '?x', '?y'), ('before', '?y', '?z'))
            and r.head == ('before', '?x', '?z')
        ):
            order_rule = True
            continue
        p, x, y = r.head
        if (
            len(r.body) != 1
            or r.body[0][:2] != ('isa', x)
            or not x.startswith('?')
            or y.startswith('?')
        ):
            raise ValueError(f'unsupported translation rule {r.name}')
        if (
            p != 'isa'
            and module.signatures[module.namespace + '.' + p].kind != 'attribute'
        ):
            raise ValueError('universal relations exceed the translation subset')
        items.add(('all', r.body[0][2], p, y))
    for command in commands:
        if command[0] != 'prove':
            raise ValueError('only ground questions can be translated')
        p, x, y = command[1]
        items.add(('ask', x, p, y))

    for mode, x, y in facts.schema.get('uncertain', {}).values():
        items.add((mode, local_name(x), 'isa', local_name(y)))
    for kind, label, t in module.formulas:
        match t:
            case ('≠', x, y) if (
                kind == 'axiom' and module.minor >= 11 and '.' in x and '.' in y
            ):
                a, b = sorted([local_name(x), local_name(y)])
                items.add(('distinct', a, 'neq', b))
            case ('∀', (v,), ('¬', ('atom', p, a, b))) if (
                timed
                and v == a == b
                and p == module.namespace + '.before'
                and kind == 'axiom'
            ):
                order_axiom = True
            case ('∀', (v,), ('⇒', ('atom', 'isa', a, x), ('atom', 'isa', b, y))) if (
                v == a == b and kind == 'theorem'
            ):
                items.add(('ask_all', local_name(x), 'isa', local_name(y)))
            case ('∃', (v,), ('∧', ('atom', 'isa', a, x), ('atom', 'isa', b, y))) if (
                v == a == b and kind == 'axiom'
            ):
                items.add(('some', local_name(x), 'isa', local_name(y)))
            case ('¬', ('atom', 'isa', x, y)) if kind == 'axiom':
                items.add(('deny', local_name(x), 'isa', local_name(y)))
            case (
                '∀',
                (v,),
                ('⇒', ('atom', 'isa', a, x), ('¬', ('atom', 'isa', b, y))),
            ) if v == a == b and kind == 'axiom':
                items.add(('none', local_name(x), 'isa', local_name(y)))
            case (
                '∃',
                (v,),
                ('∧', ('atom', 'isa', a, x), ('¬', ('atom', 'isa', b, y))),
            ) if v == a == b and kind == 'axiom':
                items.add(('some_not', local_name(x), 'isa', local_name(y)))
            case (
                '∀',
                (v,),
                ('⇒', ('∧', ('atom', 'isa', a, x), ('≠', b, e)), ('atom', 'isa', c, y)),
            ) if v == a == b == c and kind == 'axiom' and not e.startswith('?'):
                items.add(
                    ('except:' + local_name(e), local_name(x), 'isa', local_name(y)),
                )
            case ('¬', ('atom', p, x, y)) if (
                kind == 'axiom' and module.signatures[p].kind == 'relation'
            ):
                items.add(('deny_rel', local_name(x), local_name(p), local_name(y)))
            case _:
                raise ValueError(f'unsupported formula {label}')
    if timed and not (
        order_axiom and order_rule and any(i[2] == 'before' for i in items)
    ):
        raise ValueError('temporal translation requires the strict order profile')
    if not items:
        raise ValueError('no translatable statements')
    return module, items


def render_text(
    source: str,
    lang: str = 'en',
    path: Path | None = None,
) -> str:
    """
    Render resolved statements in the selected language.

    Parameters
    ----------
    source : str
        MODEL ontology text including its language header.
    lang : str, optional
        Output language code.
    path : Path, optional
        Location of the source for resolving imports.

    Returns
    -------
    str
        Sentences that recover the same statements.

    Raises
    ------
    ValueError
        If the selected wording does not round-trip.
    """
    module, items = recover(source, path)
    lex = Lexicon(module, lang)
    ranks = {
        'all': 0,
        'none': 1,
        'fact': 2,
        'deny': 3,
        'ask': 4,
        'some': 2,
        'ask_all': 5,
    }
    if module.minor >= 11 and (
        module.version not in CURRENT_HEADERS
        or any(mode not in ranks or pred == 'before' for mode, _, pred, _ in items)
    ):
        expected = {canonical(t) for t in items}
        result = '\n'.join(
            say(t, lex)
            for t in sorted(expected, key=lambda t: (t[0].startswith('ask'), t))
        )
        if set(read(result, lex)) != expected:
            raise ValueError('translation changes meaning')
        return result
    lines = []
    for item in sorted(items, key=lambda s: (ranks[s[0]], s)):
        text = lex.say(item)
        if lex.sentence(text) != item:
            raise ValueError(f'label does not round-trip: {text}')
        lines.append(text)
    return '\n'.join(lines)


def review(
    src: str,
    accept: str,
    name: str,
    vocab: str | Path | None = None,
) -> str:
    """
    Compile explicitly accepted proposal numbers.

    Parameters
    ----------
    src : str
        JSON proposal document.
    accept : str
        Comma-separated one-based numbers.
    name : str
        Ontology identifier.
    vocab : str or Path, optional
        Vocabulary file. Omit to use the bundled vocabulary.

    Returns
    -------
    str
        Checked MODEL source for the selected sentences.

    Raises
    ------
    ValueError
        If the proposal document or selection is invalid.
    """
    lex, approved = approved_proposals(src, accept, vocab)
    ontology, _ = compile_passage(
        '\n'.join(approved.values()),
        lex,
        name,
        semantic=True,
    )
    return ontology


def review_claim(
    src: str,
    accept: str,
    claim: int,
    name: str = 'Example',
    vocab: str | Path | None = None,
) -> dict[str, object]:
    """
    Test one approved translation without asserting it as a premise.

    Parameters
    ----------
    src : str
        Candidate report from suggest.
    accept : str
        Explicit one-based selections, including the target.
    claim : int
        Approved row to withhold and test.
    name : str, optional
        Temporary ontology name.
    vocab : str or Path, optional
        Vocabulary used to recheck the translation.

    Returns
    -------
    dict
        Translation decisions, premise IDs, and independent solver outcome.

    Raises
    ------
    ValueError
        If the target or the selected premises are invalid.
    """
    lex, approved = approved_proposals(src, accept, vocab)
    if type(claim) is not int or claim not in approved:
        raise ValueError('claim must be an explicitly accepted translation')
    target = canonical(parse_sentence(approved[claim], lex))
    premises = {i: row for i, row in approved.items() if i != claim}
    items = read('\n'.join(premises.values()), lex) if premises else []
    if target[0] in ('possible', 'likely'):
        raise ValueError('uncertain wording is not a classical claim')
    if any(row[0] in ('ask', 'ask_all', 'possible', 'likely') for row in items):
        raise ValueError('questions and uncertain statements cannot be premises')
    if (
        dict(ask='fact', ask_all='all').get(target[0], target[0]),
        *target[1:],
    ) in items:
        raise ValueError('claim repeated as a premise')
    program = parse(_render(items, lex, name, True, target))
    prover = validate_program(program)
    commands = program[3]
    if commands:
        (command,) = commands
        if command[0] != 'prove':
            raise ValueError('expected a ground claim')
        expression = prover.atom(command[1], {})
    else:
        ((_, _, expression),) = prover.goals
    status, reason = prover.verdict(expression)
    return {
        'translation_status': 'APPROVED',
        'accepted': list(approved),
        'claim': claim,
        'normalized': list(target),
        'premises': list(premises),
        'proof_status': status,
        'reason': reason,
    }


def statements(
    text: str,
    lex: Lexicon,
) -> list[Statement]:
    """
    Parse controlled sentences into a stable statement order.

    Parameters
    ----------
    text : str
        Source text to interpret.
    lex : Lexicon
        Vocabulary for the selected language.

    Returns
    -------
    list
        Statements in canonical order.

    Raises
    ------
    ValueError
        If a sentence has no valid interpretation.
    """
    result = set()
    for i, line in enumerate(text.splitlines(), 1):
        if not line.strip():
            continue
        try:
            result.add(lex.sentence(line))
        except ValueError as exc:
            raise ValueError(f'line {i}: {exc}') from None
    if not result:
        raise ValueError('no sentences')
    return sorted(result)


def suggest(
    source: str,
    lang: str,
    provider: Callable[[dict[str, object]], object],
    vocab: str | Path | None = None,
    *,
    semantic: bool = False,
) -> dict[str, object]:
    """
    Request sentence proposals for explicit human review.

    Parameters
    ----------
    source : str
        Original passage shared with the supplied provider.
    lang : str
        Language code for the input vocabulary.
    provider : callable
        Opt-in adapter accepting a structured proposal request.
    vocab : str or Path, optional
        Vocabulary file. Omit to use the bundled vocabulary.
    semantic : bool, optional
        Enable discourse resolution and semantic templates.

    Returns
    -------
    dict[str, object]
        Review items. No proposal is automatically approved.

    Raises
    ------
    ValueError
        If the provider response has an invalid shape.
    """
    lex = dictionary(vocab, lang)
    original = [clean(line) for line in source.splitlines() if line.strip()]
    if not original:
        raise ValueError('no sentences')
    templates = list(_TEMPLATES[lang])
    if semantic:
        templates.extend(_SEMANTIC_TEMPLATES[lang])
    request: dict[str, object] = {
        'language': lang,
        'sentences': original.copy(),
        'instruction': (
            'Return only a JSON object with a sentences array of controlled '
            'sentences, one per input. Preserve names, polarity, questions, '
            'numbers and meaning. Do not invent facts. Use null for any '
            'uncertain item.'
        ),
        'templates': templates,
        'vocabulary': {
            k: {'kind': lex.kinds[k], 'labels': list(v.get(lang, ()))}
            for k, v in lex.module.labels.items()
        },
    }
    answer = provider(request)
    if (
        not isinstance(answer, dict)
        or set(answer) != {'sentences'}
        or not isinstance(answer['sentences'], list)
        or len(answer['sentences']) != len(original)
    ):
        raise ValueError('expected exactly one proposed sentence per input')
    rows: list[_Proposal] = []
    for i, (old, new) in enumerate(zip(original, answer['sentences'], strict=True), 1):
        if not is_sentence_line(new):
            raise ValueError(f'line {i}: missing or multiline proposal')
        try:
            proposal = clean(new)
            parsed = (
                parse_sentence(proposal, lex) if semantic else lex.sentence(proposal)
            )
            check_proposal(old, new, parsed, lex)
            rows.append(
                {
                    'number': i,
                    'original': old,
                    'proposal': proposal,
                    'normalized': list(parsed),
                },
            )
        except ValueError as exc:
            raise ValueError(f'line {i}: {exc}') from None
    return {
        'status': 'review_required',
        'translation_status': 'PENDING',
        'proof_status': 'NOT_RUN',
        'language': lang,
        'items': rows,
    }


def translate(
    source: str,
    lang: str,
    to: str,
    vocab: str | Path | None = None,
    *,
    semantic: bool = False,
) -> str:
    """
    Translate through MODEL and verify recovery of meaning.

    Parameters
    ----------
    source : str
        Controlled passage.
    lang : str
        Language code for the input vocabulary.
    to : str
        Target language code.
    vocab : str or Path, optional
        Vocabulary file. Omit to use the bundled vocabulary.
    semantic : bool, optional
        Enable discourse resolution and semantic templates.

    Returns
    -------
    str
        Checked target-language passage.

    Raises
    ------
    ValueError
        If the translation changes the represented statements.
    """
    lex = dictionary(vocab, lang)
    ontology, original = compile_passage(source, lex, semantic=semantic)
    result = render_text(ontology, to)
    target = Lexicon(lex.module, to)
    if semantic:
        _, translated = compile_passage(result, target, semantic=True)
    else:
        translated = statements(result, target)
    if original != translated:
        raise ValueError('target wording changes meaning')
    return result


def validate_program(
    program: Program,
) -> Prover:
    """
    Check that the compiled program fits the translation fragment.

    Parameters
    ----------
    program : Program
        Parsed ontology, facts, rules, and commands.

    Returns
    -------
    Prover
        Consistent theory ready for a separate claim check.
    """
    _, facts, rules, _ = program
    validated_closure(facts, rules)
    prover = Prover(facts, rules)
    prover.consistent()
    return prover


# !SECTION
