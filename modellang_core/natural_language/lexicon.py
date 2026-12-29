"""
:mod:`modellang_core.natural_language.lexicon` module.

Load dictionaries and resolve multilingual labels for typed statements.
"""

from __future__ import annotations

import re
from functools import partial
from pathlib import Path
from typing import TYPE_CHECKING, Self

from ..lexical import ID, NATURAL
from ..rendering import complement
from ..syntax import parse
from ..vocabulary import clean, key, validate_dictionary

if TYPE_CHECKING:
    from ..declarations import Module

# SECTION: TYPE ALIASES


type Statement = tuple[str, str, str, str]


# !SECTION


# SECTION: CONSTANTS


DEFAULT = Path(__file__).resolve().parents[1] / 'vocabulary.model'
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
                r'es cada (.+?) (un(?:a)? .+)'
                if es
                else r'is every (.+?) (an? .+|\S+)',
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
                r'(cada|todo|toda|todos los|todas las|ningún|'
                r'ninguna|algún|alguna|algunos|algunas) (.+)'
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

        subject = partial(
            self.resolve,
            kind='class' if mode in ('all', 'none', 'some') else 'individual',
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
            if not re.fullmatch(rf'{NATURAL}|true|false', value):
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
                b = 'un ' + b if es else complement(b)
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


# SECTION: FUNCTIONS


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
    validate_dictionary(source)
    facts = parse(source, path)[1]
    module = getattr(facts, 'module', None)
    if module is None or not getattr(module, 'labels', None):
        raise ValueError('expected a vocabulary file')
    return Lexicon(module, lang)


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
    return s.rpartition('.')[2]


# !SECTION
