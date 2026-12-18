import sys
import types

import pytest
from rdflib import Graph

from owl2conv.cli import owl2mermaid as mermaid
from owl2conv.hierarchy import build_hierarchy, selected_classes


MI = """
@prefix : <http://example.org/mi#> .
@prefix owl: <http://www.w3.org/2002/07/owl#> .
@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .
@prefix xsd: <http://www.w3.org/2001/XMLSchema#> .

:Mammal a owl:Class .
:Pet a owl:Class .
:Person a owl:Class .
:Dog a owl:Class ; rdfs:subClassOf :Mammal, :Pet .

:hasName a owl:DatatypeProperty ; rdfs:domain :Mammal ; rdfs:range xsd:string .
:hasOwner a owl:ObjectProperty ; rdfs:domain :Pet ; rdfs:range :Person .
"""

DUPLICATES = """
@prefix a: <http://example.org/a#> .
@prefix b: <http://example.org/b#> .
@prefix owl: <http://www.w3.org/2002/07/owl#> .

a:Person a owl:Class .
b:Person a owl:Class .
"""

LABELLED = r"""
@prefix : <http://example.org/lab#> .
@prefix owl: <http://www.w3.org/2002/07/owl#> .
@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .

:A a owl:Class ; rdfs:label "A \"quoted\" <b>" .
"""

EMPTY = """
@prefix owl: <http://www.w3.org/2002/07/owl#> .
<http://example.org/empty> a owl:Ontology .
"""


def ontology(data):
    return Graph().parse(data=data, format='turtle')


def source_for(data, labels=False, topclass=None):
    classes, order, children = build_hierarchy(ontology(data))
    selected = selected_classes(classes, order, children, labels, topclass)
    return mermaid.mermaid_source(classes, order, children, labels, selected)


def test_mermaid_helpers():
    assert mermaid.mermaid_symbol('has name') == 'has_name'
    assert mermaid.mermaid_symbol('1 class') == '_1_class'
    assert mermaid.mermaid_symbol('') == 'Class'
    assert mermaid.mermaid_label('A "B" <C>') == 'A #quot;B#quot; #lt;C#gt;'


def test_multiple_inheritance():
    source = source_for(MI)

    assert source.startswith('classDiagram\n    direction LR')
    assert 'Mammal <|-- Dog' in source
    assert 'Pet <|-- Dog' in source
    assert 'Pet --> Person : hasOwner' in source
    assert '+STRING hasName' in source


def test_topclass_limits_diagram():
    source = source_for(MI, topclass='Pet')

    assert 'class Pet["Pet"]' in source
    assert 'class Dog["Dog"]' in source
    assert 'class Mammal["Mammal"]' not in source
    assert 'Pet <|-- Dog' in source
    assert 'Mammal <|-- Dog' not in source


def test_labels_are_escaped():
    source = source_for(LABELLED, labels=True)

    assert '["A #quot;quoted#quot; #lt;b#gt;"]' in source


def test_duplicate_names_get_unique_ids():
    source = source_for(DUPLICATES)

    assert 'class Person["Person"]' in source
    assert 'class Person_2["Person"]' in source


def test_render_uses_mermaidx(tmp_path, monkeypatch):
    calls = []

    class FakeDiagram:
        def save(self, output):
            calls.append(output)

    fake = types.SimpleNamespace(render=lambda source: FakeDiagram())
    monkeypatch.setitem(sys.modules, 'mermaidx', fake)

    source = tmp_path / 'x.mmd'
    source.write_text('classDiagram\n')
    output = tmp_path / 'x.svg'
    mermaid.render_mermaid(source, output)

    assert calls == [str(output)]


def test_render_without_mermaidx(tmp_path, monkeypatch):
    monkeypatch.setitem(sys.modules, 'mermaidx', None)

    with pytest.raises(SystemExit):
        mermaid.render_mermaid(tmp_path / 'x.mmd', tmp_path / 'x.svg')


def test_render_svg_with_mermaidx(tmp_path):
    pytest.importorskip('mermaidx')

    source = tmp_path / 'x.mmd'
    source.write_text('classDiagram\n    class A\n')
    output = tmp_path / 'x.svg'

    mermaid.render_mermaid(source, output)

    assert output.exists()
    assert '<svg' in output.read_text()


def test_main_writes_source(tmp_path):
    src = tmp_path / 'mi.ttl'
    src.write_text(MI)
    out = tmp_path / 'mi.mmd'

    mermaid.main(['--input', str(src), '--format', 'turtle', '--output', str(out)])

    assert out.exists()
    assert 'classDiagram' in out.read_text()


def test_main_infers_png_and_renders(tmp_path, monkeypatch):
    calls = []
    monkeypatch.setattr(mermaid, 'render_mermaid',
                        lambda source, output: calls.append((source, output)))

    src = tmp_path / 'mi.ttl'
    src.write_text(MI)

    mermaid.main(['--input', str(src), '--format', 'turtle',
                  '--output', str(tmp_path / 'mi.png')])

    assert calls == [(tmp_path / 'mi.mmd', tmp_path / 'mi.png')]
    assert (tmp_path / 'mi.mmd').exists()


def test_main_empty_ontology(tmp_path):
    src = tmp_path / 'empty.ttl'
    src.write_text(EMPTY)

    with pytest.raises(SystemExit):
        mermaid.main(['--input', str(src), '--format', 'turtle',
                      '--output', str(tmp_path / 'empty.mmd')])
