"""
:mod:`tests.support.documents` module.

Share original documents and isolated workspaces across document suites.
"""

from pathlib import Path
from typing import Self

from modellang_core import build_document
from tests import EXAMPLES
from tests.support import checked_field
from tests.support.workspace import WorkspaceSuite

# SECTION: CONSTANTS


DOCUMENTS = EXAMPLES / 'documents'
GEOMETRY = DOCUMENTS / 'geometry.md'
SCHOOL = DOCUMENTS / 'school.txt'


# !SECTION


# SECTION: FUNCTIONS


def model_source(
    path: Path,
    name: str = 'Document',
) -> str:
    """
    Extract the generated MODEL text from a successful document build.

    Parameters
    ----------
    path : Path
        Original document.
    name : str, optional
        Ontology name used for qualified symbols.

    Returns
    -------
    str
        Source ready for parsing or proof tracing.
    """
    return checked_field(build_document(path, name), 'model', str)


# !SECTION


# SECTION: CLASSES


class DocumentSuite(WorkspaceSuite):
    """Write isolated source files for document tests."""

    def source(
        self: Self,
        s: str,
        filename: str = 'test.txt',
    ) -> Path:
        """
        Write a document fixture for extraction.

        Parameters
        ----------
        s : str
            Source text to interpret.
        filename : str, optional
            Name of the temporary input file.

        Returns
        -------
        Path
            Path to the temporary document.
        """
        p = self.root / filename
        p.write_text(s, encoding='utf-8')
        return p


# !SECTION
