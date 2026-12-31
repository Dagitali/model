"""
:mod:`tests.integration.reasoning` package.

Compare inference across engines, command interfaces, and SDK v1.
"""

from tests import EXAMPLES

# SECTION: CONSTANTS


FILE = EXAMPLES / 'reasoning.model'
MIX = 'entropy(Sunny) = 2 * probability(Sunny)'
SRC = FILE.read_text(encoding='utf-8')


# !SECTION
