"""
:mod:`modellang_core.discourse` module.

Resolve controlled-English references before compiling a REPL turn.
"""

from __future__ import annotations

import re
from collections.abc import Collection
from dataclasses import dataclass, field
from typing import Self

from .advanced import concept
from .conversation import translate
from .kernel import require
from .language import NUMBERS, key
from .logic import ID, Program

# SECTION: ERRORS


class Clarify(ValueError):
    """Signal that a reference has more than one possible interpretation."""

    def __init__(
        self: Self,
        slot: str,
        options: Collection[tuple[str, str]],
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
        super().__init__(
            'Which meaning for '
            + slot
            + '? '
            + ', '.join(
                f'{i}. {kind} {name}' for i, (kind, name) in enumerate(self.options, 1)
            )
            + '. Use :choose N or :cancel.',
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

    focus: tuple = ()
    aliases: dict = field(default_factory=dict)

    def describe(self: Self) -> None:
        """Print the current discourse focus."""
        active = ', '.join(f'{k} {v}' for k, v in self.focus) or 'none'
        print('Current subject · ' + active)
        for label, names in sorted(self.aliases.items()):
            print(label + ' → ' + ', '.join(sorted(names)))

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
        """
        m = re.fullmatch(rf'({ID}(?: {ID})*)\s*=\s*({ID})', arg)
        require(m, 'use :alias quadrangle = Quadrilateral')
        label, name = m[1].casefold(), m[2]
        self.aliases.setdefault(label, set()).add(name)


# !SECTION


# SECTION: FUNCTIONS


def vocabulary(
    program: Program,
) -> dict[tuple[str, str], set[str]]:
    """
    Index local English labels in the active namespace.

    Parameters
    ----------
    program : Program
        Parsed ontology, facts, rules and commands.

    Returns
    -------
    dict
        English labels and their candidate identifiers.
    """
    module = getattr(program[1], 'module', None)
    words = {}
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
    for name, kind in getattr(module, 'symbols', {}).items():
        if kind not in ('class', 'individual'):
            continue
        for label in [name, *getattr(module, 'labels', {}).get(name, {}).get('en', [])]:
            words.setdefault((kind, key(label, 'en', kind)), set()).add(name)
    if getattr(program[1], 'has_biology', False):
        from .biology import STANDARD

        for alias, dep in module.imports.items():
            if dep.path != STANDARD:
                continue
            words[('namespace', 'biology')] = alias
            for cls, kind in dep.symbols.items():
                if kind == 'class':
                    for label in (cls, re.sub(r'(?<=[a-z])(?=[A-Z])', ' ', cls)):
                        words.setdefault(('class', label.casefold()), set()).add(
                            alias + '.' + cls,
                        )
            break
    return words


def resolve(
    line: str,
    context: Context,
    words: dict[tuple[str, str], set[str]],
    bindings: dict[str, tuple[str, str]],
) -> tuple[str, str | tuple[str, str], tuple[tuple[str, str], ...]]:
    """
    Resolve a turn to an operation, argument and discourse focus.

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
        Operation, translated statement and updated focus.
    """
    text = ' '.join(line.split())
    flags = re.I | re.ASCII

    def match(
        pattern: str,
    ) -> re.Match[str] | None:
        """
        Match the entire phrase against the requested pattern.

        Parameters
        ----------
        pattern : str
            Regular expression for the accepted syntax.

        Returns
        -------
        re.Match or None
            Match groups, or None if the complete phrase does not match.
        """
        return re.fullmatch(pattern, text, flags)

    def choose(
        slot: str,
        options: set[tuple[str, str]],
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
        normalized = key(label, 'en', kind)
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
            prop = tail.lower().startswith(('have ', 'not have '))
            text = (
                ('Does ' if prop else 'Is ')
                + ('every ' if kind == 'class' else '')
                + subject
                + ' '
                + tail
                + '?'
            )
        else:
            tail = re.sub('^are ', 'is ', tail, flags=flags)
            tail = re.sub('^have ', 'has ', tail, flags=flags)
            text = ('Every ' if kind == 'class' else '') + subject + ' ' + tail + '.'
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

    def inclusion(
        a: str,
        b: str,
        ask: bool,
    ) -> tuple[str, str, tuple[tuple[str, str], ...]]:
        """
        Express class inclusion as a rule or proof request.

        Parameters
        ----------
        a : str
            Class in the premise of the implication.
        b : str
            Class in the conclusion of the implication.
        ask : bool
            Whether the sentence asks for a proof.

        Returns
        -------
        tuple
            Operation, implication and discourse focus.
        """
        return (
            'theorem' if ask else 'rule',
            f'?x is_a {a} ⇒ ?x is_a {b}',
            (('class', a),),
        )

    if alias := words.get(('namespace', 'biology')):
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
                    'prove' if text.endswith('?') else 'fact',
                    f'{a} {alias}.{role} {b}',
                    (('individual', a),),
                )
        if m := match(
            rf'Does ({ID}) have ({ID}) as a (part|direct component)\?',
        ) or match(rf'({ID}) has ({ID}) as a (part|direct component)\.'):
            a, b = name(m[1], 'individual'), name(m[2], 'individual')
            role = 'has_part' if m[3].lower() == 'part' else 'has_component'
            return (
                'prove' if text.endswith('?') else 'fact',
                f'{a} has_a {alias}.{role} {b}',
                (('individual', a),),
            )
    phrase = rf'{ID}(?: {ID})*'
    if (
        m := match(rf'No ({phrase}) is an? ({phrase})\.')
        or match(rf'(?:Every|Each|An?) ({phrase}) is not an? ({phrase})\.')
        or match(rf'Is every ({phrase}) not an? ({phrase})\?')
    ):
        op, arg, focus = inclusion(name(m[1]), name(m[2]), text.endswith('?'))
        return op, arg.replace('⇒ ', '⇒ ¬'), focus
    if m := match(rf'({ID}) is not an? ({phrase})\.') or match(
        rf'Is ({ID}) not an? ({phrase})\?',
    ):
        a = name(m[1], 'individual')
        return (
            'prove' if text.endswith('?') else 'fact',
            f'¬{a} is_a {name(m[2])}',
            (('individual', a),),
        )
    if m := match(rf'({ID}) does not have (.+)\.') or match(
        rf'Does ({ID}) not have (.+)\?',
    ):
        op, arg, focus = resolve(f'{m[1]} has {m[2]}.', context, words, bindings)
        require(op == 'fact' and ' has_a ' in arg, 'Expected a property and value.')
        return ('prove' if text.endswith('?') else 'fact', '¬' + arg, focus)
    if m := match(rf'(?:Every|Each|An?) ({phrase}) is an? ({phrase})\.'):
        return inclusion(name(m[1]), name(m[2]), False)
    if m := match(rf'All ({phrase}) are ({phrase})\.'):
        return inclusion(name(m[1], plural=True), name(m[2], plural=True), False)
    if m := match(rf'Is every ({phrase}) an? ({phrase})\?'):
        return inclusion(name(m[1]), name(m[2]), True)
    if m := match(rf'Which objects are ({phrase})\?'):
        return 'select', f'?x where ?x is_a {name(m[1], plural=True)}', ()
    if m := match(rf'({ID}) and ({ID}) are ({phrase})\.'):
        a, b = name(m[1], 'individual'), name(m[2], 'individual')
        cls = name(m[3], plural=True)
        require(a != b, 'Name two distinct individuals.')
        return (
            'pair',
            (f'{a} is_a {cls}', f'{b} is_a {cls}'),
            (('individual', a), ('individual', b)),
        )
    if m := match(rf'({ID}) is an? ({phrase})\.') or match(
        rf'Is ({ID}) an? ({phrase})\?',
    ):
        a = name(m[1], 'individual')
        return (
            'prove' if text.endswith('?') else 'fact',
            f'{a} is_a {name(m[2])}',
            (('individual', a),),
        )
    if m := match(rf'Does every ({ID}) have (.+)\?'):
        a = name(m[1])
        _, arg = translate(f'Every {a} has {m[2]}.')
        return 'theorem', arg, (('class', a),)
    op, arg = translate(text)
    parts = arg.split()
    if op == 'rule':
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
    return op, ' '.join(parts), focus


# !SECTION
