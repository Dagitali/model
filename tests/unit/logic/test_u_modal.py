"""
:mod:`tests.unit.logic.test_u_modal` module.

Test uncertainty and countermodels in modal evaluation.
"""

from typing import Self
from unittest.mock import patch

import z3  # type: ignore[import-untyped]

from modellang_core.logic import modal
from tests import EXAMPLES
from tests.support.examples import modal_frame

# SECTION: TESTS


class TestModalFrames:
    """Exercise modal frames."""

    def test_countermodel_timeout(self: Self) -> None:
        """Keep a countermodel and the reason a refutation was inconclusive."""
        frame = modal_frame((EXAMPLES / 'modal/open.model').read_text(encoding='utf8'))
        solver = z3.Solver()
        check = solver.check
        outcomes = iter((False, False, True))
        with (
            patch.object(z3, 'Solver', return_value=solver),
            patch.object(
                solver,
                'check',
                side_effect=lambda: z3.unknown if next(outcomes) else check(),
            ),
            patch.object(solver, 'reason_unknown', return_value='timeout'),
        ):
            result = modal.query(frame, 'Actual', 'Sunny')
        assert result['status'] == 'UNKNOWN'
        assert result['reason'] == 'timeout'
        assert result['countermodel']['assignment']['Actual']['Sunny'] is False

    def test_selection_timeout(self: Self) -> None:
        """Distinguish unknown compatibility from an impossible scenario."""
        path = EXAMPLES / 'modal/selection.model'
        frame = modal_frame(path.read_text(encoding='utf8'))
        with (
            patch.object(modal.Checker, 'check', return_value={'status': 'PROVED'}),
            patch.object(z3.Solver, 'check', return_value=z3.unknown),
            patch.object(z3.Solver, 'reason_unknown', return_value='timeout'),
        ):
            (answer,) = modal.evaluate(frame)
        assert answer['status'] == 'UNKNOWN'
        assert answer['reason'] == 'timeout'


# !SECTION
