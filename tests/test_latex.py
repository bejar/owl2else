import sys
from pathlib import Path

import pytest
from rdflib import Graph, URIRef

from owl2conv import document
from owl2conv.cli import owl2latex as latex
from owl2conv.hierarchy import build_hierarchy
from owl2conv.mermaid import mermaid_symbol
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
:hasAge a owl:DatatypeProperty ; rdfs:domain :Pet ; rdfs:range xsd:integer .
:hasOwner a owl:ObjectProperty ; rdfs:domain :Pet ; rdfs:range :Person .
"""

LABELLED = r"""
@prefix : <http://example.org/lab#> .
@prefix owl: <http://www.w3.org/2002/07/owl#> .
@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .

:A a owl:Class ; rdfs:label "A & B_100% {x}" .
"""

EMPTY = """
@prefix owl: <http://www.w3.org/2002/07/owl#> .
<http://example.org/empty> a owl:Ontology .
"""


def ontology(data):
    return Graph().parse(data=data, format='turtle')


def fake_renderer(monkeypatch):
    rendered = []

    def render(source, output):
        rendered.append(Path(output))
        Path(output).write_bytes(b'%PDF-fake')

    monkeypatch.setattr(latex, 'render_mermaid', render)
    return rendered


def test_latex_escape():
    assert latex.latex_escape('A & B_100% {x} #1 ~ ^ \\') == (
        r'A \& B\_100\% \{x\} \#1 \textasciitilde{} \textasciicircum{} \textbackslash{}')


def test_applicable_data_properties():
    classes, _, _ = build_hierarchy(ontology(MI))
    dog = classes[URIRef('http://example.org/mi#Dog')]

    data = document.applicable_data_properties(dog)

    assert [str(p.uriref) for p, _ in data] == [
        'http://example.org/mi#hasAge',
        'http://example.org/mi#hasName',
    ]
    assert {str(owner.uriref) for _, owner in data} == {
        'http://example.org/mi#Mammal',
        'http://example.org/mi#Pet',
    }
    assert document.applicable_data_properties(dog, direct_only=True) == []


def test_class_diagram_contains_data_properties():
    classes, _, _ = build_hierarchy(ontology(MI))
    dog = classes[URIRef('http://example.org/mi#Dog')]
    data = document.applicable_data_properties(dog)

    assign_symbols([dog], sanitizer=mermaid_symbol)
    assign_symbols([p for p, _ in data], sanitizer=mermaid_symbol)
    source = document.class_diagram(dog, data, False)

    assert '+INTEGER hasAge' in source
    assert '+STRING hasName' in source


def test_main_generates_document(tmp_path, monkeypatch):
    rendered = fake_renderer(monkeypatch)
    src = tmp_path / 'mi.ttl'
    src.write_text(MI)
    out = tmp_path / 'mi.doc.tex'

    latex.main(['--input', str(src), '--format', 'turtle', '--output', str(out)])

    text = (tmp_path / 'mi.doc.tex').read_text()
    assert r'\section{Ontology information}' in text
    assert r'\section{Class hierarchy}' in text
    assert r'\section{Classes}' in text
    assert r'\section{Object properties}' in text
    assert r'\section{Data properties}' in text
    assert r'\subsection{Mammal}' in text
    assert r'\subsection{Dog}' in text
    assert 'Mammal <|-- Dog' in text
    assert 'Pet <|-- Dog' in text
    assert 'hasOwner' in text
    assert 'hasName' in text
    assert (tmp_path / 'mi.doc_figures' / 'hierarchy.pdf').exists()
    assert len(rendered) == 5  # hierarchy + four classes


def test_figures_fit_page(tmp_path, monkeypatch):
    fake_renderer(monkeypatch)
    src = tmp_path / 'mi.ttl'
    src.write_text(MI)

    latex.main(['--input', str(src), '--format', 'turtle',
                '--output', str(tmp_path / 'mi.tex')])

    text = (tmp_path / 'mi.tex').read_text()
    assert (r'\includegraphics[width=1.0\linewidth,height=0.8\textheight,keepaspectratio]'
            in text)
    assert (r'\includegraphics[width=0.9\linewidth,height=0.65\textheight,keepaspectratio]'
            in text)
    assert r'\begin{figure}[p]' in text
    assert r'\begin{figure}[htbp]' in text
    assert r'\begin{figure}[H]' not in text
    assert r'\usepackage{float}' not in text


def test_topclass_filters_classes(tmp_path, monkeypatch):
    fake_renderer(monkeypatch)
    src = tmp_path / 'mi.ttl'
    src.write_text(MI)

    latex.main(['--input', str(src), '--format', 'turtle',
                '--output', str(tmp_path / 'mi.tex'), '--topclass', 'Dog'])

    text = (tmp_path / 'mi.tex').read_text()
    assert r'\subsection{Dog}' in text
    assert r'\subsection{Mammal}' not in text


def test_labels_are_escaped(tmp_path, monkeypatch):
    fake_renderer(monkeypatch)
    src = tmp_path / 'lab.ttl'
    src.write_text(LABELLED)

    latex.main(['--input', str(src), '--format', 'turtle',
                '--output', str(tmp_path / 'lab.tex'), '--labels'])

    text = (tmp_path / 'lab.tex').read_text()
    assert r'A \& B\_100\% \{x\}' in text


def test_missing_mermaidx(tmp_path, monkeypatch):
    monkeypatch.setitem(sys.modules, 'mermaidx', None)
    src = tmp_path / 'mi.ttl'
    src.write_text(MI)

    with pytest.raises(SystemExit):
        latex.main(['--input', str(src), '--format', 'turtle',
                    '--output', str(tmp_path / 'mi.tex')])


def test_empty_ontology(tmp_path, monkeypatch):
    fake_renderer(monkeypatch)
    src = tmp_path / 'empty.ttl'
    src.write_text(EMPTY)

    with pytest.raises(SystemExit):
        latex.main(['--input', str(src), '--format', 'turtle',
                    '--output', str(tmp_path / 'empty.tex')])


def test_compile_latex(tmp_path, monkeypatch):
    calls = []
    monkeypatch.setattr(latex.shutil, 'which', lambda name: '/usr/bin/latexmk')
    monkeypatch.setattr(latex.subprocess, 'run',
                        lambda cmd, cwd, check: calls.append((cmd, cwd, check)))

    tex = tmp_path / 'doc.tex'
    latex.compile_latex(tex)

    assert calls == [
        (['/usr/bin/latexmk', '-pdf', '-interaction=nonstopmode',
          '-halt-on-error', 'doc.tex'], str(tmp_path), True)
    ]
