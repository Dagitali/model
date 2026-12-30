"""
:mod:`modellang_core.standard_library` module.

Index declarations directly from bundled MODEL sources without executing them.
"""

from __future__ import annotations

import re
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path
from typing import Self

from .lexical import ID
from .source_syntax import Node, tree

# SECTION: CONSTANTS


STD = Path(__file__).resolve().parent / 'stdlib'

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

    def describe(self: Self) -> str:
        """
        Show the term, its source location, and the original declaration.

        Returns
        -------
        str
            Search summary followed by the source excerpt.
        """
        return f'{self.summary()}\n{self.declaration}'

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
    needle = ' '.join(query.split()).casefold()
    if define and not needle:
        raise ValueError('supply a term to define')
    matches = []
    names = sorted(STANDARD_LEVELS) if module is None else [module]
    for name in names:
        path = STD / (name[4:] + '.model')
        for term in standard_terms(path, path.read_text(encoding='utf8')):
            qualified = (term.name, f'{name}.{term.symbol}')
            if define and query.strip() in qualified:
                return [term]
            keys = (term.symbol, term.label, *qualified)
            if any(
                needle == k.casefold() if define else needle in k.casefold()
                for k in keys
            ):
                matches.append(term)
    if define:
        if not matches:
            raise ValueError(f'unknown standard term {query!r}')
        if len(matches) > 1:
            choices = ', '.join(t.name for t in matches)
            raise ValueError(f'ambiguous standard term {query!r}; use {choices}')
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


# !SECTION
