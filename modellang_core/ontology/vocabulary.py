"""
:mod:`modellang_core.ontology.vocabulary` module.

Validate standalone dictionaries and expose label utilities.
"""

from __future__ import annotations

from pathlib import Path

from ..language.diagnostics import SourceError
from ..language.records import Module, typed_facts
from ..language.syntax import parse
from .labels import Labels as Labels
from .labels import TermMetadata as TermMetadata
from .labels import _check_sections
from .labels import clean as clean
from .labels import dictionary_terms as dictionary_terms
from .labels import key as key
from .labels import localized_forms as localized_forms
from .labels import read_labels as read_labels

# SECTION: FUNCTIONS


def validate_dictionary(
    source: str,
    path: Path | None = None,
) -> Module:
    """
    Validate and bind a standalone dictionary before indexing its terms.

    Parameters
    ----------
    source : str
        Original dictionary text.
    path : Path, optional
        File to identify in diagnostics.

    Returns
    -------
    Module
        Checked declarations, identifiers, and localized labels.

    Raises
    ------
    SourceError
        If the input is invalid or contains no vocabulary.
    """
    try:
        _check_sections(source)
        facts = parse(source, path)[1]
        module = typed_facts(facts, 'expected a vocabulary file').module
        if not getattr(module, 'labels', None):
            raise ValueError('expected a vocabulary file')
        return module
    except SourceError:
        raise
    except ValueError as exc:
        raise SourceError(path, source, str(exc)) from None


# !SECTION
