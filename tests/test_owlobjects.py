from rdflib import Graph, Literal, URIRef
from rdflib.namespace import RDF, RDFS, OWL, XSD

from owl2conv.owlobjects import (assign_symbols, chop, clips_comment,
                                 clips_string, clips_symbol, get_label,
                                 graphviz_record, owlclass)


def test_chop():
    assert chop(URIRef('http://example.org/onto#A')) == 'A'
    assert chop(URIRef('http://example.org/onto/A')) == 'A'
    assert chop(URIRef('http://example.org/onto#')) == 'onto'
    assert chop(URIRef('urn:example:A')) == 'urn:example:A'
    assert chop(Literal('a/b')) == 'b'
    assert chop(['a', 'b']) == ['a', 'b']


def test_clips_helpers():
    assert clips_symbol('has name') == 'has_name'
    assert clips_symbol('A(B)') == 'A_B_'
    assert clips_string('say "hi"') == 'say \\"hi\\"'
    assert clips_comment('a\n b') == 'a b'
    assert graphviz_record('a|{b}') == 'a\\|\\{b\\}'


def test_assign_symbols():
    a = owlclass(URIRef('http://example.org/a#Person'))
    b = owlclass(URIRef('http://example.org/b#Person'))
    c = owlclass(URIRef('http://example.org/a#Animal'))

    assign_symbols([b, a, c])

    assert c.symbol == 'Animal'
    assert a.symbol == 'Person'
    assert b.symbol == 'Person_2'


def test_get_label():
    g = Graph()
    uri = URIRef('http://example.org/A')
    g.add((uri, RDFS.label, Literal('A label')))

    assert str(get_label(uri, g)) == 'A label'
    assert get_label(URIRef('http://example.org/B'), g) == 'B'


def test_property_types_and_range():
    g = Graph()
    person = URIRef('http://example.org/Person')
    prop = URIRef('http://example.org/hasFriend')
    g.add((prop, RDF.type, OWL.ObjectProperty))
    g.add((prop, RDF.type, OWL.FunctionalProperty))
    g.add((prop, RDFS.domain, person))
    g.add((prop, RDFS.range, person))

    c = owlclass(person)
    c.get_attributes_from_graph(g)
    c.get_properties_from_graph(g)
    p = c.properties[prop]

    assert p.functional
    assert not p.is_datatype()
    assert p.attributes[RDFS.range] == [person]


def test_datatype_property():
    g = Graph()
    person = URIRef('http://example.org/Person')
    prop = URIRef('http://example.org/age')
    g.add((prop, RDF.type, OWL.DatatypeProperty))
    g.add((prop, RDFS.domain, person))
    g.add((prop, RDFS.range, XSD.integer))

    c = owlclass(person)
    c.get_attributes_from_graph(g)
    c.get_properties_from_graph(g)
    p = c.properties[prop]

    assert p.is_datatype()
    assert p.datatype_name() == 'INTEGER'
