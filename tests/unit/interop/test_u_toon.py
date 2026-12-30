"""
:mod:`tests.unit.interop.test_u_toon` module.

Validate TOON tables independently of graph projection.
"""

from typing import Self

import pytest
from rdflib import Graph
from rdflib.compare import isomorphic

from modellang_core.interop.toon import from_toon, toon

# SECTION: TESTS


class TestToon:
    """Reject malformed table data and preserve RDF terms."""

    header = 'terms[1]{kind,value,datatype,language}:\n'
    terms = header + '  "literal","text","",""\n'
    triples = terms + 'triples[1]{s,p,o}:\n'

    @pytest.mark.parametrize(
        ('source', 'diagnostic'),
        [
            ('', 'invalid TOON table terms'),
            (header, 'missing TOON row'),
            (header + '   "uri","urn:x","",""', 'exactly two spaces'),
            (header + '  \t"uri","urn:x","",""', 'exactly two spaces'),
            (triples + '  \u20280,0,0', 'exactly two spaces'),
            (triples + ' 0,0,0', 'exactly two spaces'),
            (header + '  "unknown","x","",""', 'invalid TOON term'),
            (header + '  "blank","","",""', 'invalid TOON term metadata'),
            (
                header + '  "literal","x","urn:type","en"',
                'invalid TOON term metadata',
            ),
            (triples + '  0,1,2', 'invalid TOON term reference'),
            (triples + '  0,true,0', 'invalid TOON term reference'),
            (triples + '  0,0,0', 'invalid RDF triple'),
            (terms + 'triples[0]{s,p,o}:\nextra', 'extra TOON data'),
        ],
        ids=(
            'missing-table missing-row extra-space tab unicode-indent short-indent '
            'unknown-kind blank-id literal-metadata '
            'index-range boolean-index literal-subject trailing-data'
        ).split(),
    )
    def test_invalid_serialization(
        self: Self,
        source: str,
        diagnostic: str,
    ) -> None:
        """
        Check TOON table structure, term metadata, and triple references.

        Parameters
        ----------
        source, diagnostic : str
            Invalid input and expected diagnostic.
        """
        with pytest.raises(ValueError, match=diagnostic):
            from_toon(source)

    def test_roundtrip(self: Self) -> None:
        """Preserve blank nodes, language tags, and typed literals."""
        graph = Graph().parse(
            data='@prefix e: <urn:example:> . e:a e:b [ e:c "café"@fr; e:d 42 ] .',
            format='ttl',
        )
        encoded = toon(graph)
        restored = from_toon(encoded)
        assert isomorphic(graph, restored)
        assert toon(restored) == encoded


# !SECTION
