"""
:mod:`modellang_core.ontology` package.

Locate the bundled dictionaries and vocabulary without loading a parser.
"""

from pathlib import Path

# SECTION: CONSTANTS


_ROOT = Path(__file__).resolve().parents[1]
STD = _ROOT / 'stdlib'
DEFAULT_VOCABULARY = _ROOT / 'vocabulary.model'


# !SECTION
