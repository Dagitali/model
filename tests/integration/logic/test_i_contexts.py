"""
:mod:`tests.integration.logic.test_i_contexts` module.

Check inherited assumptions and isolation between sibling contexts.
"""

from typing import Self

import pytest

from tests import EXAMPLES
from tests.support.cli import cli_output, invoke_json
from tests.support.examples import InvalidParseSuite

# SECTION: CONSTANTS

ROOT = EXAMPLES / 'temporal'
GEOMETRY = (ROOT / 'geometry.model').read_text(encoding='utf8')

# !SECTION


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

    @pytest.mark.parametrize(
        ('original', 'replacement', 'reason'),
        [
            ('- ParallelPostulate', 'ParallelPostulate', 'expected a list item'),
            (
                '- TriangleAngleSum = 180',
                'TriangleAngleSum = 180',
                'expected a list item',
            ),
            ('extends: Geometry', 'extends: Missing', 'unknown parent context'),
            ('extends: Geometry', 'extends: Euclidean', 'cyclic context'),
            ('extends: Geometry', 'extends: A B', 'expected one parent'),
            ('- ParallelPostulate', '- MetricSpace = 1', 'incompatible type'),
            ('- PositiveCurvature', '- PositiveCurvature + 1', 'invalid contextual'),
            ('- TriangleAngleSum = 180', '- TriangleAngleSum', 'incompatible type'),
        ],
    )
    def test_diagnostic_location(
        self: Self,
        original: str,
        replacement: str,
        reason: str,
    ) -> None:
        """
        Locate a malformed parent, assumption, or goal at its declaration.

        Parameters
        ----------
        original : str
            First source fragment to replace.
        replacement : str
            Invalid declaration.
        reason : str
            Expected diagnostic fragment.
        """

        source = GEOMETRY.replace(original, replacement, 1)
        (error,) = invoke_json(list, 'lint', '-', '--json', source=source, expected=2)
        assert error['code'] == 'E001'
        assert reason in error['message']
        assert source.splitlines()[error['line'] - 1].strip() == replacement

    def test_forward_parent(self: Self) -> None:
        """Allow either field order and inherit assumptions without goals."""

        source = """ontology: Access
version: 1
contexts:
  Guest:
    assumes:
      - Invited
    extends: Team
  Team:
    extends: Base
  Base:
    assumes:
      - Invited ⇒ Admitted
prove:
  Base:
    - Invited
  Guest:
    - Admitted
"""
        report = cli_output('prove', '-', source=source, expected=1)
        assert 'UNKNOWN goal Base / Invited' in report
        assert 'PROVED goal Guest / Admitted' in report
        assert report.count(' goal ') == 2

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

    def test_sibling_local_types(self: Self) -> None:
        """Allow siblings to give a fresh name different local types."""
        source = """ontology: Access
version: 1
contexts:
  Base:
    assumes:
      - Member
  Flag:
    extends: Base
    assumes:
      - Active
  Count:
    extends: Base
    assumes:
      - Active = 2
prove:
  Flag:
    - Active
  Count:
    - Active > 1
  Base:
    - Active
"""
        report = cli_output('prove', '-', source=source, expected=1)
        assert 'PROVED goal Flag / Active' in report
        assert 'PROVED goal Count / Active > 1' in report
        assert 'UNKNOWN goal Base / Active' in report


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
