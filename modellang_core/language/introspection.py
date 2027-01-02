"""
:mod:`modellang_core.language.introspection` module.

Share the published grammar and Boolean operator signatures with clients.
"""

import re
from functools import cache
from pathlib import Path
from typing import TypedDict

from ..logic.formulas import OPERATORS, Parser
from .source import CURRENT_HEADERS, SOURCE_VERSION

# SECTION: CONSTANTS

CONNECTIVES = {
    '¬': 'negation',
    '∧': 'conjunction',
    '∨': 'disjunction',
    '⊕': 'exclusive disjunction',
    '⇒': 'implication',
    '⇔': 'equivalence',
}

# !SECTION


# SECTION: TYPED DICTIONARIES


class Operator(TypedDict):
    """Describe a Boolean connective in parser notation."""

    name: str
    symbol: str
    aliases: list[str]
    arity: int
    inputs: list[str]
    output: str
    precedence: int | None
    engines: list[str]


# !SECTION


# SECTION: FUNCTIONS


def grammar(
    version: str = SOURCE_VERSION,
) -> str:
    """
    Export the reference EBNF with the requested source header.

    Parameters
    ----------
    version : str
        Canonical or compatible public header.

    Returns
    -------
    str
        Grammar text, including layout and extension notes.

    Raises
    ------
    ValueError
        If the header has no published grammar.
    """
    if version not in CURRENT_HEADERS:
        raise ValueError(f'unsupported header {version!r}; choose {CURRENT_HEADERS}')
    source = Path(__file__).with_name('model.ebnf').read_text(encoding='utf8')
    return source.replace('version = "1" ;', f'version = "{version}" ;')


def operators(
    query: str | None = None,
) -> list[Operator]:
    """
    Describe Boolean connectives using the formula parser's spellings.

    Parameters
    ----------
    query : str or None
        Name, canonical symbol, alias, or all operators when omitted.

    Returns
    -------
    list
        Matching signatures in stable order.

    Raises
    ------
    ValueError
        If the requested operator is unknown.
    """
    rows = []
    for symbol, name in CONNECTIVES.items():
        aliases = [alias for alias, target in OPERATORS.items() if target == symbol]
        if query is not None and query not in (name, symbol, *aliases):
            continue
        arity = 1 if symbol == '¬' else 2
        rows.append(
            Operator(
                name=name,
                symbol=symbol,
                aliases=aliases,
                arity=arity,
                inputs=['Boolean'] * arity,
                output='Boolean',
                precedence=Parser.precedence.get(symbol),
                engines=['logic'],
            ),
        )
    if not rows:
        raise ValueError(f'unknown Boolean operator {query!r}')
    return rows


@cache
def productions() -> dict[str, str]:
    """
    Index complete grammar productions for topic help and editor hints.

    Returns
    -------
    dict
        Production names and their original EBNF.
    """
    return {
        m[1]: m[0]
        for m in re.finditer(r'^([A-Za-z]\w*) = .*?;(?=\n|$)', grammar(), re.M | re.S)
    }


# !SECTION
