"""
:mod:`modellang_core.ontology` package.

Locate the bundled dictionaries and vocabulary without loading a parser.
"""

from pathlib import Path

# SECTION: PROTECTED CONSTANTS


_ROOT = Path(__file__).resolve().parents[1]


# !SECTION


# SECTION: CONSTANTS


DEFAULT_VOCABULARY = _ROOT / 'vocabulary.model'
STD = _ROOT / 'stdlib'


# !SECTION
