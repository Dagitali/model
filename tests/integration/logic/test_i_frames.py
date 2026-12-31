"""
:mod:`tests.integration.logic.test_i_frames` module.

Check all three-world accessibility and belief relations against their axioms.
"""

from contextlib import nullcontext
from typing import Self

import pytest

from modellang_core.language.source import tree
from modellang_core.logic.frames import collect_agents, validate_frame
from tests.support.examples import relations
from tests.support.subtests import SubtestSuite

# SECTION: TESTS


class TestFrameProperties(SubtestSuite):
    """Compare the frame checks with independent relation predicates."""

    def test_frame_conditions(self: Self) -> None:
        """Verify the declared frame properties."""
        for edges, serial, trans in relations('ABC'):
            refl = all(w in row for w, row in edges.items())
            sym = all(a in edges[b] for a, row in edges.items() for b in row)
            for system, valid in dict(
                K=True,
                D=serial,
                T=refl,
                B=refl and sym,
                S4=refl and trans,
                S5=refl and sym and trans,
            ).items():
                with nullcontext() if valid else pytest.raises(ValueError):
                    validate_frame(dict(edges=edges, system=system))

    def test_kd45_exhaustive(self: Self) -> None:
        """Exhaustively check KD45 belief relations."""
        for edges, serial, transitive in relations('ABC'):
            euclidean = all(
                set(row) <= set(edges[b]) for row in edges.values() for b in row
            )
            src = 'Ann:\n  belief:\n' + ''.join(
                f'    {a}: [{', '.join(v)}]\n' for a, v in edges.items()
            )
            expectation = (
                nullcontext()
                if serial and transitive and euclidean
                else pytest.raises(ValueError)
            )
            with self.subtests.test(edges=edges), expectation:
                collect_agents(tree(src), edges)


# !SECTION
