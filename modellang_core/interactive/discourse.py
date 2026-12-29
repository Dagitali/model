"""
:mod:`modellang_core.interactive.discourse` module.

Resolve controlled-English references before compiling a REPL turn.
"""

from __future__ import annotations

import re
from collections.abc import Collection
from dataclasses import dataclass, field
from functools import partial
from typing import TYPE_CHECKING, Self

from ..conversation import translate
from ..kernel import require
from ..lexical import ID, REF
from ..natural_language.lexicon import NUMBERS
from ..natural_language.passages import ADJECTIVE, concept
from ..vocabulary import dictionary_terms, key

if TYPE_CHECKING:
    from ..logic.horn import Program

# SECTION: TYPE ALIASES


type Referent = tuple[str, str]
type Bindings = dict[str, Referent]
type Vocabulary = dict[tuple[str, str], set[str]]


# !SECTION


# SECTION: ERRORS


class Clarify(ValueError):
    """Signal that a reference has more than one possible interpretation."""

    def __init__(
        self: Self,
        slot: str,
        options: Collection[Referent],
    ) -> None:
        """
        Record the unresolved reference and its possible interpretations.

        Parameters
        ----------
        slot : str
            Role of the unresolved reference.
        options : object
            Possible interpretations of the reference.
        """
        self.slot = slot
        self.options = sorted(options)
        choices = ', '.join(
            f'{i}. {kind} {name}' for i, (kind, name) in enumerate(self.options, 1)
        )
        super().__init__(
            f'Which meaning for {slot}? {choices}. Use :choose N or :cancel.',
        )


# !SECTION


# SECTION: DATA CLASSES


@dataclass
class Context:
    """
    Retain the current discourse focus and user-defined aliases.

    Attributes
    ----------
    focus : tuple
        Current referent used to resolve subsequent mentions.
    aliases : dict
        Local names associated with their discourse referents.
    """

    focus: tuple[Referent, ...] = ()
    aliases: dict[str, set[str]] = field(default_factory=dict)

    def alias(
        self: Self,
        arg: str,
    ) -> None:
        """
        Register a user-supplied alias.

        Parameters
        ----------
        arg : str
            Argument following the operation name.

        Raises
        ------
        ValueError
            If the alias lacks a label or an identifier.
        """
        m = re.fullmatch(rf'({ID}(?: {ID})*)\s*=\s*({ID})', arg)
        if not m:
            raise ValueError('use :alias quadrangle = Quadrilateral')
        label, name = m[1].casefold(), m[2]
        self.aliases.setdefault(label, set()).add(name)

    def describe(self: Self) -> None:
        """Print the current discourse focus."""
        active = ', '.join(f'{k} {v}' for k, v in self.focus) or 'none'
        print('Current subject · ' + active)
        for label, names in sorted(self.aliases.items()):
            print(label + ' → ' + ', '.join(sorted(names)))


# !SECTION


# SECTION: FUNCTIONS


def resolve(
    line: str,
    context: Context,
    words: Vocabulary,
    bindings: Bindings,
) -> tuple[str, str | tuple[str, str], tuple[Referent, ...]]:
    """
    Resolve a turn to an operation, argument, and discourse focus.

    Parameters
    ----------
    line : str
        Input line to interpret.
    context : Context
        Referents retained from preceding turns.
    words : dict
        Vocabulary available for resolving references.
    bindings : dict
        Previously chosen interpretations.

    Returns
    -------
    tuple
        Operation, translated statement, and updated focus.

    Raises
    ------
    ValueError
        If a reference or statement cannot be resolved.
    """
    text = ' '.join(line.split())
    flags = re.I | re.ASCII

    def choose(
        slot: str,
        options: set[Referent],
    ) -> tuple[str, str]:
        """
        Select a unique interpretation or ask for clarification.

        Parameters
        ----------
        slot : str
            Role of the unresolved reference.
        options : object
            Possible interpretations of the reference.

        Returns
        -------
        tuple
            Selected interpretation of the reference.

        Raises
        ------
        Clarify
            If more than one interpretation remains.
        """
        if len(options) == 1:
            return next(iter(options))
        if bindings.get(slot) in options:
            return bindings[slot]
        raise Clarify(slot, options)

    def lookup(
        label: str,
        kind: str,
    ) -> str:
        """
        Normalize a spelling while preserving the import alias.

        Parameters
        ----------
        label : str
            Qualified or unqualified spelling.
        kind : str
            Declaration category.

        Returns
        -------
        str
            Key for the active vocabulary.
        """
        prefix, dot, local = label.rpartition('.')
        return prefix + dot + key(local, 'en', kind)

    if text.startswith(':term '):
        term = text.removeprefix(':term ')
        matches = {
            (kind, symbol)
            for kind in ('class', 'individual', 'predicate', 'formula predicate')
            for symbol in words.get((kind, lookup(term, kind)), ())
        }
        require(matches, f'Unknown dictionary term {term!r}')
        kind, symbol = choose(term, matches)
        return 'term', f'{kind} {symbol}', ()

    def name(
        label: str,
        kind: str = 'class',
        plural: bool = False,
    ) -> str:
        """
        Resolve a noun phrase to a class or individual.

        Parameters
        ----------
        label : str
            Name used to identify the statement in reports.
        kind : str, optional
            Category of declaration or operation.
        plural : bool, optional
            Whether the input denotes a plural noun.

        Returns
        -------
        str
            Resolved identifier for the noun phrase.
        """
        if kind == 'class' and (
            modifier := re.fullmatch(rf'({ADJECTIVE}) things?', label, flags)
        ):
            label = modifier[1]
        normalized = lookup(label, kind)
        candidates = set(words.get((kind, normalized), ()))
        if kind == 'class':
            candidates.update(context.aliases.get(normalized, ()))
            if plural and not candidates:
                singular = concept(label, True).casefold()
                candidates.update(context.aliases.get(singular, ()))
                candidates.update(words.get((kind, singular), ()))
        if candidates:
            return choose(kind + ' ' + normalized, {(kind, v) for v in candidates})[1]
        require(
            re.fullmatch(ID, label),
            'Unknown phrase. Define a class synonym with :alias or use a single identifier.',
        )
        return concept(label, plural) if kind == 'class' else label

    # Only grammatical subjects can be pronouns. A class focus stays universal.
    pron = r'(?:it|he|she|they)'
    match = partial(re.fullmatch, string=text, flags=flags)
    pair = match(rf'(?:Is|Are|Does|Do) ({pron}) (.+)\?') or match(rf'({pron}) (.+)\.')
    if pair:
        require(
            context.focus,
            "What does '" + pair[1] + "' refer to? State the subject explicitly.",
        )
        kind, subject = choose(pair[1].lower(), set(context.focus))
        tail = re.sub(
            r'^(is |are |has |have )?also +',
            lambda m: m[1] or '',
            pair[2],
            flags=flags,
        )
        if text.endswith('?'):
            if kind == 'class':
                subject = 'every ' + subject
            verb = 'Does' if tail.lower().startswith(('have ', 'not have ')) else 'Is'
            text = f'{verb} {subject} {tail}?'
        else:
            tail = re.sub('^are ', 'is ', tail, flags=flags)
            tail = re.sub('^have ', 'has ', tail, flags=flags)
            text = f'{'Every ' if kind == 'class' else ''}{subject} {tail}.'
    elif m := match(rf'How many (.+) (?:does|do) ({pron}) have\?'):
        require(context.focus, 'State the subject explicitly.')
        kind, subject = choose(m[2].lower(), set(context.focus))
        require(kind == 'individual', 'Use a named individual for a value query.')
        text = f'How many {m[1]} does {subject} have?'

    # Normalize number words only in property-value position.
    numbers = NUMBERS['en']
    text = re.sub(
        r'\b(has|have) (' + '|'.join(numbers) + r') (?=[A-Za-z_])',
        lambda m: m[1] + ' ' + str(numbers.index(m[2].lower())) + ' ',
        text,
        flags=flags,
    )
    text = re.sub(r'\bequal sides(?=[.?]$)', 'equal_side_count', text, flags=flags)

    asking = text.endswith('?')
    operation = 'prove' if asking else 'fact'
    match = partial(re.fullmatch, string=text, flags=flags)
    if namespaces := words.get(('namespace', 'biology')):
        (alias,) = namespaces
        for phrase, role in (
            ('part of', 'part_of'),
            ('a part of', 'part_of'),
            ('a direct part of', 'direct_part_of'),
            ('in', 'in_taxon'),
            ('classified as', 'classified_as'),
            ('a subtaxon of', 'subtaxon_of'),
        ):
            if m := match(rf'Is ({ID}) {phrase} ({ID})\?') or match(
                rf'({ID}) is {phrase} ({ID})\.',
            ):
                a, b = name(m[1], 'individual'), name(m[2], 'individual')
                return (
                    operation,
                    f'{a} {alias}.{role} {b}',
                    (('individual', a),),
                )
        if m := match(
            rf'Does ({ID}) have ({ID}) as a (part|direct component)\?',
        ) or match(rf'({ID}) has ({ID}) as a (part|direct component)\.'):
            a, b = name(m[1], 'individual'), name(m[2], 'individual')
            role = 'has_part' if m[3].lower() == 'part' else 'has_component'
            return (
                operation,
                f'{a} has_a {alias}.{role} {b}',
                (('individual', a),),
            )
    phrase = rf'{REF}(?: {ID})*'
    # Keep one capture for the label, whether or not it needs an article.
    complement = rf'(?:an? |(?={ADJECTIVE}[.?]$))({phrase})'
    # Resolve class subjects before individual names, including negated claims.
    negative = (
        match(rf'No ({phrase}) is {complement}\.')
        or match(rf'(?:Every|Each|An?) ({phrase}) is not {complement}\.')
        or match(rf'Is every ({phrase}) not {complement}\?')
    )
    plural = match(rf'All ({phrase}) are ({phrase})\.')
    if (
        m := negative
        or plural
        or match(rf'(?:Every|Each|An?) ({phrase}) is {complement}\.')
        or match(rf'Is every ({phrase}) {complement}\?')
    ):
        a, b = (name(label, plural=bool(plural)) for label in m.groups())
        sign = '¬' if negative else ''
        return (
            'theorem' if asking else 'rule',
            f'?x is_a {a} ⇒ {sign}?x is_a {b}',
            (('class', a),),
        )
    if m := match(rf'({REF}) is (not )?{complement}\.') or match(
        rf'Is ({REF}) (not )?{complement}\?',
    ):
        a = name(m[1], 'individual')
        sign = '¬' if m[2] else ''
        return operation, f'{sign}{a} is_a {name(m[3])}', (('individual', a),)
    if m := match(rf'({ID}) does not have (.+)\.') or match(
        rf'Does ({ID}) not have (.+)\?',
    ):
        op, statement, focus = resolve(f'{m[1]} has {m[2]}.', context, words, bindings)
        if op != 'fact' or not isinstance(statement, str) or ' has_a ' not in statement:
            raise ValueError('Expected a property and value.')
        return (operation, '¬' + statement, focus)
    if m := match(rf'Which objects are ({phrase})\?'):
        return 'select', f'?x where ?x is_a {name(m[1], plural=True)}', ()
    if m := match(rf'({REF}) and ({REF}) are ({phrase})\.'):
        a, b = name(m[1], 'individual'), name(m[2], 'individual')
        cls = name(m[3], plural=True)
        require(a != b, 'Name two distinct individuals.')
        return (
            'pair',
            (f'{a} is_a {cls}', f'{b} is_a {cls}'),
            (('individual', a), ('individual', b)),
        )
    if m := match(rf'Does every ({ID}) have (.+)\?'):
        a = name(m[1])
        _, arg = translate(f'Every {a} has {m[2]}.')
        return 'theorem', arg, (('class', a),)
    op, arg = translate(text)
    parts = arg.split()
    sign = '¬' if arg.startswith('¬') else ''
    parts[0] = parts[0].removeprefix('¬')
    if op in ('rule', 'theorem'):
        parts[2] = name(parts[2])
        focus = (('class', parts[2]),)
    else:
        i = 2 if op == 'select' else 0
        require(
            not re.fullmatch(pron, parts[i], flags),
            'State the subject explicitly.',
        )
        parts[i] = name(parts[i], 'individual')
        focus = (('individual', parts[i]),)
        if (
            parts[i + 1] == 'has_a'
            and re.fullmatch(ID, parts[-1])
            and parts[-1].casefold() not in ('true', 'false')
        ):
            parts[-1] = name(parts[-1], 'individual')
            if parts[-1] != parts[i]:
                focus += (('individual', parts[-1]),)
    return op, sign + ' '.join(parts), focus


def vocabulary(
    program: Program,
) -> Vocabulary:
    """
    Index local English labels and directly imported dictionary terms.

    Parameters
    ----------
    program : Program
        Parsed ontology, facts, rules, and commands.

    Returns
    -------
    dict
        English labels and their candidate identifiers.
    """
    module = getattr(program[1], 'module', None)
    words: Vocabulary = {}
    if module is None:
        # Scratch sources infer class names from uses as well as declarations.
        _, facts, rules, _ = program
        classes = set(getattr(facts, 'declared', ()))
        classes.update(y for p, _, y in facts if p.removeprefix('¬') == 'isa')
        classes.update(
            y
            for rule in rules
            for p, _, y in (*rule.body, rule.head)
            if p.removeprefix('¬') == 'isa'
        )
        for cls in classes:
            words.setdefault(('class', cls.casefold()), set()).add(cls)
    if module is not None:
        labels = getattr(module, 'labels', {})
        for name, kind in module.symbols.items():
            if kind not in ('class', 'individual') and name not in labels:
                continue
            for label in (name, *labels.get(name, {}).get('en', ())):
                spelling = key(label, 'en', kind)
                words.setdefault((kind, spelling), set()).add(name)
                if module.namespace not in module.imports:
                    qualified = f'{module.namespace}.{spelling}'
                    words.setdefault((kind, qualified), set()).add(name)
        for kind, spelling, reference in dictionary_terms(module.imports):
            words.setdefault((kind, spelling), set()).add(reference)
    if module is not None and getattr(program[1], 'has_biology', False):
        from ..science.biology import STANDARD

        for alias, dep in module.imports.items():
            if dep.path != STANDARD:
                continue
            words[('namespace', 'biology')] = {alias}
            for cls, kind in dep.symbols.items():
                if kind == 'class':
                    for label in (cls, re.sub(r'(?<=[a-z])(?=[A-Z])', ' ', cls)):
                        words.setdefault(('class', label.casefold()), set()).add(
                            alias + '.' + cls,
                        )
            break
    return words


# !SECTION
