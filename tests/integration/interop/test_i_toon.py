"""
:mod:`tests.integration.interop.test_i_toon` module.

Check TOON interchange with other RDF serializations.
"""

from typing import Self

import pytest
from rdflib.compare import isomorphic

from modellang_core.interop.exchange import encode, read_graph

# SECTION: TESTS


class TestToon:
    """Check the integrated TOON reader and writer."""

    @pytest.mark.parametrize('ending', ['\n', '\r\n', '\r'], ids=['lf', 'crlf', 'cr'])
    def test_toon_unicode_separators(
        self: Self,
        ending: str,
    ) -> None:
        """
        Preserve Unicode separators in quoted cells across line endings.

        Parameters
        ----------
        ending : str
            Physical row delimiter for both TOON tables.
        """
        graph = read_graph(r'<urn:s> <urn:p> "a\u0085b\u2028c\u2029d"@en .', 'nt')
        encoded = encode(graph, 'toon').replace('\n', ending)
        assert isomorphic(graph, read_graph(encoded + ending, 'toon'))


# !SECTION
