"""
:mod:`tests.integration.logic.test_i_contexts` module.

Check inherited assumptions and isolation between sibling contexts.
"""

from typing import Self

from tests import EXAMPLES
from tests.support.cli import cli_output
from tests.support.examples import InvalidParseSuite

ROOT = EXAMPLES / 'temporal'
GEOMETRY = (ROOT / 'geometry.model').read_text(encoding='utf8')

# SECTION: TESTS


class TestContexts:
    """Verify proofs in independent extensions of a common theory."""

    def test_context_assumptions(self: Self) -> None:
        """Limit assumptions to their context."""
        out = cli_output('prove', '-', source=GEOMETRY)
        first, second = out.split('PROVED goal Spherical')
        assert 'Euclidean [ParallelPostulate]' in first
        assert 'PositiveCurvature' not in first
        assert 'Spherical [PositiveCurvature]' in second
        assert 'ParallelPostulate' not in second

    def test_multilevel_inheritance(self: Self) -> None:
        """Inherit ancestor premises without leaking a child's assumptions."""
        source = """ontology: Access
version: 1
contexts:
  Base:
    assumes:
      - Member
  Team:
    extends: Base
    assumes:
      - Member ∧ Invited ⇒ Admitted
  Guest:
    extends: Team
    assumes:
      - Invited
prove:
  Guest:
    - Admitted
  Team:
    - Invited
  Base:
    - Admitted
"""
        out = cli_output('prove', '-', source=source, expected=1)
        assert 'PROVED goal Guest / Admitted' in out
        assert 'Base [Member]' in out
        assert 'Team [Member ∧ Invited ⇒ Admitted]' in out
        assert 'Guest [Invited]' in out
        assert 'UNKNOWN goal Team / Invited' in out
        assert 'UNKNOWN goal Base / Admitted' in out

    def test_sibling_isolation(self: Self) -> None:
        """Isolate sibling contexts."""
        s = GEOMETRY.replace(
            '  Euclidean:\n    - TriangleAngleSum = 180',
            '  Euclidean:\n    - PositiveCurvature',
        )
        out = cli_output('prove', '-', source=s, expected=1)
        assert 'REFUTED goal Euclidean / PositiveCurvature' in out
        s = s.replace(
            '    - PositiveCurvature\nprove:',
            '    - PositiveCurvature\n      - Globe\nprove:',
        ).replace('    - PositiveCurvature\n  Spherical:', '    - Globe\n  Spherical:')
        out = cli_output('prove', '-', source=s, expected=1)
        assert 'UNKNOWN goal Euclidean / Globe' in out


@InvalidParseSuite.cases(
    [
        ('extends: Geometry', 'extends: Missing', 'unknown parent context'),
        ('extends: Geometry', 'extends: Euclidean', 'cyclic context'),
        (
            'ParallelPostulate\n  Spherical:',
            'ParallelPostulate\n      - ¬MetricSpace\n  Spherical:',
            'inconsistent or inconclusive assumptions',
        ),
        ('prove:', '      - PositiveCurvature = 1\nprove:', 'incompatible type'),
        (
            'prove:',
            '      - PositiveCurvature + 1\nprove:',
            'invalid contextual expression',
        ),
    ],
)
class TestInvalidContexts(InvalidParseSuite):
    """Reject invalid context declarations."""

    example = GEOMETRY, ROOT / 'geometry.model'


# !SECTION
