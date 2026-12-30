"""
:mod:`modellang_core.interop.toon` module.

Serialize and restore canonical RDF graph tables in TOON.
"""

import json
import re
from collections.abc import Iterator
from io import StringIO
from typing import Any

from rdflib import BNode, Graph, Literal, URIRef
from rdflib.compare import to_canonical_graph

from ..ontology.identity import uri

# SECTION: FUNCTIONS


def from_toon(
    text: str,
) -> Graph:
    """
    Decode a tabular RDF graph.

    Parameters
    ----------
    text : str
        Source text to interpret.

    Returns
    -------
    Graph
        Graph reconstructed from table rows.

    Raises
    ------
    ValueError
        If a table or RDF term is malformed.
    """
    # Unicode separators are legal inside JSON string cells.
    lines = StringIO(text, newline=None)

    def rows(
        name: str,
        fields: str,
    ) -> Iterator[list[Any]]:
        """
        Decode the rows of a named table.

        Parameters
        ----------
        name : str
            Identifier to look up or declare.
        fields : str
            Comma-separated columns in expected order.

        Yields
        ------
        list
            Decoded values of one table row.

        Raises
        ------
        ValueError
            If the requested table or its columns are invalid.
        """
        header = next(lines, '').removesuffix('\n')
        m = re.fullmatch(name + r'\[([0-9]+)\]\{' + fields + r'\}:', header)
        if not m:
            raise ValueError('invalid TOON table ' + name)
        for _ in range(int(m[1])):
            line = next(lines, '')
            if not line:
                raise ValueError('missing TOON row')
            if not line.startswith('  ') or line[2:3].isspace():
                raise ValueError('expected exactly two spaces before a TOON row')
            yield json.loads('[' + line[2:] + ']')

    terms: list[URIRef | BNode | Literal] = []
    g = Graph()
    for kind, value, datatype, language in rows(
        'terms',
        'kind,value,datatype,language',
    ):
        if not all(
            isinstance(t, str) for t in (kind, value, datatype, language)
        ) or kind not in ('uri', 'blank', 'literal'):
            raise ValueError('invalid TOON term')
        if (
            (kind != 'literal' and (datatype or language))
            or (datatype and language)
            or (kind == 'blank' and not value)
        ):
            raise ValueError('invalid TOON term metadata')
        if kind == 'uri':
            terms.append(URIRef(uri(value)))
        elif kind == 'blank':
            terms.append(BNode(value))
        else:
            if datatype:
                uri(datatype)
            terms.append(
                Literal(value, datatype=datatype or None, lang=language or None),
            )
    for row in rows('triples', 's,p,o'):
        if len(row) != 3 or not all(
            type(i) is int and 0 <= i < len(terms) for i in row
        ):
            raise ValueError('invalid TOON term reference')
        s, p, o = (terms[i] for i in row)
        if isinstance(s, Literal) or not isinstance(p, URIRef):
            raise ValueError('invalid RDF triple')
        g.add((s, p, o))
    if next(lines, None) is not None:
        raise ValueError('extra TOON data')
    return g


def toon(
    g: Graph,
) -> str:
    """
    Render graph statements as tabular text.

    Parameters
    ----------
    g : Graph
        RDF graph to inspect.

    Returns
    -------
    str
        Text containing the graph tables.
    """
    canonical = to_canonical_graph(g)
    terms = sorted({t for row in canonical for t in row}, key=lambda t: t.n3())
    ids = {t: i for i, t in enumerate(terms)}
    lines = [f'terms[{len(terms)}]{{kind,value,datatype,language}}:']
    for t in terms:
        if isinstance(t, Literal):
            row = ('literal', str(t), str(t.datatype or ''), t.language or '')
        else:
            row = ('uri' if isinstance(t, URIRef) else 'blank', str(t), '', '')
        lines.append('  ' + ','.join(json.dumps(x, ensure_ascii=False) for x in row))
    lines.append(f'triples[{len(canonical)}]{{s,p,o}}:')
    lines.extend(
        '  ' + ','.join(map(str, row))
        for row in sorted(tuple(ids[t] for t in tr) for tr in canonical)
    )
    return '\n'.join(lines)


# !SECTION
