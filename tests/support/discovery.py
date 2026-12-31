"""
:mod:`tests.support.discovery` module.

Share discovery sources and candidate lookup across suites.

Notes
-----
Check that confidence alone cannot establish a proof.
"""

from collections.abc import Iterable
from typing import Any

from tests import EXAMPLES

# SECTION: CONSTANTS


DISCOVERY_DIR = EXAMPLES / 'discovery'
GEOMETRY = (DISCOVERY_DIR / 'geometry.model').read_text(encoding='utf-8')
SEQUENCES = (DISCOVERY_DIR / 'sequences.model').read_text(encoding='utf-8')
RELATIONS = (DISCOVERY_DIR / 'relations.model').read_text(encoding='utf-8')
QUESTION = 'What relationships can you discover between squares, rectangles, rhombuses and parallelograms?'
SAMPLE = """ontology: Sample
version: 1
classes:
  - A
  - B
instances:
  Item: A
"""
OPEN_WORLD = SAMPLE + 'discover:\n  relationships:\n    - implication\n'


# !SECTION


# SECTION: FUNCTIONS


def find(
    rows: Iterable[dict[str, Any]],
    *classes: str,
    kind: str = 'implication',
) -> dict[str, Any]:
    """
    Locate the discovery result for the requested classes.

    Parameters
    ----------
    rows : iterable
        Records in the order in which they are processed.
    *classes : str
        Classes characterizing the requested conjecture.
    kind : str, optional
        Relationship to distinguish proposals about the same classes.

    Returns
    -------
    dict
        Unique record matching the relationship and class list.
    """
    names = list(classes)
    matches = [r for r in rows if r['kind'] == kind and r.get('classes') == names]
    assert len(matches) == 1, (kind, classes, matches)
    return matches[0]


# !SECTION
