"""
:mod:`modellang_core.interop.graphview` module.

Normalize graph statements independently of source spelling and blank node
IDs.
"""

from __future__ import annotations

import json
from collections.abc import Iterator
from typing import Any

from rdflib import OWL, RDF, RDFS, SKOS, BNode, Graph
from rdflib.namespace import DCTERMS, PROV
from rdflib.term import Node as RDFNode

from .exchange import M

# SECTION: CONSTANTS


PAGE = """<!doctype html><html lang=en><meta charset=utf-8><meta name=viewport content="width=device-width, initial-scale=1"><title>MODEL · Graph explorer</title>
<style>
*{box-sizing:border-box}body{font:16px system-ui;color:#152f41;background:#f4f5ef;margin:5vw auto;padding:0 4%;max-width:1150px}header{color:#007565;letter-spacing:.15em;font:bold 13px monospace}h1{font:46px Georgia;margin:12px 0 20px}main{display:grid;grid-template-columns:230px 1fr;gap:24px}input,button{font:inherit;color:inherit;border:1px solid #ced7d4;padding:12px;background:white;border-radius:8px;overflow-wrap:anywhere}input,nav button{display:block;width:100%;text-align:left;margin-bottom:5px}button{cursor:pointer}button:hover{border-color:#007565}button.active{background:#133545;color:white}small{display:block;font-size:12px;opacity:.8}article{background:white;padding:24px;border-radius:16px;overflow-wrap:anywhere}h2{margin:0}code{color:#52646b}section{display:grid;grid-template-columns:1fr minmax(80px,22%) 1fr;align-items:center;margin-top:20px}span{text-align:center;color:#006f60;font-size:13px;border-bottom:2px solid;padding-bottom:4px}aside{border-left:3px solid #dd9f45;padding:8px 12px;background:#fff8ea;margin:10px 0;font-size:14px}footer{margin:18px 0;color:#516372;font-size:14px}@media(max-width:650px){main{display:block}nav{max-height:180px;overflow:auto}article{padding:12px;margin-top:15px}button{padding:8px;font-size:14px}}
</style><header>MODEL / 09 &nbsp; KNOWLEDGE GRAPH</header><h1></h1><main><div><input type=search placeholder="Find a node" aria-label="Find a node"><nav></nav></div><article aria-live=polite></article></main><footer>Choose a node to explore its direct connections. Arrows show direction. Gold notes identify sources.</footer>
<script>
const [title,nodes,links]=DATA_HERE, $=s=>document.querySelector(s);
$('h1').textContent=title;
function add(parent,tag,txt){let e=document.createElement(tag);e.textContent=txt;parent.append(e);return e}
function button(parent,i,current){let b=add(parent,'button',nodes[i][0]);add(b,'small',nodes[i][1]);if(i===current)b.className='active';b.onclick=()=>show(i);return b}
function show(i){
const a=$('article'),nav=$('nav');nav.replaceChildren();a.replaceChildren();
nodes.forEach((n,k)=>{if(n.join(' ').toLowerCase().includes($('input').value.toLowerCase()))button(nav,k,i)});
if(!nodes.length)return;
add(a,'h2',nodes[i][0]);add(a,'code',nodes[i][2]);
for(const [x,p,y,notes] of links){if(x!==i&&y!==i&&p!==i)continue;
const label=typeof p==='number'?nodes[p][0]:p;
let r=add(a,'section','');button(r,x,i);add(r,'span',label+(p==='equivalent'?' ↔':' →'));button(r,y,i);
for(const [src,cite,score] of notes)add(a,'aside',[cite,src,score&&'Confidence '+score].filter(Boolean).join(' · '))}
$('input').oninput=()=>show(i)}
show(Math.max(0,nodes.findIndex(n=>n[1]==='Individual')))
</script></html>"""


# !SECTION


# SECTION: PROTECTED FUNCTIONS


def _required(
    graph: Graph,
    subject: RDFNode,
    predicate: RDFNode,
) -> RDFNode:
    """
    Read a required property of a restriction or statement.

    Parameters
    ----------
    graph : Graph
        Graph containing the structured resource.
    subject, predicate : RDFNode
        Resource and property to resolve.

    Returns
    -------
    RDFNode
        Object of the property.

    Raises
    ------
    ValueError
        If the resource lacks the required property.
    """
    value = graph.value(subject, predicate)
    if value is None:
        raise ValueError(f'missing {predicate} on {subject}')
    return value


# !SECTION


# SECTION: FUNCTIONS


def diff(
    before: Graph,
    after: Graph,
) -> dict[str, Any]:
    """
    Compare graph meaning and list additions and removals.

    Parameters
    ----------
    before : Graph
        Original graph.
    after : Graph
        Graph to compare with the original.

    Returns
    -------
    dict
        Equivalence verdict and statement differences.
    """
    a, m = meaning(before)
    b, n = meaning(after)
    return dict(
        equivalent=a == b,
        added=sorted(b - a),
        removed=sorted(a - b),
        metadata_added=sorted(n - m),
        metadata_removed=sorted(m - n),
    )


def evidence(
    g: Graph,
) -> Iterator[tuple[tuple[RDFNode, ...], tuple[str, ...]]]:
    """
    Enumerate provenance records for graph statements.

    Parameters
    ----------
    g : Graph
        RDF graph to inspect.

    Yields
    ------
    tuple
        Statement and its associated evidence.
    """
    for b in g.subjects(RDF.type, RDF.Statement):
        yield (
            tuple(_required(g, b, p) for p in (RDF.subject, RDF.predicate, RDF.object)),
            tuple(
                str(value) if (value := g.value(b, p)) is not None else ''
                for p in (
                    PROV.wasDerivedFrom,
                    DCTERMS.bibliographicCitation,
                    M.confidence,
                )
            ),
        )


def html(
    g: Graph,
) -> str:
    """
    Embed a graph in a self-contained HTML view.

    Link predicates use node indices for declared properties and strings
    for built-in relationships. Display names need not be unique.

    Parameters
    ----------
    g : Graph
        RDF graph to inspect.

    Returns
    -------
    str
        Standalone graph viewer page.
    """
    names = {
        s: str(o)
        for s, o in g.subject_objects(M.identifier)
        if not isinstance(s, BNode)
    }
    nodes: list[list[str]] = []
    links = []
    ids = {}

    def node(
        s: RDFNode,
    ) -> int:
        """
        Assign a display identifier to a graph resource.

        Parameters
        ----------
        s : object
            RDF resource to identify.

        Returns
        -------
        int
            Stable identifier used in the rendered graph.
        """
        if s not in ids:
            kind = (
                'Class'
                if (s, RDF.type, OWL.Class) in g
                else 'Individual'
                if (s, RDF.type, OWL.NamedIndividual) in g
                else 'Property'
                if s in names
                else 'Value'
            )
            ids[s] = len(nodes)
            nodes.append([names.get(s, str(s)), kind, s.n3()])
        return ids[s]

    for s in sorted(names, key=str):
        if (s, RDF.type, OWL.Ontology) not in g:
            node(s)
    labels: dict[RDFNode, str] = {
        RDF.type: 'is a',
        RDFS.subClassOf: 'subclass of',
        OWL.disjointWith: 'disjoint with',
        OWL.equivalentClass: 'equivalent',
        OWL.equivalentProperty: 'equivalent',
        RDFS.domain: 'domain',
        RDFS.range: 'range',
        M.minimum: 'min',
        M.maximum: 'max',
    }
    notes = list(evidence(g))
    for s, p, o in sorted(records(g)):
        if p in (SKOS.prefLabel, SKOS.altLabel) or (p == RDF.type and o not in names):
            continue
        links.append(
            [
                node(s),
                ids[p] if p in names else labels.get(p, str(p)),
                node(o),
                [info for t, info in notes if t == (s, p, o)],
            ],
        )
    title = names.get(next(g.subjects(RDF.type, OWL.Ontology)), 'MODEL')
    return PAGE.replace(
        'DATA_HERE',
        json.dumps([title, nodes, links]).replace('<', '\\u003c'),
    )


def meaning(
    g: Graph,
) -> tuple[set[str], set[str]]:
    """
    Separate normalized graph content from its evidence.

    Parameters
    ----------
    g : Graph
        RDF graph to inspect.

    Returns
    -------
    tuple
        Normalized statements and provenance.
    """
    annotations = {
        json.dumps([[t.n3() for t in triple], info], ensure_ascii=False)
        for triple, info in evidence(g)
    }
    edges: set[tuple[RDFNode, RDFNode, RDFNode]] = set()
    classes = set(g.subjects(RDF.type, OWL.Class))
    props = set(g.subjects(RDF.type, OWL.DatatypeProperty)) | set(
        g.subjects(RDF.type, OWL.ObjectProperty),
    )
    for s, p, o in records(g):
        if p in (SKOS.prefLabel, SKOS.altLabel):
            annotations.add(' '.join(x.n3() for x in (s, p, o)))
        elif p == OWL.equivalentClass:
            edges.update([(s, RDFS.subClassOf, o), (o, RDFS.subClassOf, s)])
        elif p == OWL.equivalentProperty:
            edges.update([(s, p, o), (o, p, s)])
        else:
            edges.add((s, p, o))
    while True:
        old = len(edges)
        index: dict[RDFNode, list[tuple[RDFNode, RDFNode]]] = {}
        for s, p, o in edges:
            index.setdefault(s, []).append((p, o))
        for s, p, o in list(edges):
            if p in (RDFS.subClassOf, RDF.type) and o in classes:
                for q, v in index[o]:
                    if q == RDFS.subClassOf and v != s:
                        edges.add((s, p, v))
                    if q in props:
                        edges.add((s, q, v))
            if p in props:
                for q, v in index[p]:
                    if q == OWL.equivalentProperty:
                        edges.add((s, v, o))
            if p == OWL.equivalentProperty:
                for q, v in index[o]:
                    if q == p and v != s:
                        edges.add((s, p, v))
        if len(edges) == old:
            break
    return {
        ' '.join(t.n3() for t in row)
        for row in edges
        if not (row[1] == RDFS.subClassOf and row[0] == row[2])
    }, annotations


def records(
    g: Graph,
) -> Iterator[tuple[RDFNode, RDFNode, RDFNode]]:
    """
    Enumerate normalized statements from the RDF graph.

    Parameters
    ----------
    g : Graph
        RDF graph to inspect.

    Yields
    ------
    tuple
        Normalized subject, predicate, and object.
    """
    for s, p, o in g:
        if isinstance(s, BNode) or p == M.identifier or o == OWL.Ontology:
            continue
        if isinstance(o, BNode):
            yield s, _required(g, o, OWL.onProperty), _required(g, o, OWL.hasValue)
        else:
            yield s, p, o


# !SECTION
