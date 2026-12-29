"""
:mod:`modellang_core.vocabulary` module.

Normalize controlled language labels and validate vocabulary declarations.
"""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Iterator
from typing import TYPE_CHECKING, TypedDict

from .lexical import ID
from .source_syntax import Node, tree

if TYPE_CHECKING:
    from .declarations import Module

# SECTION: TYPES


type Labels = dict[str, dict[str, list[str]]]


# !SECTION


# SECTION: CLASSES


class TermMetadata(TypedDict, total=False):
    """Keep the attribution and named forms separate from logical claims."""

    source: str
    inflections: dict[str, dict[str, str]]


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


def dictionary_terms(
    imports: dict[str, Module],
) -> Iterator[tuple[str, str, str]]:
    """
    Yield English lookup keys and writable references for direct dictionaries.

    Parameters
    ----------
    imports : dict
        Direct modules keyed by the aliases in the current source.

    Yields
    ------
    tuple
        Declaration kind, normalized spelling, and alias-qualified symbol.
        Repeated imports of one namespace contribute one set of choices.
    """
    seen: set[str] = set()
    for alias, module in sorted(imports.items()):
        if not getattr(module, 'labels', None):
            continue
        try:
            validate_dictionary(module.source)
        except ValueError:
            continue  # A general ontology can also contain vocabulary.
        primary = module.namespace not in seen
        seen.add(module.namespace)
        for symbol, labels in module.labels.items():
            kind = module.symbols[symbol]
            reference = f'{alias}.{symbol}'
            for word in (symbol, *labels.get('en', ())):
                spelling = key(word, 'en', kind)
                yield kind, f'{alias}.{spelling}', reference
                if primary:
                    yield kind, spelling, reference
                    if module.namespace not in imports:
                        yield kind, f'{module.namespace}.{spelling}', reference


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


def localized_forms(
    node: Node,
    value: str,
    locale: str,
    metadata: TermMetadata,
) -> list[str]:
    """
    Read compact synonyms or a preferred label with explicit variants.

    Parameters
    ----------
    node : Node
        Language entry in the vocabulary.
    value : str
        Inline labels, empty for a structured entry.
    locale : str
        Language of the forms.
    metadata : TermMetadata
        Record named inflections for this term.

    Returns
    -------
    list of str
        Preferred label, aliases, and inflected spellings in lookup order.
    """
    if value:
        return [clean(word) for word in value.split('|')]
    label = ''
    aliases: list[str] = []
    forms: dict[str, str] = {}
    for field, text, child in node.mapping():
        match field:
            case 'label':
                child.leaf()
                label = clean(text)
            case 'aliases':
                child.leaf()
                aliases = [clean(word) for word in text.split('|')]
            case 'inflections':
                for tag, word, form in child.mapping():
                    form.leaf()
                    form.check(re.fullmatch(ID, tag), 'invalid inflection name')
                    forms[tag] = clean(word)
            case _:
                child.fail(f'unknown vocabulary field {field}')
    node.check(label, 'expected a preferred label')
    if forms:
        metadata.setdefault('inflections', {})[locale] = forms
    return [label, *aliases, *forms.values()]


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
    module.term_metadata = {}
    if block is None:
        return labels
    for symbol, _, node in block.mapping():
        node.check(
            module.symbols.get(symbol)
            in ('class', 'predicate', 'individual', 'formula predicate'),
            f'undeclared vocabulary symbol {symbol}',
        )
        entries = {}
        metadata: TermMetadata = {}
        for locale, value, child in node.mapping():
            if locale == 'source':
                child.leaf()
                metadata['source'] = value
                continue
            child.check(
                re.fullmatch('[a-z]{2,3}', locale),
                'expected a lowercase language code',
            )
            items = localized_forms(child, value, locale, metadata)
            child.check(
                all(re.fullmatch(r"[\wÀ-ž][\wÀ-ž ’'\-]*", s) for s in items),
                'invalid or empty label',
            )
            normalized = [key(s, locale, module.symbols[symbol]) for s in items]
            child.check(len(set(normalized)) == len(items), 'duplicate synonym')
            entries[locale] = items
        node.check(entries, 'expected at least one language label')
        if metadata:
            module.term_metadata[symbol] = metadata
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
        'namespace',
        'base_uri',
        'uris',
        'predicates',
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
