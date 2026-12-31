"""
:mod:`modellang_core.ontology.vocabulary` module.

Normalize controlled language labels and validate vocabulary declarations.
"""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Iterator
from pathlib import Path
from typing import TYPE_CHECKING, TypedDict

from ..diagnostics import SourceError
from ..language.source import Node, tree
from ..language.syntax import parse, typed_facts
from ..lexical import ID
from . import STD
from .standard_library import standard_terms

if TYPE_CHECKING:
    from ..language.declarations import Module

# SECTION: TYPE ALIASES


type Labels = dict[str, dict[str, list[str]]]


# !SECTION


# SECTION: TYPED DICTIONARIES


class TermMetadata(TypedDict, total=False):
    """Keep the attribution and named forms separate from logical claims."""

    source: str
    inflections: dict[str, dict[str, str]]


# !SECTION


# SECTION: PROTECTED FUNCTIONS


def _check_sections(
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
        if module.path and module.path.parent == STD:
            labels_by_symbol = {
                term.symbol: {'en': [term.label]}
                for term in standard_terms(module.path, module.source)
            }
        else:
            if not getattr(module, 'labels', None):
                continue
            try:
                _check_sections(module.source)
            except ValueError:
                continue  # A general ontology can also contain vocabulary.
            labels_by_symbol = module.labels
        primary = module.namespace not in seen
        seen.add(module.namespace)
        for symbol, labels in labels_by_symbol.items():
            kind = module.symbols[symbol]
            reference = f'{alias}.{symbol}'
            for word in dict.fromkeys((symbol, *labels.get('en', ()))):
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
    kind: str,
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
    kind : str
        Declaration category for label normalization.

    Returns
    -------
    list of str
        Preferred label, aliases, and inflected spellings in lookup order.
    """
    seen: dict[str, int] = {}

    def spelling(
        word: str,
        location: Node,
    ) -> str:
        """
        Validate a spelling at its original source field.

        Parameters
        ----------
        word : str
            One supplied spelling.
        location : Node
            Field containing the spelling.

        Returns
        -------
        str
            Cleaned spelling for display.
        """
        text = clean(word)
        location.check(
            re.fullmatch(r"[\wÀ-ž][\wÀ-ž ’'\-]*", text),
            'invalid or empty label',
        )
        normalized = key(text, locale, kind)
        if normalized in seen:
            location.fail(
                f'duplicate synonym {text!r} (first declared on line {seen[normalized]})',
            )
        seen[normalized] = location.line
        return text

    if value:
        return [spelling(word, node) for word in value.split('|')]
    label = ''
    aliases: list[str] = []
    forms: dict[str, str] = {}
    for field, text, child in node.mapping():
        match field:
            case 'label':
                child.leaf()
                label = spelling(text, child)
            case 'aliases':
                child.leaf()
                aliases = [spelling(word, child) for word in text.split('|')]
            case 'inflections':
                for tag, word, form in child.mapping():
                    form.leaf()
                    form.check(re.fullmatch(ID, tag), 'invalid inflection name')
                    forms[tag] = spelling(word, form)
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
            entries[locale] = localized_forms(
                child,
                value,
                locale,
                metadata,
                module.symbols[symbol],
            )
        node.check(entries, 'expected at least one language label')
        if metadata:
            module.term_metadata[symbol] = metadata
        labels[symbol] = entries
    return labels


def validate_dictionary(
    source: str,
    path: Path | None = None,
) -> Module:
    """
    Validate and bind a standalone dictionary before indexing its terms.

    Parameters
    ----------
    source : str
        Original dictionary text.
    path : Path, optional
        File to identify in diagnostics.

    Returns
    -------
    Module
        Checked declarations, identifiers, and localized labels.

    Raises
    ------
    SourceError
        If the input is invalid or contains no vocabulary.
    """
    try:
        _check_sections(source)
        facts = parse(source, path)[1]
        module = typed_facts(facts, 'expected a vocabulary file').module
        if not getattr(module, 'labels', None):
            raise ValueError('expected a vocabulary file')
        return module
    except SourceError:
        raise
    except ValueError as exc:
        raise SourceError(path, source, str(exc)) from None


# !SECTION
