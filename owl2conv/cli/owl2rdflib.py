"""
.. module:: owl2rdflib

owl2rdflib
******

:Description: owl2rdflib

    Generates a python file with a RDFlib Namespace object with the classes and attributes of a owl file

:Authors:
    bejar

:Version:

:Date:  16/12/2020
"""
import argparse
import re
import time
from pathlib import Path

from rdflib import Graph, RDF, OWL, URIRef

from owl2conv.owlobjects import chop, get_label


def write_vocabulary(f, sections):
    """
    Writes the vocabulary terms grouped by sections

    :param f:
    :param sections: list of (section title, terms)
    :return:
    """
    total = sum(len(terms) for _, terms in sections)
    written = 0
    for i, (title, terms) in enumerate(sections):
        if i:
            f.write('\n')
        f.write(f'        # {title}\n')
        for term in terms:
            written += 1
            suffix = ',' if written < total else ''
            f.write(f'        {str(term)!r}{suffix}\n')


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument('--input', required=True, help='Input file')
    parser.add_argument('--output', default=None, help='Output file')
    parser.add_argument('--labels',  action='store_true', default=False, help='use labels for generating names')
    parser.add_argument('--format', required=True, choices=['xml', 'turtle'], help='File format')
    parser.add_argument('--namespace', default=None,
                        help='Namespace URI to use when the ontology has no owl:Ontology declaration')

    args = parser.parse_args(argv)
    if args.output is None:
        out = Path(args.input).with_suffix('')
    else:
        out = Path(args.output)
        if out.suffix.lower() == '.py':
            out = out.with_suffix('')
    module = out.name
    identifier = re.sub(r'\W|^(?=\d)', '_', module).upper()

    g = Graph()
    g.parse(args.input, format=args.format)

    name = (lambda c: get_label(c, g)) if args.labels else chop
    cls = [name(c) for c in g.subjects(RDF.type, OWL.Class)
           if c != OWL.Thing and isinstance(c, URIRef)]
    opr = [name(c) for c in g.subjects(RDF.type, OWL.ObjectProperty)
           if isinstance(c, URIRef)]
    dpr = [name(c) for c in g.subjects(RDF.type, OWL.DatatypeProperty)
           if isinstance(c, URIRef)]
    inst = [name(c) for c in g.subjects(RDF.type, OWL.NamedIndividual)
            if isinstance(c, URIRef)]
    for terms in (cls, opr, dpr, inst):
        terms.sort(key=str)

    onto = args.namespace if args.namespace is not None else g.value(predicate=RDF.type, object=OWL.Ontology)
    if onto is None:
        onto = Path(args.input).resolve().as_uri() + '#'
    onto = URIRef(str(onto))

    with open(str(out) + '.py', 'w') as f:
        f.write("\"\"\"\n")
        f.write(f".. module:: {module}\n")
        f.write("\n Translated by owl2rdflib\n")
        f.write(f"\n Translated to RDFlib from ontology {onto}\n")
        f.write(f"\n :Date {time.strftime('%d/%m/%Y %H:%M:%S', time.localtime())}\n")

        f.write("\"\"\"\n")
        f.write("from rdflib import URIRef\n")
        f.write("from rdflib.namespace import ClosedNamespace\n")

        f.write("\n")
        f.write(f"{identifier} =  ClosedNamespace(\n")
        f.write(f"    uri=URIRef({str(onto)!r}),\n")
        f.write("    terms=[\n")
        write_vocabulary(f, [('Classes', cls),
                             ('Object properties', opr),
                             ('Data properties', dpr),
                             ('Named Individuals', inst)])
        f.write("    ]\n")
        f.write(")\n")


if __name__ == '__main__':
    main()
