"""
:mod:`modellang_core.lexical` module.

Share lexical patterns without loading reasoning engines.

Notes
-----
Identifiers and variables are unqualified. A source reference may include
one module alias. Horn terms exclude aliases. All patterns are noncapturing
so callers can group tokens without shifting their match indices.
"""

# SECTION: CONSTANTS

ID = r'[A-Za-z_][A-Za-z_0-9]*'
VARIABLE = rf'\?{ID}'
POSITIVE = r'[1-9][0-9]*'
NATURAL = rf'(?:0|{POSITIVE})'
REF = rf'{ID}(?:\.{ID})?'

HORN_TERM = rf'(?:{VARIABLE}|{ID}|{NATURAL})'
SOURCE_TERM = rf'(?:{VARIABLE}|{REF}|{NATURAL})'


# !SECTION
