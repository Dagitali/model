"""
:mod:`tests.support.analogy` module.

Share comparison plans and isolated theory pairs across analogy tests.
"""

from pathlib import Path
from typing import Self

from tests import EXAMPLES
from tests.support.subtests import SubtestSuite
from tests.support.workspace import FileSuite

# SECTION: CONSTANTS


ANALOGY_DIR = EXAMPLES / 'analogy'
ECOLOGY = ANALOGY_DIR / 'ecology.model'
EDUCATION = ANALOGY_DIR / 'education.model'
PLAN = ANALOGY_DIR / 'transfer.model'
TARGET = EDUCATION.read_text(encoding='utf-8')
PLAN_TEXT = PLAN.read_text(encoding='utf-8')
IDENTITY = {'A': 'A', 'B': 'B'}
INCLUSION = 'theorems:\n  claim: ∀ ?x. A(?x) ⇒ B(?x)\n'
MAPPING = dict(
    Habitat='School',
    Meadow='Academy',
    Oak='Ada',
    Organism='Person',
    Plant='Student',
    Tree='Graduate',
    grows_in='studies_at',
)


# !SECTION


# SECTION: CLASSES


class AnalogySuite(FileSuite, SubtestSuite):
    """Exercise structural mappings between theories."""

    filename = 'example.model'

    def pair(
        self: Self,
        src: str = '',
        dst: str = '',
    ) -> tuple[Path, Path]:
        """
        Create source and target files with the same language header.

        Parameters
        ----------
        src : str, optional
            Source text to interpret.
        dst : str, optional
            Declarations for the target theory.

        Returns
        -------
        tuple
            Source and target paths in that order.
        """
        header = 'ontology: Shared\nversion: 1\nclasses:\n  A\n  B\n'
        left, right = self.root / 'left.model', self.root / 'right.model'
        left.write_text(header + src, encoding='utf-8')
        right.write_text(header + dst, encoding='utf-8')
        return left, right


# !SECTION
