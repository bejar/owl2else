from rdflib import Graph, URIRef
from rdflib.namespace import OWL

from owl2conv.hierarchy import build_hierarchy


MI = """
@prefix : <http://example.org/mi#> .
@prefix owl: <http://www.w3.org/2002/07/owl#> .
@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .

:Mammal a owl:Class .
:Pet a owl:Class .
:Dog a owl:Class ; rdfs:subClassOf :Mammal, :Pet .
:Animal a owl:Class ; rdfs:subClassOf owl:Thing .
"""

DIAMOND = """
@prefix : <http://example.org/diamond#> .
@prefix owl: <http://www.w3.org/2002/07/owl#> .
@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .

:A a owl:Class .
:B a owl:Class ; rdfs:subClassOf :A .
:C a owl:Class ; rdfs:subClassOf :A .
:D a owl:Class ; rdfs:subClassOf :B, :C .
"""

CYCLE = """
@prefix : <http://example.org/cycle#> .
@prefix owl: <http://www.w3.org/2002/07/owl#> .
@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .

:X a owl:Class ; rdfs:subClassOf :Y .
:Y a owl:Class ; rdfs:subClassOf :X .
"""


def ontology(data):
    return Graph().parse(data=data, format='turtle')


def test_multiple_inheritance():
    classes, order, children = build_hierarchy(ontology(MI))
    mammal = URIRef('http://example.org/mi#Mammal')
    pet = URIRef('http://example.org/mi#Pet')
    dog = URIRef('http://example.org/mi#Dog')

    assert OWL.Thing not in classes
    assert {p.uriref for p in classes[dog].parents} == {mammal, pet}
    assert dog in children[mammal]
    assert dog in children[pet]
    assert order.index(classes[mammal]) < order.index(classes[dog])
    assert order.index(classes[pet]) < order.index(classes[dog])


def test_diamond_is_not_duplicated():
    classes, order, children = build_hierarchy(ontology(DIAMOND))
    a, b, c, d = (URIRef(f'http://example.org/diamond#{n}') for n in 'ABCD')

    assert children[a] == {b, c}
    assert children[b] == {d}
    assert children[c] == {d}
    assert len(order) == 4
    assert order.index(classes[a]) < order.index(classes[b]) < order.index(classes[d])
    assert order.index(classes[a]) < order.index(classes[c]) < order.index(classes[d])


def test_cycle_does_not_break():
    classes, order, _ = build_hierarchy(ontology(CYCLE))

    assert len(classes) == 2
    assert len(order) == 2
