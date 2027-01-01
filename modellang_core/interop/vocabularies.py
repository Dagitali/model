"""
:mod:`modellang_core.interop.vocabularies` module.

Map RDF vocabulary terms and simple SHACL shapes to typed graph signatures.
"""

from rdflib import OWL, RDF, RDFS, SKOS, XSD, BNode, Graph, Namespace
from rdflib import Literal as L
from rdflib import URIRef as U
from rdflib.namespace import SH
from rdflib.term import Node as RDFNode

# SECTION: CONSTANTS


M = Namespace('urn:model:metadata:')
TYPES = {
    'Natural': XSD.nonNegativeInteger,
    'PositiveInteger': XSD.positiveInteger,
    'Boolean': XSD.boolean,
}
DATATYPES = {iri: name for name, iri in TYPES.items()}


# !SECTION


# SECTION: FUNCTIONS


def add_signature(
    graph: Graph,
    prop: U,
    domain: U,
    target: U,
    minimum: int,
    maximum: int | None,
) -> None:
    """
    Emit a signature and its equivalent snapshot bounds.

    Parameters
    ----------
    graph : Graph
        Destination graph.
    prop, domain, target : URIRef
        Predicate, subject class, and value class or scalar type.
    minimum, maximum : int or None
        Inclusive count bounds with None for an unbounded maximum.
    """
    scalar = target in DATATYPES
    shape = BNode()
    graph.add((prop, RDF.type, OWL.DatatypeProperty if scalar else OWL.ObjectProperty))
    graph.add((prop, RDFS.domain, domain))
    graph.add((prop, RDFS.range, target))
    graph.add((shape, RDF.type, SH.PropertyShape))
    graph.add((shape, SH.targetClass, domain))
    graph.add((shape, SH.path, prop))
    graph.add((shape, SH.datatype if scalar else SH['class'], target))
    if minimum:
        graph.add((shape, SH.minCount, L(minimum)))
        graph.add((prop, M.minimum, L(minimum)))
    if maximum is not None:
        graph.add((shape, SH.maxCount, L(maximum)))
        graph.add((prop, M.maximum, L(maximum)))


def normalize(
    graph: Graph,
    omitted: list[str] | None,
) -> Graph:
    """
    Expand supported shorthand into explicit signatures on a private graph.

    Parameters
    ----------
    graph : Graph
        Input graph, left unchanged.
    omitted : list of str or None
        Collect explicitly projected annotations, or reject them by default.

    Returns
    -------
    Graph
        Graph with normalized property declarations and cardinalities.

    Raises
    ------
    ValueError
        If constraints disagree or exceed the supported shape profile.
    """
    g = Graph()
    g += graph
    unsupported = sorted(
        {
            str(p)
            for p in g.predicates()
            if str(p).startswith(str(SH))
            and p
            not in {
                SH.path,
                SH.property,
                SH.targetClass,
                SH['class'],
                SH.datatype,
                SH.minCount,
                SH.maxCount,
            }
        },
    )
    if unsupported:
        raise ValueError('unsupported SHACL constraints: ' + ', '.join(unsupported))
    annotations = {
        RDFS.comment,
        SKOS.definition,
        SKOS.note,
        SKOS.hiddenLabel,
        OWL.versionInfo,
    }
    losses = sorted((s, p, o) for s, p, o in g if p in annotations)
    if losses:
        details = [f'{s.n3()} {p.n3()} {o.n3()}' for s, p, o in losses]
        if omitted is None:
            raise ValueError(
                'unsupported RDF annotations: '
                + '; '.join(details)
                + '; use --project to omit',
            )
        omitted.extend(details)
        for triple in losses:
            g.remove(triple)

    # SKOS concepts are individuals. Hierarchy links are ordinary relations.
    for link in (SKOS.broader, SKOS.narrower, SKOS.related):
        if any(g.triples((None, link, None))):
            g.add((link, RDF.type, OWL.ObjectProperty))
            g.add((link, RDFS.domain, SKOS.Concept))
            g.add((link, RDFS.range, SKOS.Concept))
            for subject, obj in list(g.subject_objects(link)):
                g.add((subject, RDF.type, SKOS.Concept))
                g.add((obj, RDF.type, SKOS.Concept))

    for node in set(g.subjects(RDF.type, SH.NodeShape)):
        target = _single(g, node, SH.targetClass)
        shapes = set(g.objects(node, SH.property))
        if not isinstance(target, U) or not shapes:
            raise ValueError(
                'SHACL NodeShape requires one named targetClass and property shapes',
            )
        for shape in shapes:
            g.add((shape, SH.targetClass, target))
            g.add((shape, RDF.type, SH.PropertyShape))
        for pred in (SH.property, SH.targetClass):
            g.remove((node, pred, None))
        g.remove((node, RDF.type, SH.NodeShape))

    for shape in set(g.subjects(RDF.type, SH.PropertyShape)):
        target = _single(g, shape, SH.targetClass)
        path = _single(g, shape, SH.path)
        if not isinstance(target, U) or not isinstance(path, U):
            raise ValueError(
                'SHACL requires one named targetClass and a simple IRI path',
            )
        datatype = _single(g, shape, SH.datatype)
        resource = _single(g, shape, SH['class'])
        if datatype is not None and resource is not None:
            raise ValueError(f'conflicting SHACL class and datatype for {path}')
        if datatype is not None and datatype not in DATATYPES:
            raise ValueError(f'unsupported SHACL datatype {datatype}')
        if resource is not None and (
            not isinstance(resource, U) or resource.startswith(str(XSD))
        ):
            raise ValueError(f'expected named SHACL class for {path}')
        g.add((path, RDFS.domain, target))
        if datatype is not None:
            g.add((path, RDFS.range, datatype))
        if resource is not None:
            g.add((path, RDFS.range, resource))
            g.add((path, RDF.type, OWL.ObjectProperty))
        for pred, bound in ((SH.minCount, M.minimum), (SH.maxCount, M.maximum)):
            count = _single(g, shape, pred)
            if count is not None:
                if (
                    not isinstance(count, L)
                    or count.datatype != XSD.integer
                    or count.ill_typed
                    or int(count) < 0
                ):
                    raise ValueError(f'invalid SHACL {pred} on {path}')
                g.add((path, bound, count))
                _single(g, path, bound)
        g.add((path, RDF.type, RDF.Property))
        for pred in (
            SH.targetClass,
            SH.path,
            SH.datatype,
            SH['class'],
            SH.minCount,
            SH.maxCount,
        ):
            g.remove((shape, pred, None))
        g.remove((shape, RDF.type, SH.PropertyShape))

    for prop in set(g.subjects(RDF.type, RDF.Property)) | set(g.subjects(RDFS.domain)):
        domain = _single(g, prop, RDFS.domain)
        target = _single(g, prop, RDFS.range)
        if not isinstance(domain, U) or not isinstance(target, U):
            raise ValueError(f'expected one named domain and range for {prop}')
        if target.startswith(str(XSD)) and target not in DATATYPES:
            raise ValueError(f'unsupported datatype {target}')
        kind = OWL.DatatypeProperty if target in DATATYPES else OWL.ObjectProperty
        if (prop, RDF.type, OWL.ObjectProperty) in g and kind == OWL.DatatypeProperty:
            raise ValueError(f'conflicting object property and datatype for {prop}')
        if (prop, RDF.type, OWL.DatatypeProperty) in g and kind == OWL.ObjectProperty:
            raise ValueError(f'unsupported datatype {target}')
        g.remove((prop, RDF.type, RDF.Property))
        g.add((prop, RDF.type, kind))
    return g


# !SECTION


# SECTION: PROTECTED FUNCTIONS


def _single(
    graph: Graph,
    subject: RDFNode,
    predicate: RDFNode,
) -> RDFNode | None:
    """
    Read an optional constraint without choosing between conflicting values.

    Parameters
    ----------
    graph : Graph
        Source graph.
    subject, predicate : RDFNode
        Shape or property and its constraint.

    Returns
    -------
    RDFNode or None
        Unique value when supplied.

    Raises
    ------
    ValueError
        If more than one distinct value is present.
    """
    values = set(graph.objects(subject, predicate))
    if len(values) > 1:
        raise ValueError(f'expected one {predicate} on {subject}')
    return next(iter(values), None)


# !SECTION
