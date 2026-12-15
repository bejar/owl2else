import graphviz
import pytest
from rdflib import Graph, URIRef

from owl2conv.cli.owl2clips import main as clips_main
from owl2conv.cli.owl2plot import main as plot_main, plot_hierarchy
from owl2conv.cli.owl2rdflib import main as rdflib_main
from owl2conv.hierarchy import build_hierarchy, selected_classes
from owl2conv.owlobjects import assign_symbols


MI = """
@prefix : <http://example.org/mi#> .
@prefix owl: <http://www.w3.org/2002/07/owl#> .
@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .
@prefix xsd: <http://www.w3.org/2001/XMLSchema#> .

<http://example.org/mi> a owl:Ontology .

:Mammal a owl:Class .
:Pet a owl:Class .
:Person a owl:Class .
:Dog a owl:Class ; rdfs:subClassOf :Mammal, :Pet .

:hasName a owl:DatatypeProperty ; rdfs:domain :Mammal ; rdfs:range xsd:string .
:hasOwner a owl:ObjectProperty ; rdfs:domain :Pet ; rdfs:range :Person .

:rex a owl:NamedIndividual, :Dog ; :hasName "Rex" ; :hasOwner :john .
:john a owl:NamedIndividual, :Person .
"""

VOCAB = """
@prefix : <http://example.org/vocab#> .
@prefix owl: <http://www.w3.org/2002/07/owl#> .

:Animal a owl:Class .
:Dog a owl:Class .
"""

EMPTY = """
@prefix owl: <http://www.w3.org/2002/07/owl#> .
<http://example.org/empty> a owl:Ontology .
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


def write_file(tmp_path, text, name):
    path = tmp_path / name
    path.write_text(text)
    return path


def test_owl2clips_multiple_inheritance(tmp_path):
    src = write_file(tmp_path, MI, 'mi.ttl')
    out = tmp_path / 'mi.clp'

    clips_main(['--input', str(src), '--format', 'turtle', '--output', str(out)])

    text = out.read_text()
    assert '(is-a Mammal Pet)' in text
    assert '(hasName "Rex")' in text
    assert '(hasOwner [john])' in text


def test_owl2clips_empty_ontology(tmp_path):
    src = write_file(tmp_path, EMPTY, 'empty.ttl')
    out = tmp_path / 'empty.clp'

    with pytest.raises(SystemExit):
        clips_main(['--input', str(src), '--format', 'turtle', '--output', str(out)])

    assert not out.exists()


def test_owl2rdflib_without_ontology_header(tmp_path):
    src = write_file(tmp_path, VOCAB, 'vocab.ttl')

    rdflib_main(['--input', str(src), '--format', 'turtle',
                 '--output', str(tmp_path / 'vocab')])

    generated = tmp_path / 'vocab.py'
    assert generated.exists()

    scope = {}
    exec(generated.read_text(), scope)
    ns = scope['VOCAB']
    assert str(ns.Animal).endswith('#Animal')
    assert str(ns.Dog).endswith('#Dog')


def test_owl2plot_selected_classes():
    classes, order, children = build_hierarchy(Graph().parse(data=DIAMOND, format='turtle'))
    b = URIRef('http://example.org/diamond#B')
    d = URIRef('http://example.org/diamond#D')

    selected = selected_classes(classes, order, children, False, 'B')

    assert selected == {b, d}


def test_owl2plot_draws_all_parents():
    classes, order, children = build_hierarchy(Graph().parse(data=DIAMOND, format='turtle'))
    assign_symbols(order)
    symbols = {c.uriref: c.symbol for c in order}
    u = graphviz.Digraph()

    plot_hierarchy(u, order, children, False, symbols, set(classes))

    assert 'D -> B' in u.source
    assert 'D -> C' in u.source


def test_owl2plot_missing_topclass(tmp_path, capsys):
    src = write_file(tmp_path, DIAMOND, 'diamond.ttl')

    plot_main(['--input', str(src), '--format', 'turtle',
               '--output', str(tmp_path / 'out.pdf'), '--topclass', 'Nope'])

    assert 'Top class does not exists' in capsys.readouterr().out
