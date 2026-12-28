"""
:mod:`tests.unit.logic.test_u_revision` module.

Test retraction of numbered assumptions.
"""

from functools import partial

from modellang_core.logic.revision import without
from tests.support import InvalidInputSuite

# SECTION: TESTS


@InvalidInputSuite.cases(
    [
        ('facts:\n  - Tile is_a Square', 'one approved premise'),
        (
            'facts:\n  - A is_a B  # MODEL assumption 1\n  - C is_a D  # MODEL assumption 1',
            ':assumptions',
        ),
        (
            'classes:\n  - Tile  # MODEL assumption 1',
            'marked premise in facts or rules',
        ),
        (
            'rules:\n  assumption_1:  # MODEL assumption 1\n    given: ?x is_a A\n    infer: ?x is_a B',
            'single-line approved premises',
        ),
    ],
    ids=['unmarked', 'duplicate', 'wrong-section', 'multiline'],
)
class TestPremiseRetraction(InvalidInputSuite):
    """Retract only a single approved fact or rule with a unique number."""

    parse_input = staticmethod(partial(without, number='1'))


# !SECTION
