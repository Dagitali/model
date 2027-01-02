"""
:mod:`modellang_core.ontology.standard_library` module.

Index declarations directly from bundled MODEL sources without executing them.
"""

from __future__ import annotations

import re
from collections.abc import Iterable, Iterator
from dataclasses import dataclass
from pathlib import Path
from typing import Self

from ..language.source import Node, tree
from ..lexical import ID
from . import STD

# SECTION: CONSTANTS


# Original parser level of each bundled module for compatibility imports.
STANDARD_LEVELS = {
    f'std.{name}': level
    for level, names in {
        7: 'logic sets numbers algebra geometry',
        10: 'functions relations statistics probability number_theory',
        27: (
            'si physics chemistry biology geology meteorology '
            'astronomy computer_science category'
        ),
    }.items()
    for name in names.split()
}
KINDS = {
    'attributes': 'predicate',
    'binary_relations': 'math',
    'classes': 'class',
    'functions': 'math',
    'individuals': 'individual',
    'instances': 'individual',
    'numbers': 'math',
    'predicates': 'formula predicate',
    'relations': 'predicate',
    'sets': 'math',
    'tuples': 'math',
}


# !SECTION


# SECTION: DATA CLASSES


@dataclass(frozen=True, slots=True)
class StandardTerm:
    """A dictionary entry pointing to a one-based source line."""

    module: str
    namespace: str
    symbol: str
    label: str
    kind: str
    section: str
    path: str
    line: int
    declaration: str

    # SECTION: Properties

    @property
    def name(self: Self) -> str:
        """
        Return the canonical namespace-qualified term ID.

        Returns
        -------
        str
            Case-sensitive namespace and symbol separated by a dot.
        """
        return f'{self.namespace}.{self.symbol}'

    # !SECTION

    # SECTION: Instance Methods

    def describe(self: Self) -> str:
        """
        Show the term, its source location, and the original declaration.

        Returns
        -------
        str
            Search summary followed by the source excerpt.
        """
        return f'{self.summary()}\n{self.declaration}'

    def spellings(self: Self) -> Iterable[str]:
        """
        Supply searchable forms for the declaration.

        Returns
        -------
        iterable of str
            Human-readable labels.
        """
        return (self.label,)

    def summary(self: Self) -> str:
        """
        Show the searchable name and the location of the definition.

        Returns
        -------
        str
            Qualified ID, kind, import name, file path, and line number.
        """
        return f'{self.name} ({self.kind}, {self.module}) {self.path}:{self.line}'

    # !SECTION


# !SECTION


# SECTION: PROTECTED FUNCTIONS


def _declarations(
    section: str,
    block: Node,
) -> Iterator[tuple[str, Node]]:
    """
    Walk nested classes and identify individuals by their first membership.

    Parameters
    ----------
    section : str
        Section containing the declarations.
    block : Node
        Section or enclosing class.

    Yields
    ------
    tuple
        Local name and original declaration node.
    """
    for node in block.children:
        text = node.text.removeprefix('- ')
        if section == 'facts':
            if match := re.fullmatch(rf'({ID}) is_a {ID}', text):
                yield match[1], node
        elif section in KINDS:
            yield text.partition(':')[0].strip(), node
            if section == 'classes':
                yield from _declarations(section, node)


# !SECTION


# SECTION: FUNCTIONS


def declaration_terms(
    module: str,
    path: Path,
    source: str,
) -> list[StandardTerm]:
    """
    Index a dictionary source using its original declaration locations.

    Parameters
    ----------
    module : str
        Standard or package import reference.
    path : Path
        Source file used for diagnostics.
    source : str
        Original text of the module.

    Returns
    -------
    list of StandardTerm
        Local declarations sorted by symbol.

    Raises
    ------
    ValueError
        If the module lacks an ontology name.
    """
    sections = list(tree(source).mapping())
    headers = {k: v for k, v, _ in sections if k in {'ontology', 'namespace'}}
    namespace = headers.get('namespace') or headers.get('ontology')
    if not namespace:
        raise ValueError(f'missing ontology name in {path}')
    lines = source.splitlines()
    terms: dict[str, StandardTerm] = {}
    for section, _, block in sections:
        for symbol, node in _declarations(section, block):
            if symbol in terms:
                continue
            last = node.line
            if node.children and section != 'classes':
                last = node.children[-1].line
            label = re.sub(r'(?<=[a-z0-9])(?=[A-Z])', ' ', symbol.replace('_', ' '))
            terms[symbol] = StandardTerm(
                module,
                namespace,
                symbol,
                label,
                KINDS.get(section, 'individual'),
                section,
                str(path),
                node.line,
                '\n'.join(lines[node.line - 1 : last]),
            )
    return [terms[key] for key in sorted(terms)]


def search(
    query: str = '',
    *,
    module: str | None = None,
    define: bool = False,
) -> list[StandardTerm]:
    """
    Search standard names and labels or locate one exact declaration.

    Parameters
    ----------
    query : str, optional
        Spelling, qualified term ID, or standard import reference.
    module : str, optional
        Restrict results to one registered standard module.
    define : bool, optional
        Require a unique full match.

    Returns
    -------
    list of StandardTerm
        Matches in stable module and symbol order.

    Raises
    ------
    ValueError
        For unknown modules or missing or ambiguous definitions.
    """
    if module is not None and module not in STANDARD_LEVELS:
        raise ValueError(f'unknown standard module {module}')
    names = sorted(STANDARD_LEVELS) if module is None else [module]
    paths = (STD / (name[4:] + '.model') for name in names)
    terms = (
        term
        for path in paths
        for term in standard_terms(path, path.read_text(encoding='utf8'))
    )
    return select_terms(terms, query, define, 'standard')


def select_terms(
    terms: Iterable[StandardTerm],
    query: str,
    define: bool,
    scope: str,
) -> list[StandardTerm]:
    """
    Match labels or qualified names without choosing ambiguous definitions.

    Parameters
    ----------
    terms : iterable of StandardTerm
        Declarations in deterministic display order.
    query : str
        Term spelling or qualified name.
    define : bool
        Require a unique exact match.
    scope : str
        Dictionary family for diagnostics.

    Returns
    -------
    list of StandardTerm
        Matching declarations.

    Raises
    ------
    ValueError
        If a definition is missing or ambiguous.
    """
    needle = ' '.join(query.split()).casefold()
    if define and not needle:
        raise ValueError('supply a term to define')
    matches = []
    for term in terms:
        qualified = (term.name, f'{term.module}.{term.symbol}')
        if define and query.strip() in qualified:
            return [term]
        keys = (term.symbol, *term.spellings(), *qualified)
        if any(
            needle == k.casefold() if define else needle in k.casefold() for k in keys
        ):
            matches.append(term)
    if define:
        if not matches:
            raise ValueError(f'unknown {scope} term {query!r}')
        if len(matches) > 1:
            choices = ', '.join(t.name for t in matches)
            raise ValueError(f'ambiguous {scope} term {query!r}; use {choices}')
    return matches


def standard_terms(
    path: Path,
    source: str,
) -> list[StandardTerm]:
    """
    Project a bundled ontology into a read-only dictionary view.

    Parameters
    ----------
    path : Path
        Canonical module file.
    source : str
        Original source, including comments and blank lines.

    Returns
    -------
    list of StandardTerm
        Each local term once, excluding rules and imported declarations.

    Raises
    ------
    ValueError
        If the source is malformed or missing its ontology name.
    """
    module = 'std.' + path.stem
    if path.parent != STD or module not in STANDARD_LEVELS or path.suffix != '.model':
        return []
    return declaration_terms(module, path, source)


# !SECTION
