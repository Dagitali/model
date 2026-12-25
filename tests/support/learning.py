"""
:mod:`tests.support.learning` module.

Share immutable conversation and learning transcripts across REPL tests.
"""


# SECTION: CONSTANTS

BRIDGE = (
    'A square is a rectangle.',
    'It has four equal sides.',
    'Is it also a rhombus?',
)
RHOMBUS_RULE = '?x is_a Rectangle ∧ ?x has_a equal_side_count 4 ⇒ ?x is_a Rhombus'
FACT = (
    f':rule recognize: {RHOMBUS_RULE}',
    'Tile is a rectangle.',
    'Is it a rhombus?',
)
SQUARES = (
    'Every square is a rectangle.',
    'Every rectangle is a quadrilateral.',
    'Tile is a square.',
)


# !SECTION
