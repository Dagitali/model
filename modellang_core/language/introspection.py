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

SECTIONS = """
ontology version declarations namespace imports classes individuals propositions predicates
attributes relations is_a has_a properties instances instance_of facts rules
proofs prove theorems queries definitions axioms lemmas strategies vocabulary
sets numbers tuples binary_relations functions evaluate symbols algebra base_uri
uris equivalent provenance uncertain constraints goals timeline temporal
intervals ordering contexts spatial modal worlds accessibility agents laws
counterfactuals random_variables joint_distributions bayesian causal fuzzy claims
sequences discover conjectures structures induction natural_functions citations
analogy physics chemistry biology geology meteorology astronomy computer_science
categories
""".split()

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


def normalize_connectives(
    expression: str,
) -> str:
    """
    Canonicalize only complete Boolean tokens in a formula body.

    Parameters
    ----------
    expression : str
        Expression without its declaration name or comment.

    Returns
    -------
    str
        Expression with parser aliases replaced by canonical connectives.
    """
    return Parser.pattern.sub(
        lambda token: (
            OPERATORS[token[0]] if OPERATORS.get(token[0]) in CONNECTIVES else token[0]
        ),
        expression,
    )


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
