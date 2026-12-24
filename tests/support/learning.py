"""
:mod:`tests.support.learning` module.

Share the learning transcript and example directory across REPL tests.
"""

from pathlib import Path

# SECTION: CONSTANTS


D = Path(__file__).resolve().parents[2] / 'examples'
BRIDGE = [
    'A square is a rectangle.',
    'It has four equal sides.',
    'Is it also a rhombus?',
]


# !SECTION
