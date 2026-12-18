import base64
import shutil
import subprocess
import sys
import zipfile

import pytest
from rdflib import Graph

from owl2conv import document
from owl2conv.cli import owl2odt


PNG = base64.b64decode(
    'iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg==')

MI = """
@prefix : <http://example.org/mi#> .
@prefix owl: <http://www.w3.org/2002/07/owl#> .
@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .
@prefix xsd: <http://www.w3.org/2001/XMLSchema#> .

<http://example.org/mi> a owl:Ontology .

:Mammal a owl:Class .
:Pet a owl:Class .
:Person a owl:Class ; rdfs:label "Person Label" .
:Dog a owl:Class ; rdfs:subClassOf :Mammal, :Pet .

:hasName a owl:DatatypeProperty ; rdfs:domain :Mammal ; rdfs:range xsd:string .
:hasAge a owl:DatatypeProperty ; rdfs:domain :Pet ; rdfs:range xsd:integer .
:hasOwner a owl:ObjectProperty ; rdfs:domain :Pet ; rdfs:range :Person .
"""

EMPTY = """
@prefix owl: <http://www.w3.org/2002/07/owl#> .
<http://example.org/empty> a owl:Ontology .
"""


def ontology(data):
    return Graph().parse(data=data, format='turtle')


def fake_renderer(monkeypatch):
    rendered = []

    def render(source, output, **options):
        rendered.append((output, options))
        output.write_bytes(PNG)

    monkeypatch.setattr(owl2odt, 'render_mermaid', render)
    return rendered


def content_xml(path):
    with zipfile.ZipFile(path) as archive:
        return archive.read('content.xml').decode('utf-8')


def test_png_size(tmp_path):
    image = tmp_path / 'pixel.png'
    image.write_bytes(PNG)

    assert owl2odt.png_size(image) == (1, 1)


def test_fit_size_keeps_aspect_ratio():
    width, height = owl2odt.fit_size(1000, 500, 17, 21)
    assert (width, height) == (17, 8.5)

    width, height = owl2odt.fit_size(500, 1000, 17, 21)
    assert width == 10.5
    assert height == 21


def test_main_generates_odt(tmp_path, monkeypatch):
    rendered = fake_renderer(monkeypatch)
    src = tmp_path / 'mi.ttl'
    src.write_text(MI)
    out = tmp_path / 'mi.odt'

    owl2odt.main(['--input', str(src), '--format', 'turtle', '--output', str(out)])

    assert out.exists()
    with zipfile.ZipFile(out) as archive:
        names = archive.namelist()
        assert names[0] == 'mimetype'
        assert archive.read('mimetype') == b'application/vnd.oasis.opendocument.text'
        assert 'content.xml' in names
        assert any(name.startswith('Pictures/') for name in names)

    content = content_xml(out)
    for text in ['Ontology information', 'Class hierarchy', 'Classes',
                 'Object properties', 'Data properties', 'Mermaid sources',
                 'Dog', 'hasAge', 'inherited from Mammal']:
        assert text in content

    assert len(rendered) == 5  # hierarchy + four classes
    assert all(options.get('width') == 1600 for _, options in rendered)


def test_topclass_selection():
    doc = document.build_document(ontology(MI), 'mi.ttl', topclass='Dog')

    assert [str(c.get_name(False)) for c in doc.order] == ['Dog']


def test_direct_only_excludes_inherited_data_properties():
    doc = document.build_document(ontology(MI), 'mi.ttl', direct_only=True)
    dog = next(c for c in doc.order if str(c.get_name(False)) == 'Dog')

    assert doc.class_data[dog.uriref] == []


def test_labels_are_used(tmp_path, monkeypatch):
    fake_renderer(monkeypatch)
    src = tmp_path / 'mi.ttl'
    src.write_text(MI)

    owl2odt.main(['--input', str(src), '--format', 'turtle',
                  '--output', str(tmp_path / 'mi.odt'), '--labels'])

    assert 'Person Label' in content_xml(tmp_path / 'mi.odt')


def test_missing_mermaidx(tmp_path, monkeypatch):
    monkeypatch.setitem(sys.modules, 'mermaidx', None)
    src = tmp_path / 'mi.ttl'
    src.write_text(MI)

    with pytest.raises(SystemExit):
        owl2odt.main(['--input', str(src), '--format', 'turtle',
                      '--output', str(tmp_path / 'mi.odt')])


def test_empty_ontology(tmp_path, monkeypatch):
    fake_renderer(monkeypatch)
    src = tmp_path / 'empty.ttl'
    src.write_text(EMPTY)

    with pytest.raises(SystemExit):
        owl2odt.main(['--input', str(src), '--format', 'turtle',
                      '--output', str(tmp_path / 'empty.odt')])


@pytest.mark.skipif(shutil.which('libreoffice') is None,
                    reason='LibreOffice is not installed')
def test_libreoffice_opens_document(tmp_path, monkeypatch):
    fake_renderer(monkeypatch)
    src = tmp_path / 'mi.ttl'
    src.write_text(MI)
    out = tmp_path / 'mi.odt'

    owl2odt.main(['--input', str(src), '--format', 'turtle', '--output', str(out)])
    subprocess.run(['libreoffice', '--headless', '--convert-to', 'pdf',
                    '--outdir', str(tmp_path), str(out)],
                   check=True, capture_output=True)

    assert (tmp_path / 'mi.pdf').exists()
