"""
:mod:`modellang_core.vocabulary` module.

Normalize controlled language labels and validate vocabulary declarations.
"""

from __future__ import annotations

import re
import unicodedata
from typing import TYPE_CHECKING

from .source_syntax import Node, tree

if TYPE_CHECKING:
    from .declarations import Module

# SECTION: TYPES


type Labels = dict[str, dict[str, list[str]]]


# !SECTION


# SECTION: FUNCTIONS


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
) -> Labels:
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
    labels: Labels = {}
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


def validate_dictionary(
    source: str,
) -> None:
    """
    Restrict dictionary input to flat declarations before linking it.

    Parameters
    ----------
    source : str
        Vocabulary document with original line breaks.
    """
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


# !SECTION
