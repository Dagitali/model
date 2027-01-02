"""
:mod:`modellang_core.cli.guide` module.

Publish executable examples for the supported language fragments.
"""

from typing import NamedTuple, NotRequired, TypedDict

from ..language.introspection import Operator, operators, productions

# SECTION: PROTECTED TYPED DICTIONARIES


class _Expected(TypedDict):
    """Record the verdict and process status of a source check."""

    status: str
    exit_code: int


class _Example(TypedDict):
    """Describe a runnable guide example."""

    command: str
    source: str
    expected: _Expected


class _Guide(TypedDict):
    """Keep the text and JSON renderers on the same contract."""

    topic: str
    grammar: str
    semantics: str
    common_mistake: str
    related: tuple[str, ...]
    engines: tuple[str, ...]
    examples: list[_Example]
    signature: NotRequired[Operator]


# !SECTION


# SECTION: PROTECTED NAMED TUPLES


class _Topic(NamedTuple):
    """Pair a grammar production with two contrasting source fragments."""

    production: str
    meaning: str
    related: tuple[str, ...]
    valid: str
    invalid: str
    engines: tuple[str, ...] = ()


# !SECTION


# SECTION: CONSTANTS

MISTAKES = {
    'logic': 'Declare both propositions before using an implication.',
    'mathematics': 'Supply an operand after the final plus sign.',
    'ontology': 'Remove the duplicate declaration in the same namespace.',
    'contracts': 'Supply all three arguments to Between.',
    'proofs': 'Resolve every class name before asking for a proof.',
    'inference': 'Bind each conclusion variable in a premise.',
    'diagnostics': 'End the classes heading with a colon.',
}

TOPICS = {
    'logic': _Topic(
        'implication',
        'P implies Q is false only when P is true and Q is false.',
        ('inference', 'proofs'),
        'propositions:\n  - P\n  - Q\naxioms:\n  rule: P → Q',
        'propositions:\n  - P\naxioms:\n  rule: P → Q',
        ('logic',),
    ),
    'mathematics': _Topic(
        'expression',
        'Arithmetic expressions require both operands of addition.',
        ('diagnostics',),
        'evaluate:\n  sum: 2 + 3',
        'evaluate:\n  sum: 2 +',
    ),
    'ontology': _Topic(
        'classes',
        'Declare each class once in its namespace.',
        ('contracts',),
        'classes:\n  - Mouse',
        'classes:\n  - Mouse\n  - Mouse',
    ),
    'contracts': _Topic(
        'predicate',
        'A predicate signature fixes the number and types of its arguments.',
        ('ontology', 'logic'),
        'classes:\n  - Point\nindividuals:\n  - A\npredicates:\n  Between: [Point, Point, Point]\naxioms:\n  given: Between(A, A, A)',
        'classes:\n  - Point\nindividuals:\n  - A\npredicates:\n  Between: [Point, Point, Point]\naxioms:\n  given: Between(A, A)',
        ('logic',),
    ),
    'proofs': _Topic(
        'assertions',
        'Checking a proof request validates its names. Use prove to establish it.',
        ('logic', 'inference'),
        'classes:\n  - A\nindividuals:\n  - a\nfacts:\n  - a is_a A\nproofs:\n  - a is_a A',
        'classes:\n  - A\nindividuals:\n  - a\nproofs:\n  - a is_a Missing',
        ('logic',),
    ),
    'inference': _Topic(
        'implications',
        'A Horn rule can derive a conclusion from matching premises.',
        ('proofs', 'logic'),
        'classes:\n  - A\n  - B\nrules:\n  link: ?x is_a A ⇒ ?x is_a B',
        'classes:\n  - A\n  - B\nrules:\n  link: ?x is_a A ⇒ ?y is_a B',
        ('logic',),
    ),
    'diagnostics': _Topic(
        'header',
        'A malformed field yields a source diagnostic and exit code 2.',
        ('ontology',),
        'classes:\n  - Valid',
        'classes\n  - Invalid',
    ),
}

# !SECTION


# SECTION: FUNCTIONS


def topic(
    name: str,
) -> _Guide:
    """
    Build a single guide record for both output formats.

    Parameters
    ----------
    name : str
        Published topic identifier.

    Returns
    -------
    dict
        Grammar, semantics, relationships, and offline checks.
    """
    item = TOPICS[name]
    result = _Guide(
        topic=name,
        grammar=productions()[item.production],
        semantics=item.meaning,
        common_mistake=MISTAKES[name],
        related=item.related,
        engines=item.engines,
        examples=[
            _Example(
                command='model check - --json',
                source=f'ontology: Demo\nversion: 1\n{body}\n',
                expected=_Expected(status=status, exit_code=code),
            )
            for body, status, code in (
                (item.valid, 'VALID', 0),
                (item.invalid, 'ERROR', 2),
            )
        ],
    )
    if name == 'logic':
        result['signature'] = operators(item.production)[0]
    return result


# !SECTION
