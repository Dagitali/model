"""
:mod:`modellang_core.interop.exchange` module.

RDF graph profile shared by the serializers, graph view, and semantic diff.
"""

from __future__ import annotations

import json
import re
from collections import defaultdict
from decimal import Decimal
from pathlib import Path

from rdflib import (
    OWL,
    RDF,
    RDFS,
    SKOS,
    XSD,
    BNode,
    Graph,
)
from rdflib import (
    Literal as L,
)
from rdflib import (
    URIRef as U,
)
from rdflib.namespace import DCTERMS as DC
from rdflib.namespace import PROV, SH
from rdflib.term import Node as RDFNode

from ..language.syntax import Facts, parse
from ..language.validation import validate_theory
from ..logic.horn import Atom
from ..ontology.identity import edge, uri
from .toon import from_toon, toon
from .vocabularies import DATATYPES, TYPES, add_signature, normalize
from .vocabularies import M as M

# SECTION: PROTECTED CONSTANTS


_INPUT_BASE = 'https://invalid.example/model-input/'


# !SECTION


# SECTION: CONSTANTS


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
    if not isinstance(facts, Facts) or not hasattr(facts, 'signatures'):
        raise ValueError('graph exchange requires a typed ontology')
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
    exclusions: set[tuple[str, str]] = set()
    for kind, label, formula in meta.get('formulas', []):
        match formula:
            case (
                '∀',
                ('?x',),
                ('¬', ('∧', ('atom', 'isa', '?x', x), ('atom', 'isa', '?x', y))),
            ) if kind == 'axiom' and '.disjoint_with(' in label:
                exclusions.add((x, y))
            case _ if kind in ('axiom', 'definition'):
                unsupported.append(label)
    unsupported.extend(
        section
        for section in (
            'modal',
            'probability',
            'fuzzy',
            'causal',
            'slices',
            'spatial',
            'analogy',
        )
        if meta.get(section)
    )
    for namespace, scope in meta.get('scope_data', {}).items():
        unsupported.extend(
            f'{namespace}.{field}' for field, value in scope.items() if value
        )
    unsupported.extend(meta.get('propositions', ()))
    unsupported.extend(meta.get('predicate_types', ()))
    unsupported.extend(
        f'{term} dictionary metadata' for term in meta.get('term_metadata', {})
    )
    unsupported.extend(meta.get('mathematics', {}))
    unsupported.extend(meta.get('uncertain', {}))
    if unsupported and not project:
        raise ValueError(
            'outside the graph profile: '
            + ', '.join(unsupported)
            + '; use --project with export or graph for a partial graph',
        )
    g = Graph()
    for k, v in (('mdl', M), ('owl', OWL), ('prov', PROV), ('skos', SKOS), ('sh', SH)):
        g.bind(k, v)

    def ref(
        x: str,
    ) -> U:
        """
        Resolve a MODEL identifier to its graph resource.

        Parameters
        ----------
        x : str
            Qualified MODEL identifier.

        Returns
        -------
        URIRef
            Resource identifier for the supplied symbol.
        """
        return U(meta.get('uris', {}).get(x, 'urn:model:' + x.replace('.', ':')))

    def triple(
        a: Atom,
    ) -> tuple[U, U, U | L]:
        """
        Translate a ground atom to an RDF triple.

        Parameters
        ----------
        a : tuple
            Predicate, subject, and object of the assertion.

        Returns
        -------
        tuple
            Subject, predicate, and object.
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
            add_signature(
                g,
                s,
                ref(sig.domain),
                TYPES[sig.range] if attrib else ref(sig.range),
                sig.minimum,
                sig.maximum,
            )
        else:
            category = OWL.Class if symbol in facts.declared else OWL.NamedIndividual
            g.add((s, RDF.type, category))
        for lang, words in meta.get('vocabulary', {}).get(symbol, {}).items():
            for i, word in enumerate(words):
                g.add((s, SKOS.altLabel if i else SKOS.prefLabel, L(word, lang=lang)))

    for atom in facts:
        g.add(triple(atom))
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
    for x, y in exclusions:
        first, second = sorted((ref(x), ref(y)))
        g.add((first, OWL.disjointWith, second))
    for kind, x, y in meta.get('equivalent', []):
        first, second = sorted((ref(x), ref(y)))
        predicate = OWL.equivalentClass if kind == 'class' else OWL.equivalentProperty
        g.add((first, predicate, second))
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
    format_name = FORMATS[fmt]
    return (
        toon(g) if format_name == 'toon' else g.serialize(format=format_name).rstrip()
    )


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
    format_name = FORMATS[fmt]
    if format_name == 'toon':
        try:
            return from_toon(text)
        except (TypeError, ValueError, AttributeError) as exc:
            raise ValueError(f'invalid TOON: {exc}') from None
    if format_name == 'xml' and re.search(r'<!\s*(DOCTYPE|ENTITY)', text, re.I):
        raise ValueError('XML entities and doctypes are disabled')
    if format_name == 'json-ld':

        def check(
            obj: object,
            *,
            context: bool = False,
            terms: dict[str, object] | None = None,
        ) -> None:
            """
            Validate the object of a graph statement.

            Parameters
            ----------
            obj : object
                Object to inspect or serialize.
            context : bool, optional
                Whether the object defines context terms.
            terms : dict, optional
                Active inline definitions for compact property names.

            Raises
            ------
            ValueError
                If the JSON-LD input is outside the expanded graph profile.
            """
            if isinstance(obj, list):
                for v in obj:
                    check(v, context=context, terms=terms)
            elif isinstance(obj, dict):
                active = terms or {}
                if '@context' in obj:
                    local = obj['@context']
                    if local is None:
                        active = {}
                    elif isinstance(local, dict):
                        active = active | local
                    else:
                        raise ValueError('remote JSON-LD contexts are disabled')
                for k, v in obj.items():
                    if k in ('@graph', '@included') or (
                        context
                        and isinstance(v, str)
                        and v in ('@graph', '@included', '@context', '@import')
                    ):
                        raise ValueError('use a single expanded JSON-LD array')
                    if k == '@import':
                        raise ValueError('remote JSON-LD contexts are disabled')
                    if (
                        not context
                        and not k.startswith('@')
                        and ':' not in k
                        and not active.get(k, active.get('@vocab'))
                    ):
                        raise ValueError(f'unmapped JSON-LD property {k}')
                    term = active.get(k)
                    language_map = (
                        isinstance(term, dict) and term.get('@container') == '@language'
                    )
                    check(
                        v,
                        context=context or k == '@context' or language_map,
                        terms=active,
                    )

        data = json.loads(text)
        # An anonymous outer graph with an inline context is one dataset
        # component. Never flatten named graphs or dereference a context.
        if (
            isinstance(data, dict)
            and data.keys() == {'@context', '@graph'}
            and isinstance(data['@context'], dict)
            and isinstance(data['@graph'], list)
        ):
            check(data['@context'], context=True)
            check(data['@graph'], terms=data['@context'])
        else:
            check(data)
    g = Graph()
    try:
        g.parse(
            data=text,
            format=format_name,
            publicID=_INPUT_BASE,
        )
    except Exception as exc:
        raise ValueError(f'invalid {fmt} graph: {exc}') from None
    return g


def restore(
    g: Graph,
    *,
    omitted: list[str] | None = None,
) -> str:
    """
    Reconstruct a MODEL ontology from the supported RDF profile.

    Parameters
    ----------
    g : Graph
        RDF graph to inspect.
    omitted : list of str, optional
        Supply a list to permit and record omitted RDF annotations.

    Returns
    -------
    str
        Native ontology source.

    Raises
    ------
    ValueError
        If the graph cannot be represented by a single supported ontology.
    """
    g = normalize(g, omitted)
    left = set(g)
    groups: defaultdict[str, list[str]] = defaultdict(list)
    used = set(
        'Natural PositiveInteger Boolean true false isa is_a has_a is has subclass'.split(),
    )
    names: dict[RDFNode, str] = {}

    def address(
        x: RDFNode | None,
    ) -> str:
        """
        Delimit a validated resource address.

        Parameters
        ----------
        x : RDFNode or None
            Resource to validate.

        Returns
        -------
        str
            Absolute URI in angle brackets.

        Raises
        ------
        ValueError
            If the resource lacks an absolute identifier.
        """
        if not isinstance(x, U) or x.startswith(_INPUT_BASE):
            raise ValueError(f'expected absolute RDF identifier, got {x}')
        return '<' + uri(str(x)) + '>'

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
            str(literal(v))
            if v is not None
            else re.split(r'[/#:]', str(s).rstrip('/#:'))[-1]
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

    def literal(
        x: RDFNode,
    ) -> L:
        """
        Validate text for direct inclusion in MODEL syntax.

        Parameters
        ----------
        x : RDFNode
            Candidate literal.

        Returns
        -------
        Literal
            Validated text with its original language and datatype.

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
        return x

    def name(
        x: RDFNode | None,
    ) -> str:
        """
        Look up the assigned MODEL identifier.

        Parameters
        ----------
        x : RDFNode or None
            Resource to resolve.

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
        default : RDFNode, optional
            Fallback when no value is present.

        Returns
        -------
        RDFNode or None
            Unique value or the supplied fallback.

        Raises
        ------
        ValueError
            If the property violates the required cardinality.
        """
        objects = g.objects(s, p)
        first = next(objects, None)
        if first is None:
            return default
        if next(objects, None) is not None:
            raise ValueError(f'expected one {p} on {s}')
        left.discard((s, p, first))
        return first

    def typed(
        kind: RDFNode,
    ) -> set[RDFNode]:
        """
        Collect resources declared with a given type.

        Parameters
        ----------
        kind : RDFNode
            RDF type to collect.

        Returns
        -------
        set
            Resources matching the requested type.
        """
        result = set(g.subjects(RDF.type, kind))
        left.difference_update((s, RDF.type, kind) for s in result)
        return result

    def value(
        p: RDFNode | None,
        o: RDFNode | None,
    ) -> str:
        """
        Format an object according to the predicate signature.

        Parameters
        ----------
        p : RDFNode or None
            Property to resolve, if present.
        o : RDFNode or None
            Object to translate, if present.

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
        return str(literal(o))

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
    properties = attrs | rels
    exclusions: defaultdict[RDFNode, set[RDFNode]] = defaultdict(set)
    for s, p, o in left:
        if p == OWL.disjointWith:
            classes.update((s, o))
            exclusions[s].add(o)
        if p in (OWL.equivalentClass, RDFS.subClassOf):
            classes.add(s)
            if o not in restrictions:
                classes.add(o)
        if p == RDF.type:
            if o != SKOS.Concept and str(o).startswith(
                (str(OWL), str(RDF), str(RDFS), str(SH), str(SKOS)),
            ):
                raise ValueError(f'unsupported type {o}')
            individuals.add(s)
            classes.add(o)
        if p in properties:
            individuals.add(s)
            if p in rels:
                individuals.add(o)
        if p == RDFS.domain or (p == RDFS.range and s in rels):
            classes.add(o)
    symbols = classes | individuals | properties
    if not symbols or len(symbols) != sum(
        map(len, (classes, individuals, attrs, rels)),
    ):
        raise ValueError('expected distinct classes, properties and individuals')
    for s in sorted(symbols, key=str):
        resource = address(s)
        local = names[s] = label(s)
        groups['uris'].append(f'{local}: {resource}')
        if s in individuals:
            groups['individuals'].append(f'- {local}')
        langs: defaultdict[str, list[str]] = defaultdict(list)
        for p in (SKOS.prefLabel, RDFS.label, SKOS.altLabel):
            for word in sorted(map(literal, g.objects(s, p))):
                left.remove((s, p, word))
                if word.datatype not in (None, XSD.string, RDF.langString):
                    raise ValueError(f'unsupported label datatype {word.datatype}')
                words = langs[(word.language or 'und').lower()]
                if '|' in word or (words and p == SKOS.prefLabel):
                    raise ValueError('invalid preferred label')
                if str(word) not in words:
                    words.append(str(word))
        if langs:
            groups['vocabulary'].append(f'{local}:')
            for lang, words in sorted(langs.items()):
                groups['vocabulary'].append(f'  {lang}: {' | '.join(words)}')

    for term in sorted(classes, key=str):
        local = name(term)
        if term in exclusions:
            targets = ', '.join(sorted(map(name, exclusions[term])))
            groups['classes'].extend([f'{local}:', f'  disjoint_with: [{targets}]'])
            left.difference_update(
                (term, OWL.disjointWith, obj) for obj in exclusions[term]
            )
        else:
            groups['classes'].append(f'- {local}')

    ranges = {}
    for p in sorted(properties, key=str):
        domain = name(take(p, RDFS.domain))
        rng = take(p, RDFS.range)
        ranges[p] = rng
        if p in attrs:
            target = DATATYPES.get(rng) if isinstance(rng, U) else None
        else:
            target = name(rng)
        if not target:
            raise ValueError(f'unsupported datatype {rng}')
        rows = groups['attributes' if p in attrs else 'relations']
        rows.extend([name(p) + ':', '  domain: ' + domain, '  range: ' + target])
        lo, hi = take(p, M.minimum, L(0)), take(p, M.maximum, L('*'))
        if not str(lo).isdigit() or not (str(hi).isdigit() or str(hi) == '*'):
            raise ValueError('invalid bounds')
        rows.append(f'  cardinality: {lo}..{hi}')

    assignments: defaultdict[str, list[tuple[str, str]]] = defaultdict(list)
    pairs = defaultdict(list)
    rendered = {}
    for s, p, o in sorted(left):
        if (s, p, o) not in left:
            continue
        if p == RDFS.subClassOf and o in restrictions:
            if (o, OWL.hasValue, None) not in g:
                terms = ', '.join(sorted(str(t) for t in g.predicates(o)))
                raise ValueError(f'unsupported OWL restriction on {s}: {terms}')
            prop = take(o, OWL.onProperty)
            val = value(prop, take(o, OWL.hasValue))
            assignments[name(s)].append((name(prop), val))
            restrictions.remove(o)
        elif p in (RDFS.subClassOf, OWL.equivalentClass, OWL.equivalentProperty):
            if p == OWL.equivalentProperty and not {s, o} <= properties:
                raise ValueError('unknown property')
            pairs['is_a' if p == RDFS.subClassOf else 'equivalent', name(s)].append(
                name(o),
            )
            if p == RDFS.subClassOf:
                rendered[s, p, o] = name(s) + ' subclass ' + name(o)
        elif p == RDF.type or p in properties:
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
    for owner, entries in sorted(assignments.items()):
        groups['has_a'].append(f'{owner}:')
        groups['has_a'].extend(f'  {k}: {v}' for k, v in sorted(entries))
    for b in sorted(
        statements,
        key=lambda term: (not isinstance(term, BNode), str(term)),
    ):
        t = tuple(take(b, p) for p in (RDF.subject, RDF.predicate, RDF.object))
        if t not in rendered:
            raise ValueError('unasserted evidence')
        rows = groups['provenance']
        rows.append(f'{label(b)}:')
        rows.append(f'  statement: {rendered[t]}')
        rows.append(f'  source: {address(take(b, PROV.wasDerivedFrom))}')
        for k, p in (
            ('citation', DC.bibliographicCitation),
            ('confidence', M.confidence),
        ):
            v = take(b, p)
            if v is not None:
                rows.append(f'  {k}: {literal(v)}')
    if left or restrictions:
        raise ValueError(
            'unsupported RDF statements: '
            + '; '.join(
                sorted(
                    {f'{p.n3()} {o.n3()}' for _, p, o in left}
                    | {f'unused OWL restriction {node}' for node in restrictions},
                ),
            ),
        )
    for k, lines in groups.items():
        header.append(f'{k}:')
        header.extend(f'  {line}' for line in lines)
    out = '\n'.join(header)
    build(out)
    return out


# !SECTION
