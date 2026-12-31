"""
:mod:`tests.unit.logic.test_u_frames` module.

Check frame construction independently of modal formula evaluation.
"""

import subprocess
import sys
from typing import Self

import pytest

from modellang_core.logic.frames import array, validate_frame

# SECTION: TESTS


class TestFrames:
    """Check structural constraints before any formula is evaluated."""

    def test_collect_without_evaluator(self: Self) -> None:
        """Build a frame and retain its formula source without loading Z3."""
        subprocess.run(
            [
                sys.executable,
                '-c',
                """
import sys
from modellang_core.logic.frames import collect
from modellang_core.language.resolution import Module
from modellang_core.language.source import tree
from modellang_core.language.syntax import Facts

module = Module('T', ('T', {}, [], []), '')
module.contexts = {}
source = '''worlds:
  Here:
    facts: [P]
'''
module.graph_blocks = {k: row for k, _, row in tree(source).mapping()}
frame, locations = collect(module, Facts())
assert frame['edges'] == {'Here': []}
(row, text, complete), = locations
assert (row.line, text, complete) == (3, 'P', False)
assert 'modellang_core.logic.modal' not in sys.modules
assert 'z3' not in sys.modules
""",
            ],
            check=True,
        )

    def test_dead_end(self: Self) -> None:
        """Permit an empty successor list in K and reject it in D."""
        edges = {'Dry': []}
        validate_frame({'system': 'K', 'edges': edges})
        with pytest.raises(ValueError, match='D requires seriality at Dry'):
            validate_frame({'system': 'D', 'edges': edges})

    def test_duplicate_world(self: Self) -> None:
        """Require distinct world identifiers."""
        with pytest.raises(ValueError, match='distinct identifiers'):
            array('[Here, Here]')

    def test_nontransitive(self: Self) -> None:
        """Identify the missing shortcut when a T frame is declared S4."""
        edges = {'A': ['A', 'B'], 'B': ['B', 'C'], 'C': ['C']}
        validate_frame({'system': 'T', 'edges': edges})
        with pytest.raises(ValueError, match='S4 requires transitivity: missing A → C'):
            validate_frame({'system': 'S4', 'edges': edges})


# !SECTION
