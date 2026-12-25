"""
:mod:`modellang_core.exchange` module.

RDF graph profile shared by the serializers, graph view and semantic diff.
"""

from __future__ import annotations

import json
import re
from collections import defaultdict
from collections.abc import Iterator
from decimal import Decimal
from pathlib import Path
from typing import Any

from rdflib import (
    OWL,
    RDF,
    RDFS,
    SKOS,
    XSD,
    BNode,
    Graph,
    Namespace,
)
from rdflib import (
    Literal as L,
)
from rdflib import (
    URIRef as U,
)
from rdflib.compare import to_canonical_graph
from rdflib.namespace import DCTERMS as DC
from rdflib.namespace import PROV
from rdflib.term import Node as RDFNode

from .identity import edge, uri
from .logic import Atom
from .syntax import parse
from .validation import validate_theory

# SECTION: CONSTANTS


M = Namespace('urn:model:metadata:')
TYPES = {
    'Natural': XSD.nonNegativeInteger,
    'PositiveInteger': XSD.positiveInteger,
    'Boolean': XSD.boolean,
}
FORMATS = {
    'ttl': 'turtle',
    'turtle': 'turtle',
    'rdf': 'xml',
    'xml': 'xml',
    'owl': 'xml',
    'jsonld': 'json-ld',
    'json-ld': 'json-ld',
    'nt': 'nt',
    'toon': 'toon',
}


# !SECTION


# SECTION: FUNCTIONS


def build(
    source: str,
    path: Path | None = None,
    project: bool = False,
) -> tuple[Graph, list[str]]:
    """
    Build the RDF graph and identify unsupported features.

    Parameters
    ----------
    source : str
        Source text to interpret.
    path : Path, optional
        Location of the source or artifact.
    project : bool, optional
        Whether to project supported statements from a larger theory.

    Returns
    -------
    tuple
        RDF graph and list of unsupported features.

    Raises
    ------
    ValueError
        If the input lacks a typed schema or uses unsupported features.
    """
    name, facts, rules, _ = parse(source, path)
    if not hasattr(facts, 'signatures'):
        raise ValueError(
            'graph exchange requires a typed ontology',
        )
    if any(p.startswith('¬') for p, _, _ in facts) or any(
        a[0].startswith('¬') for r in rules for a in (*r.body, r.head)
    ):
        raise ValueError(
            'RDF exchange cannot encode explicit negative literals. Keep this ontology in .model format.',
        )
    validate_theory(facts, rules)
    meta = facts.schema
    unsupported = [
        r.name for r in rules if not edge(r) and not r.name.startswith('equivalent(')
    ]
    unsupported.extend(
        n for kind, n, _ in meta.get('formulas', []) if kind in ('axiom', 'definition')
    )
    unsupported.extend(meta.get('mathematics', {}))
    unsupported.extend(meta.get('uncertain', {}))
    if unsupported and not project:
        raise ValueError(
            'outside the graph profile: '
            + ', '.join(unsupported)
            + '; use --project for a partial graph',
        )
    g = Graph()
    for k, v in (('mdl', M), ('owl', OWL), ('prov', PROV), ('skos', SKOS)):
        g.bind(k, v)

    def ref(
        x: str,
    ) -> U:
        """
        Resolve a MODEL identifier to its graph resource.

        Parameters
        ----------
        x : object
            Left operand or item under consideration.

        Returns
        -------
        URIRef
            Resource identifier for the supplied symbol.
        """
        return U(meta.get('uris', {}).get(x, 'urn:model:' + x.replace('.', ':')))

    ontology = U(meta.get('base_uri', 'urn:model:' + meta['namespace'] + ':'))
    g.add((ontology, RDF.type, OWL.Ontology))
    g.add((ontology, M.identifier, L(name)))
    for symbol in sorted(
        set(facts.declared) | set(meta['individuals']) | set(facts.signatures),
    ):
        s = ref(symbol)
        g.add((s, M.identifier, L(symbol.split('.')[-1])))
        if symbol in facts.signatures:
            sig = facts.signatures[symbol]
            attrib = sig.kind == 'attribute'
            category = OWL.DatatypeProperty if attrib else OWL.ObjectProperty
            g.add((s, RDFS.domain, ref(sig.domain)))
            g.add((s, RDFS.range, TYPES[sig.range] if attrib else ref(sig.range)))
            if sig.minimum:
                g.add((s, M.minimum, L(sig.minimum)))
            if sig.maximum is not None:
                g.add((s, M.maximum, L(sig.maximum)))
        else:
            category = OWL.Class if symbol in facts.declared else OWL.NamedIndividual
        g.add((s, RDF.type, category))
        for lang, words in meta.get('vocabulary', {}).get(symbol, {}).items():
            for i, word in enumerate(words):
                g.add((s, SKOS.altLabel if i else SKOS.prefLabel, L(word, lang=lang)))

    def triple(
        a: Atom,
    ) -> tuple[U, U, U | L]:
        """
        Translate a ground atom to an RDF triple.

        Parameters
        ----------
        a : tuple
            Predicate, subject and object of the assertion.

        Returns
        -------
        tuple
            Subject, predicate and object.
        """
        p, x, y = a
        if p in ('isa', 'subclass'):
            return (ref(x), RDF.type if p == 'isa' else RDFS.subClassOf, ref(y))
        sig = facts.signatures[p]
        return (
            ref(x),
            ref(p),
            ref(y) if sig.kind == 'relation' else L(y, datatype=TYPES[sig.range]),
        )

    for a in facts:
        g.add(triple(a))
    for r in rules:
        if r.name.startswith('equivalent(') or not (e := edge(r)):
            continue
        p, c, d = e
        if p == 'isa':
            g.add(triple(('subclass', c, d)))
        else:
            subject, predicate, obj = triple(e)
            b = BNode()
            g.add((subject, RDFS.subClassOf, b))
            g.add((b, RDF.type, OWL.Restriction))
            g.add((b, OWL.onProperty, predicate))
            g.add((b, OWL.hasValue, obj))
    for kind, x, y in meta.get('equivalent', []):
        a, b = sorted((ref(x), ref(y)))
        g.add(
            (a, OWL.equivalentClass if kind == 'class' else OWL.equivalentProperty, b),
        )
    for key, record in meta.get('provenance', {}).items():
        s, p, o = triple(record['statement'])
        b = BNode()
        for pred, obj in (
            (RDF.type, RDF.Statement),
            (RDF.subject, s),
            (RDF.predicate, p),
            (RDF.object, o),
            (PROV.wasDerivedFrom, U(record['source'])),
            (M.identifier, L(key.split('.')[-1])),
        ):
            g.add((b, pred, obj))
        if 'citation' in record:
            g.add((b, DC.bibliographicCitation, L(record['citation'])))
        if 'confidence' in record:
            g.add((b, M.confidence, L(Decimal(record['confidence']))))
    return g, unsupported


def encode(
    g: Graph,
    fmt: str,
) -> str:
    """
    Serialize a graph in the requested exchange format.

    Parameters
    ----------
    g : Graph
        RDF graph to inspect.
    fmt : str
        Source or serialization format.

    Returns
    -------
    str
        Serialized graph text.
    """
    if FORMATS[fmt] == 'toon':
        return toon(g)
    return g.serialize(format=FORMATS[fmt]).rstrip()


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
        kind = (
            'uri'
            if isinstance(t, U)
            else 'blank'
            if isinstance(t, BNode)
            else 'literal'
        )
        row = (
            kind,
            str(t),
            str(t.datatype or '') if kind == 'literal' else '',
            t.language or '' if kind == 'literal' else '',
        )
        lines.append('  ' + ','.join(json.dumps(x, ensure_ascii=False) for x in row))
    lines.append(f'triples[{len(canonical)}]{{s,p,o}}:')
    lines.extend(
        '  ' + ','.join(map(str, row))
        for row in sorted(tuple(ids[t] for t in tr) for tr in canonical)
    )
    return '\n'.join(lines)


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
    lines = iter(text.splitlines())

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
        fields : sequence
            Table columns in expected order.

        Yields
        ------
        list
            Decoded values of one table row.

        Raises
        ------
        ValueError
            If the requested table or its columns are invalid.
        """
        header = next(lines, '')
        m = re.fullmatch(name + r'\[([0-9]+)\]\{' + fields + r'\}:', header)
        if not m:
            raise ValueError('invalid TOON table ' + name)
        for _ in range(int(m[1])):
            line = next(lines, '')
            if not line.startswith('  '):
                raise ValueError('missing TOON row')
            yield json.loads('[' + line.strip() + ']')

    terms = []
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
        if datatype:
            uri(datatype)
        terms.append(
            U(uri(value))
            if kind == 'uri'
            else BNode(value)
            if kind == 'blank'
            else L(value, datatype=datatype or None, lang=language or None),
        )
    for row in rows('triples', 's,p,o'):
        if len(row) != 3 or not all(
            type(i) is int and 0 <= i < len(terms) for i in row
        ):
            raise ValueError('invalid TOON term reference')
        s, p, o = (terms[i] for i in row)
        if isinstance(s, L) or not isinstance(p, U):
            raise ValueError('invalid RDF triple')
        g.add((s, p, o))
    if next(lines, None) is not None:
        raise ValueError('extra TOON data')
    return g


def read_graph(
    text: str,
    fmt: str,
) -> Graph:
    """
    Parse a supported graph serialization.

    Parameters
    ----------
    text : str
        Source text to interpret.
    fmt : str
        Source or serialization format.

    Returns
    -------
    Graph
        Decoded RDF statements.

    Raises
    ------
    ValueError
        If the graph cannot be decoded in the selected format.
    """
    if fmt == 'toon':
        try:
            return from_toon(text)
        except (TypeError, ValueError, AttributeError) as exc:
            raise ValueError(f'invalid TOON: {exc}') from None
    if FORMATS[fmt] == 'xml' and re.search(r'<!\s*(DOCTYPE|ENTITY)', text, re.I):
        raise ValueError('XML entities and doctypes are disabled')
    if FORMATS[fmt] == 'json-ld':

        def check(
            obj: object,
        ) -> None:
            """
            Validate the object of a graph statement.

            Parameters
            ----------
            obj : object
                Object to inspect or serialize.

            Raises
            ------
            ValueError
                If the JSON-LD input is outside the expanded graph profile.
            """
            if isinstance(obj, list):
                for v in obj:
                    check(v)
            elif isinstance(obj, dict):
                for k, v in obj.items():
                    if k in ('@graph', '@included'):
                        raise ValueError('use a single expanded JSON-LD array')
                    if k == '@import' or (
                        k == '@context' and not (isinstance(v, dict) or v is None)
                    ):
                        raise ValueError('remote JSON-LD contexts are disabled')
                    check(v)

        check(json.loads(text))
    g = Graph()
    try:
        g.parse(
            data=text,
            format=FORMATS[fmt],
            publicID='https://invalid.example/model-input/',
        )
    except Exception as exc:
        raise ValueError(f'invalid {fmt} graph: {exc}') from None
    return g


def restore(
    g: Graph,
) -> str:
    """
    Reconstruct a MODEL ontology from the supported RDF profile.

    Parameters
    ----------
    g : Graph
        RDF graph to inspect.

    Returns
    -------
    str
        Native ontology source.

    Raises
    ------
    ValueError
        If the graph cannot be represented by a single supported ontology.
    """
    left = set(g)
    groups = defaultdict(list)
    used = set(
        'Natural PositiveInteger Boolean true false isa is_a has_a is has subclass'.split(),
    )
    names = {}

    def take(
        s: RDFNode,
        p: RDFNode,
        default: RDFNode | None = None,
    ) -> RDFNode | None:
        """
        Read a single property with a fallback for missing values.

        Parameters
        ----------
        s : object
            RDF subject resource.
        p : URIRef
            RDF predicate identifying the property.
        default : object, optional
            Fallback when no value is present.

        Returns
        -------
        object
            Unique value or the supplied fallback.

        Raises
        ------
        ValueError
            If the property violates the required cardinality.
        """
        vals = list(g.objects(s, p))
        if not vals:
            return default
        if len(vals) != 1:
            raise ValueError(f'expected one {p} on {s}')
        left.discard((s, p, vals[0]))
        return vals[0]

    def address(
        x: RDFNode,
    ) -> str:
        """
        Delimit a validated resource address.

        Parameters
        ----------
        x : object
            Left operand or item under consideration.

        Returns
        -------
        str
            Absolute URI in angle brackets.

        Raises
        ------
        ValueError
            If the resource lacks an absolute identifier.
        """
        if not isinstance(x, U) or str(x).startswith(
            'https://invalid.example/model-input/',
        ):
            raise ValueError(f'expected absolute RDF identifier, got {x}')
        return '<' + uri(str(x)) + '>'

    def safe(
        x: RDFNode,
    ) -> str:
        """
        Validate text for direct inclusion in MODEL syntax.

        Parameters
        ----------
        x : object
            Left operand or item under consideration.

        Returns
        -------
        str
            Validated literal text.

        Raises
        ------
        ValueError
            If the literal cannot be represented in MODEL.
        """
        if (
            not isinstance(x, L)
            or len(str(x).splitlines()) != 1
            or str(x) != str(x).strip()
            or '#' in x
            or '\t' in x
        ):
            raise ValueError('unsupported literal')
        return str(x)

    def label(
        s: RDFNode,
    ) -> str:
        """
        Recover a local label for a graph subject.

        Parameters
        ----------
        s : object
            RDF subject resource.

        Returns
        -------
        str
            Identifier associated with the subject.
        """
        v = take(s, M.identifier)
        stem = (
            safe(v) if v is not None else re.split(r'[/#:]', str(s).rstrip('/#:'))[-1]
        )
        stem = re.sub('[^a-zA-Z0-9_]', '_', stem) or 'Item'
        if not (stem[0].isalpha() or stem[0] == '_'):
            stem = 'N' + stem
        k = stem
        i = 1
        while k in used:
            i += 1
            k = f'{stem}_{i}'
        used.add(k)
        return k

    def typed(
        kind: RDFNode,
    ) -> set[RDFNode]:
        """
        Collect resources declared with a given type.

        Parameters
        ----------
        kind : str
            Category of declaration or operation.

        Returns
        -------
        set
            Resources matching the requested type.
        """
        result = set(g.subjects(RDF.type, kind))
        for s in result:
            left.discard((s, RDF.type, kind))
        return result

    roots = typed(OWL.Ontology)
    if len(roots) > 1:
        raise ValueError('multiple ontologies')
    root = next(iter(roots), None)
    header = [
        'ontology: ' + (label(root) if root is not None else 'Imported'),
        'version: 1',
    ]
    if root is not None:
        header.append('base_uri: ' + address(root))
    classes = typed(OWL.Class) | typed(RDFS.Class)
    individuals = typed(OWL.NamedIndividual)
    attrs = typed(OWL.DatatypeProperty)
    rels = typed(OWL.ObjectProperty)
    statements = typed(RDF.Statement)
    restrictions = typed(OWL.Restriction)
    for s, p, o in left:
        if p in (OWL.equivalentClass, RDFS.subClassOf):
            classes.add(s)
            if o not in restrictions:
                classes.add(o)
        if p == RDF.type:
            if str(o).startswith((str(OWL), str(RDF), str(RDFS))):
                raise ValueError(f'unsupported type {o}')
            individuals.add(s)
            classes.add(o)
        if p in attrs | rels:
            individuals.add(s)
            if p in rels:
                individuals.add(o)
        if p == RDFS.domain or (p == RDFS.range and s in rels):
            classes.add(o)
    symbols = classes | individuals | attrs | rels
    if not symbols or len(symbols) != sum(
        map(len, [classes, individuals, attrs, rels]),
    ):
        raise ValueError('expected distinct classes, properties and individuals')
    for s in sorted(symbols):
        address(s)
        names[s] = label(s)
        groups['uris'].append(names[s] + ': ' + address(s))
        if s in classes | individuals:
            groups['classes' if s in classes else 'individuals'].append('- ' + names[s])
        langs = defaultdict(list)
        for p in (SKOS.prefLabel, RDFS.label, SKOS.altLabel):
            for word in sorted(g.objects(s, p)):
                left.remove((s, p, word))
                lang = word.language or 'und'
                if '|' in safe(word) or (langs[lang] and p == SKOS.prefLabel):
                    raise ValueError('invalid preferred label')
                langs[lang].append(str(word))
        if langs:
            groups['vocabulary'].append(names[s] + ':')
            for lang, words in sorted(langs.items()):
                groups['vocabulary'].append('  ' + lang + ': ' + ' | '.join(words))

    def name(
        x: RDFNode | None,
    ) -> str:
        """
        Look up the assigned MODEL identifier.

        Parameters
        ----------
        x : object
            Left operand or item under consideration.

        Returns
        -------
        str
            Name assigned during graph import.

        Raises
        ------
        ValueError
            If the resource has no declaration.
        """
        if x not in names:
            raise ValueError(f'undeclared term {x}')
        return names[x]

    ranges = {}
    for p in sorted(attrs | rels):
        domain = name(take(p, RDFS.domain))
        rng = take(p, RDFS.range)
        ranges[p] = rng
        target = {v: k for k, v in TYPES.items()}.get(rng) if p in attrs else name(rng)
        if not target:
            raise ValueError(f'unsupported datatype {rng}')
        rows = groups['attributes' if p in attrs else 'relations']
        rows.extend([name(p) + ':', '  domain: ' + domain, '  range: ' + target])
        lo, hi = take(p, M.minimum, L(0)), take(p, M.maximum, L('*'))
        if not str(lo).isdigit() or not (str(hi).isdigit() or str(hi) == '*'):
            raise ValueError('invalid bounds')
        rows.append(f'  cardinality: {lo}..{hi}')

    def value(
        p: RDFNode,
        o: RDFNode,
    ) -> str:
        """
        Format an object according to the predicate signature.

        Parameters
        ----------
        p : URIRef
            RDF predicate identifying the property.
        o : object
            RDF object to translate.

        Returns
        -------
        str
            MODEL token representing the object.

        Raises
        ------
        ValueError
            If the object conflicts with the predicate type.
        """
        if p in rels:
            return name(o)
        if (
            p not in attrs
            or not isinstance(o, L)
            or o.datatype != ranges[p]
            or o.ill_typed
        ):
            raise ValueError(f'invalid typed value {o}')
        return safe(o)

    pairs = defaultdict(list)
    rendered = {}
    for s, p, o in sorted(list(left)):
        if (s, p, o) not in left:
            continue
        if p == RDFS.subClassOf and o in restrictions:
            prop = take(o, OWL.onProperty)
            val = value(prop, take(o, OWL.hasValue))
            groups.setdefault('has_a', [])
            groups['has_a'].append((name(s), name(prop), val))
            restrictions.remove(o)
        elif p in (RDFS.subClassOf, OWL.equivalentClass, OWL.equivalentProperty):
            if p == OWL.equivalentProperty and not {s, o} <= attrs | rels:
                raise ValueError('unknown property')
            pairs['is_a' if p == RDFS.subClassOf else 'equivalent', name(s)].append(
                name(o),
            )
            if p == RDFS.subClassOf:
                rendered[s, p, o] = name(s) + ' subclass ' + name(o)
        elif p == RDF.type or p in attrs | rels:
            phrase = (
                'is_a ' + name(o)
                if p == RDF.type
                else ('has_a ' if p in attrs else '') + name(p) + ' ' + value(p, o)
            )
            rendered[s, p, o] = name(s) + ' ' + phrase
            groups['facts'].append('- ' + rendered[s, p, o])
        else:
            continue
        left.remove((s, p, o))
    for (section, k), items in sorted(pairs.items()):
        groups[section].append(k + ': [' + ', '.join(sorted(items)) + ']')
    last = None
    for owner, prop, val in sorted(groups.pop('has_a', [])):
        if owner != last:
            groups['has_a'].append(owner + ':')
        last = owner
        groups['has_a'].append(f'  {prop}: {val}')
    for b in sorted(statements):
        t = tuple(take(b, p) for p in (RDF.subject, RDF.predicate, RDF.object))
        if t not in rendered:
            raise ValueError('unasserted evidence')
        rows = groups['provenance']
        rows.append(label(b) + ':')
        rows.extend(
            [
                '  statement: ' + rendered[t],
                '  source: ' + address(take(b, PROV.wasDerivedFrom)),
            ],
        )
        for k, p in (
            ('citation', DC.bibliographicCitation),
            ('confidence', M.confidence),
        ):
            v = take(b, p)
            if v is not None:
                rows.append(f'  {k}: ' + safe(v))
    if left or restrictions:
        raise ValueError(
            'unsupported RDF statements: ' + str(next(iter(left or restrictions))),
        )
    for k, lines in groups.items():
        if lines:
            header.extend([k + ':'] + ['  ' + line for line in lines])
    out = '\n'.join(header)
    build(out)
    return out


# !SECTION
