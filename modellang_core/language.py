"""
:mod:`modellang_core.language` module.

Controlled natural language with a shared, typed statement representation.
"""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Callable
from pathlib import Path
from typing import TYPE_CHECKING, Any, Self

from .logic import ID, Program
from .prover import Prover
from .syntax import CURRENT_HEADERS, Node, parse, serialize, tree
from .validation import validated_closure

if TYPE_CHECKING:
    from .modules import Module

# SECTION: CONSTANTS


type Statement = tuple[str, str, str, str]


DEFAULT = Path(__file__).with_name('vocabulary.model')
LANGS = ('en', 'es')
PRONOUNS = {
    'it',
    'he',
    'she',
    'they',
    'we',
    'you',
    'this',
    'that',
    'these',
    'those',
    'él',
    'ella',
    'ellos',
    'ellas',
    'eso',
    'esto',
}
NUMBERS = {
    'en': 'zero one two three four five six seven eight nine ten eleven twelve'.split(),
    'es': 'cero uno dos tres cuatro cinco seis siete ocho nueve diez once doce'.split(),
}


# !SECTION


# SECTION: FUNCTIONS (1 of 2)


def clean(
    text: str,
) -> str:
    """
    Normalize whitespace in a vocabulary entry.

    Parameters
    ----------
    text : str
        Source text to interpret.

    Returns
    -------
    str
        Text with normalized spacing.
    """
    return ' '.join(unicodedata.normalize('NFC', text).split())


def key(
    text: str,
    lang: str,
    kind: str,
) -> str:
    """
    Construct the lookup key for a localized label.

    Parameters
    ----------
    text : str
        Source text to interpret.
    lang : str
        Language code for the selected vocabulary.
    kind : str
        Category of declaration or operation.

    Returns
    -------
    str
        Normalized label for vocabulary lookup.
    """
    text = clean(text).casefold()
    if kind == 'class':
        text = re.sub(r'^(?:a|an) ' if lang == 'en' else r'^(?:un|una) ', '', text)
    return text


def read_labels(
    module: Module,
    block: Node | None,
) -> dict[str, Any]:
    """
    Collect labels by symbol and language.

    Parameters
    ----------
    module : Module
        Module whose declarations are in scope.
    block : Node
        Root of the indented declarations to read.

    Returns
    -------
    dict
        Localized labels indexed by symbol.
    """
    labels = {}
    if block is None:
        return labels
    for symbol, _, node in block.mapping():
        node.check(
            module.symbols.get(symbol) in ('class', 'predicate', 'individual'),
            f'undeclared vocabulary symbol {symbol}',
        )
        entries = {}
        for locale, value, child in node.mapping():
            child.check(
                re.fullmatch('[a-z]{2,3}', locale),
                'expected a lowercase language code',
            )
            items = [clean(s) for s in value.split('|')]
            child.check(
                all(re.fullmatch(r"[\wÀ-ž][\wÀ-ž ’'\-]*", s) for s in items),
                'invalid or empty label',
            )
            normalized = [key(s, locale, module.symbols[symbol]) for s in items]
            child.check(len(set(normalized)) == len(items), 'duplicate synonym')
            entries[locale] = items
        labels[symbol] = entries
    return labels


# !SECTION


# SECTION: CLASSES


class AmbiguousLabelError(ValueError):
    """A label has several meanings and needs an explicit choice."""


class Lexicon:
    """Resolve multilingual labels and render statements for one module."""

    def __init__(
        self: Self,
        module: Module,
        lang: str,
    ) -> None:
        """
        Index names and translations for a module and language.

        Parameters
        ----------
        module : Module
            Module whose declarations are in scope.
        lang : str
            Language code for the selected vocabulary.

        Raises
        ------
        ValueError
            If the grammar or vocabulary is unsupported.
        """
        if lang not in LANGS:
            raise ValueError('supported grammars: en, es')
        self.lang = lang
        self.module = module
        self.index: dict[tuple[str, str], set[str]] = {}
        self.kinds: dict[str, str] = {}
        for symbol, entry in module.labels.items():
            kind = module.symbols[symbol]
            if kind == 'predicate':
                kind = module.signatures[module.namespace + '.' + symbol].kind
            self.kinds[symbol] = kind
            for label in entry.get(lang, []):
                lookup = kind, key(label, lang, kind)
                self.index.setdefault(lookup, set()).add(symbol)

    def resolve(
        self: Self,
        text: str,
        kind: str,
    ) -> str:
        """
        Resolve a localized label of the required kind.

        Parameters
        ----------
        text : str
            Source text to interpret.
        kind : str
            Category of declaration or operation.

        Returns
        -------
        str
            Matching symbol in the active vocabulary.

        Raises
        ------
        ValueError
            If the label has no unique matching symbol.
        """
        hint = re.fullmatch(rf'(.+?)\s*\[({ID})\]', text)
        phrase = hint[1] if hint else text
        found = self.index.get((kind, key(phrase, self.lang, kind)), ())
        if hint:
            if hint[2] not in found:
                raise ValueError(f'{hint[2]} is not a meaning of {phrase!r}')
            return hint[2]
        if len(found) > 1:
            options = ' or '.join(f'{text} [{v}]' for v in sorted(found))
            raise AmbiguousLabelError(f'ambiguous {kind} {text!r}, specify {options}')
        if found:
            return next(iter(found))
        if (
            kind == 'individual'
            and text.casefold() not in PRONOUNS
            and re.fullmatch(r'[A-Z][A-Za-z0-9_]*', text)
            and self.module.symbols.get(text) in (None, 'individual')
        ):
            return text
        raise ValueError(f'unknown {self.lang} {kind} {text!r}')

    def label(
        self: Self,
        symbol: str,
        kind: str,
    ) -> str:
        """
        Select an unambiguous label for a declared symbol.

        Parameters
        ----------
        symbol : str
            Declared identifier or unit symbol.
        kind : str
            Category of declaration or operation.

        Returns
        -------
        str
            Display label for the resolved symbol.

        Raises
        ------
        ValueError
            If no usable translation exists.
        """
        choices = self.module.labels.get(symbol, {}).get(self.lang, [])
        if not choices:
            if (
                kind == 'individual'
                and symbol.casefold() not in PRONOUNS
                and re.fullmatch(r'[A-Z][A-Za-z0-9_]*', symbol)
            ):
                return symbol
            raise ValueError(f'missing {self.lang} label for {symbol}')
        text = choices[0]
        if len(self.index.get((kind, key(text, self.lang, kind)), ())) > 1:
            text += f' [{symbol}]'
        return text

    def sentence(
        self: Self,
        text: str,
    ) -> Statement:
        """
        Parse a sentence into a typed statement.

        Parameters
        ----------
        text : str
            Source text to interpret.

        Returns
        -------
        tuple
            Statement kind and resolved operands.

        Raises
        ------
        ValueError
            If the text does not contain one supported statement or question.
        """
        es = self.lang == 'es'
        text = clean(text)
        if not text.endswith(('.', '?')) or any(c in text[:-1] for c in '?.!'):
            raise ValueError('expected one statement or question per line')
        ask = text.endswith('?')
        body = text[:-1].removeprefix('¿' if es else '').strip()
        mode = 'ask' if ask else 'fact'
        if ask:
            quantified = re.fullmatch(
                r'es cada (.+?) (un(?:a)? .+)' if es else r'is every (.+?) (an? .+)',
                body,
                re.I,
            )
            if quantified:
                return (
                    'ask_all',
                    self.resolve(quantified[1], 'class'),
                    'isa',
                    self.resolve(quantified[2], 'class'),
                )
        if not ask:
            match = re.fullmatch(
                r'(cada|todo|toda|todos los|todas las|ningún|ninguna|algún|alguna|algunos|algunas) (.+)'
                if es
                else r'(every|each|all|no|some) (.+)',
                body,
                re.I,
            )
            if match:
                determiner = match[1].casefold()
                if determiner in ('no', 'ningún', 'ninguna'):
                    mode = 'none'
                elif determiner in ('some', 'algún', 'alguna', 'algunos', 'algunas'):
                    mode = 'some'
                else:
                    mode = 'all'
                body = match[2]

        def subject(
            s: str,
        ) -> str:
            """
            Resolve the subject in the current statement mode.

            Parameters
            ----------
            s : str
                Source text to interpret.

            Returns
            -------
            str
                Identifier in the selected grammatical role.
            """
            return self.resolve(
                s,
                'class' if mode in ('all', 'none', 'some', 'ask_all') else 'individual',
            )

        if ask:
            q = re.fullmatch(
                r'es (.+?) (un(?:a)? .+)' if es else r'is (.+?) (an? .+)',
                body,
                re.I,
            )
            if not q:
                q = re.fullmatch(
                    r'es (\S+) (.+)' if es else r'is (\S+) (.+)',
                    body,
                    re.I,
                )
            if q:
                return mode, subject(q[1]), 'isa', self.resolve(q[2], 'class')
            q = re.fullmatch(
                r'tiene (\S+) (.+)' if es else r'does (.+?) have (.+)',
                body,
                re.I,
            )
            if q:
                body = q[1] + (' tiene ' if es else ' has ') + q[2]
            elif not es and body.casefold().startswith('does '):
                body = body[5:]
        if not ask:
            m = re.fullmatch(
                r'(.+?) (no )?(?:es|son) (.+)'
                if es
                else r'(.+?) (?:is|are) (not )?(.+)',
                body,
                re.I,
            )
            if m:
                if m[2] and mode != 'fact':
                    raise ValueError('use No or Ningún for a negative universal')
                return (
                    ('deny' if m[2] else mode),
                    subject(m[1]),
                    'isa',
                    self.resolve(m[3], 'class'),
                )
        if mode in ('none', 'some'):
            raise ValueError('expected a class membership statement')
        m = re.fullmatch(
            r'(.+?) (?:tiene|tienen) (\S+) (.+)'
            if es
            else r'(.+?) (?:has|have) (\S+) (.+)',
            body,
            re.I,
        )
        if m:
            value = m[2].casefold()
            if value in NUMBERS[self.lang]:
                value = str(NUMBERS[self.lang].index(value))
            if not re.fullmatch(r'0|[1-9][0-9]*|true|false', value):
                raise ValueError('expected an integer or Boolean value')
            return mode, subject(m[1]), self.resolve(m[3], 'attribute'), value
        if mode in ('fact', 'ask'):
            rel = re.fullmatch(r'(\S+) (.+) (\S+)', body)
            if rel:
                return (
                    mode,
                    subject(rel[1]),
                    self.resolve(rel[2], 'relation'),
                    self.resolve(rel[3], 'individual'),
                )
        raise ValueError('unsupported sentence')

    def say(
        self: Self,
        statement: Statement,
    ) -> str:
        """
        Render a typed statement in the selected language.

        Parameters
        ----------
        statement : tuple
            Statement kind and resolved arguments.

        Returns
        -------
        str
            Localized statement or question.
        """
        mode, x, p, y = statement
        es = self.lang == 'es'
        universal = mode in ('all', 'none', 'some', 'ask_all')
        if universal:
            label = self.label(x, 'class')
            art = ('Ninguna' if label.startswith('una ') else 'Ningún') if es else 'No'
            if mode == 'all':
                art = 'Cada' if es else 'Every'
            if mode == 'some':
                art = (
                    ('Alguna' if label.startswith('una ') else 'Algún')
                    if es
                    else 'Some'
                )
            if mode == 'ask_all':
                art = '¿Es cada' if es else 'Is every'
            a = art + ' ' + key(label, self.lang, 'class')
        else:
            a = self.label(x, 'individual')
        ask = mode == 'ask'
        if p == 'isa':
            b = self.label(y, 'class')
            if not re.match(r'^(?:un|una) ' if es else r'^(?:a|an) ', b, re.I):
                b = ('un ' if es else 'an ' if b[0].casefold() in 'aeiou' else 'a ') + b
            if mode == 'ask_all':
                return a + ' ' + b + '?'
            if ask:
                return ('¿Es ' if es else 'Is ') + a + ' ' + b + '?'
            verb = (
                (' no es ' if es else ' is not ')
                if mode == 'deny'
                else (' es ' if es else ' is ')
            )
            return a + verb + b + '.'
        if self.kinds.get(p) == 'attribute':
            tail = y + ' ' + self.label(p, 'attribute')
            if ask:
                return (
                    ('¿Tiene ' + a + ' ' if es else 'Does ' + a + ' have ') + tail + '?'
                )
            return a + (' tiene ' if es else ' has ') + tail + '.'
        verb = self.label(p, 'relation')
        if (
            ask
            and not es
            and verb.endswith('s')
            and verb[:-1] in self.module.labels[p]['en']
        ):
            return (
                'Does ' + a + ' ' + verb[:-1] + ' ' + self.label(y, 'individual') + '?'
            )
        return (
            ('¿' if es and ask else '')
            + a
            + ' '
            + verb
            + ' '
            + self.label(y, 'individual')
            + ('?' if ask else '.')
        )


# !SECTION


# SECTION: FUNCTIONS (2 of 2)


def dictionary(
    path: str | Path | None,
    lang: str,
) -> Lexicon:
    """
    Load a vocabulary from a declaration file.

    Parameters
    ----------
    path : str or Path, optional
        Vocabulary file. Omit to use the bundled vocabulary.
    lang : str
        Language code for the selected vocabulary.

    Returns
    -------
    Lexicon
        Verified vocabulary for translation.

    Raises
    ------
    ValueError
        If the file does not contain a valid vocabulary.
    """
    path = Path(path) if path else DEFAULT
    source = path.read_text(encoding='utf-8')
    allowed = {
        'ontology',
        'version',
        'classes',
        'attributes',
        'relations',
        'individuals',
        'vocabulary',
    }
    for k, _, node in tree(source).mapping():
        node.check(
            k in allowed,
            'dictionary files contain declarations and labels only',
        )
        if k == 'classes':
            node.check(
                all(not c.children for c in node.children),
                'dictionary classes must be flat',
            )
    facts = parse(source, path)[1]
    if not getattr(getattr(facts, 'module', None), 'labels', None):
        raise ValueError('expected a vocabulary file')
    return Lexicon(facts.module, lang)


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


def validate_program(
    program: Program,
) -> None:
    """
    Check that the compiled program fits the translation fragment.

    Parameters
    ----------
    program : Program
        Parsed ontology, facts, rules and commands.
    """
    _, facts, rules, _ = program
    validated_closure(facts, rules)
    Prover(facts, rules).consistent()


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
        If the name, passage or generated ontology is invalid.
    """
    from .semantics import read

    if not re.fullmatch(ID, name):
        raise ValueError('invalid ontology name')
    items = read(source, lex) if semantic else statements(source, lex)
    pending = []
    m = lex.module
    people, classes, roles = set(), set(), set()
    facts, proofs, axioms, rules, goals = [], [], [], [], []
    for mode, x, p, y in items:
        universal = mode in (
            'all',
            'none',
            'some',
            'ask_all',
            'some_not',
        ) or mode.startswith('except:')
        if mode == 'distinct':
            people.update((x, y))
            axioms.append(f'distinct_{len(axioms) + 1}: {x} ≠ {y}')
            continue
        (classes if universal else people).add(x)
        if p == 'isa':
            classes.add(y)
            value = 'is_a ' + y
        else:
            roles.add(p)
            value = f'has_a {p} {y}'
            sig = m.signatures[m.namespace + '.' + p]
            classes.add(sig.domain.split('.')[-1])
            if sig.kind == 'relation':
                classes.add(sig.range.split('.')[-1])
                people.add(y)
        if mode in ('possible', 'likely'):
            pending.append(f'claim_{len(pending) + 1}: {mode} {x} is_a {y}')
        elif mode.startswith('except:'):
            excluded = mode.split(':')[1]
            people.add(excluded)
            axioms.append(
                f'exception_{len(axioms) + 1}: ∀ ?x. ({x}(?x) ∧ ?x ≠ {excluded}) ⇒ {y}(?x)',
            )
        elif mode == 'deny_rel':
            axioms.append(f'denial_{len(axioms) + 1}: ¬{p}({x},{y})')
        elif mode == 'some_not':
            axioms.append(f'counterexample_{len(axioms) + 1}: ∃ ?x. {x}(?x) ∧ ¬{y}(?x)')
        elif mode == 'some':
            axioms.append(f'witness_{len(axioms) + 1}: ∃ ?x. {x}(?x) ∧ {y}(?x)')
        elif mode == 'ask_all':
            goals.append(f'question_{len(goals) + 1}: ∀ ?x. {x}(?x) ⇒ {y}(?x)')
        elif mode in ('none', 'deny', 'some_not', 'deny_rel'):
            atom = f'∀ ?x. {x}(?x) ⇒ ¬{y}(?x)' if universal else f'¬{y}({x})'
            axioms.append(f'negative_{len(axioms) + 1}: {atom}')
        elif universal:
            rules.append(f'english_{len(rules) + 1}: ?x is_a {x} ⇒ ?x {value}')
        else:
            (proofs if mode == 'ask' else facts).append(f'- {x} {value}')
    if semantic and 'before' in roles and lex.kinds.get('before') == 'relation':
        rules.append('temporal_order: ?x before ?y ∧ ?y before ?z ⇒ ?x before ?z')
        axioms.append('strict_time: ∀ ?x. ¬before(?x,?x)')
    out = [f'ontology: {name}', 'version: 1']

    def section(
        title: str,
        lines: list[str],
    ) -> None:
        """
        Append a nonempty section to the translated source.

        Parameters
        ----------
        title : str
            Heading to display.
        lines : sequence
            Lines in their original order.
        """
        if lines:
            out.extend(['', title + ':', *('  ' + s for s in lines)])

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
                    '  domain: ' + sig.domain.split('.')[-1],
                    '  range: ' + sig.range.split('.')[-1],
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
    for title, rows in (
        ('rules', rules),
        ('facts', facts),
        ('axioms', axioms),
        ('theorems', goals),
        ('proofs', proofs),
    ):
        section(title, rows)
    formatted = '\n'.join(out)
    try:
        formatted = serialize(parse(formatted), table)
        validate_program(parse(formatted))
    except ValueError as exc:
        from .diagnostics import SourceError

        raise SourceError('<generated>', formatted, str(exc)) from None
    return formatted, items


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
    module = getattr(facts, 'module', None)
    if not getattr(module, 'labels', None) and getattr(module, 'minor', 0) < 11:
        raise ValueError('expected an ontology with vocabulary labels')
    validate_program(program)
    _, local, rules, commands = module.program
    items = set()
    for p, x, y in local:
        items.add(('fact', x, p, y))
    timed = (
        module.minor >= 11
        and module.namespace + '.before' in module.signatures
        and module.signatures[module.namespace + '.before'].kind == 'relation'
    )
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
    for kind, a in commands:
        if kind != 'prove':
            raise ValueError('only ground questions can be translated')
        p, x, y = a
        items.add(('ask', x, p, y))

    def local_name(
        s: str,
    ) -> str:
        """
        Extract the local part of a qualified symbol.

        Parameters
        ----------
        s : str
            Source text to interpret.

        Returns
        -------
        str
            Final component of the identifier.
        """
        return s.split('.')[-1]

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
    Render checked statements in the selected language.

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
        from .semantics import canonical, read, say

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
    request = {
        'language': lang,
        'sentences': original.copy(),
        'instruction': 'Return only a JSON object with a sentences array of controlled sentences, one per input. Preserve names, polarity, questions, numbers and meaning. Do not invent facts. Use null for any uncertain item.',
        'templates': (
            [
                'Every square is a rectangle.',
                'S is a square.',
                'S has 4 sides.',
                'Is S a rectangle?',
                'No square is a circle.',
            ]
            if lang == 'en'
            else [
                'Cada cuadrado es un rectángulo.',
                'S es un cuadrado.',
                'S tiene 4 lados.',
                '¿Es S un rectángulo?',
                'Ningún cuadrado es un círculo.',
            ]
        ),
        'vocabulary': {
            k: {'kind': lex.kinds[k], 'labels': list(v.get(lang, ()))}
            for k, v in lex.module.labels.items()
        },
    }
    from .semantics import check_proposal, parse_sentence

    if semantic:
        request['templates'] += (
            [
                'Bea podría ser un docente.',
                'Cada estudiante excepto Bea es un docente.',
                'A ocurre antes de B.',
            ]
            if lang == 'es'
            else [
                'Bea might be a teacher.',
                'Every student except Bea is a teacher.',
                'A occurs before B.',
            ]
        )
    answer = provider(request)
    if (
        not isinstance(answer, dict)
        or set(answer) != {'sentences'}
        or not isinstance(answer['sentences'], list)
        or len(answer['sentences']) != len(original)
    ):
        raise ValueError('expected exactly one proposed sentence per input')
    rows = []
    for i, (old, new) in enumerate(zip(original, answer['sentences'], strict=True), 1):
        if not isinstance(new, str) or len(new.splitlines()) != 1 or not new.strip():
            raise ValueError(f'line {i}: missing or multiline proposal')
        try:
            parsed = parse_sentence(clean(new), lex) if semantic else lex.sentence(new)
            check_proposal(old, new, parsed, lex)
            rows.append(
                {'original': old, 'proposal': clean(new), 'normalized': list(parsed)},
            )
        except ValueError as exc:
            raise ValueError(f'line {i}: {exc}') from None
    compile_passage('\n'.join(r['proposal'] for r in rows), lex, semantic=semantic)
    return {'status': 'review_required', 'language': lang, 'items': rows}


def adapter(
    path: Path,
) -> Callable[[dict[str, Any]], dict[str, Any]]:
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
    import json
    import subprocess
    import sys

    target = Path(path).resolve(strict=True)
    if not target.is_file():
        raise ValueError('expected a trusted adapter file')

    def send(
        payload: dict[str, Any],
    ) -> dict[str, Any]:
        """
        Send one JSON request and decode the adapter response.

        Parameters
        ----------
        payload : dict
            Structured request or proof data.

        Returns
        -------
        dict
            Decoded JSON reply.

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


# !SECTION
