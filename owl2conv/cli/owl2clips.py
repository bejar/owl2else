"""
.. module:: owl2clips

owl2clips
******

:Description: owl2clips

    Transforms an OWL ontology to COOL CLIPS Language

:Authors:
    bejar

:Version:

:Date:  08/05/2020
"""
import argparse
import sys
import time
from pathlib import Path

from rdflib import Graph, RDF, OWL

from owl2conv.hierarchy import build_hierarchy
from owl2conv.owlobjects import assign_symbols, owlinstance


def get_individuals(g, cdict):
    """
    Obtains all instances
    :return:
    """
    # get all the individuals
    r = g.subjects(RDF.type, OWL.NamedIndividual)

    lins = []
    for i in r:
        ins = owlinstance(i)
        ins.get_attributes_from_graph(g)
        try:
            ins.get_info_from_graph(g, cdict)
        except NameError as e:
            print(f'owl2clips: warning: {e}, skipping instance', file=sys.stderr)
            continue
        lins.append(ins)

    lins.sort(key=lambda i: str(i.uriref))
    return lins


def generate_individuals_clips(individuals, f, graph, labels, symbols):
    """
    Generates all the individuals and writes them to a file in CLIPS syntax
    :param individuals:
    :return:
    """
    f.write("(definstances instances\n")
    for i in individuals:
        f.write(i.toCLIPS(graph, labels, symbols))
        f.write("\n")
    f.write(")\n")


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument('--input',  required=True, help='Input file')
    parser.add_argument('--output', default=None, help='Output file')
    parser.add_argument('--format', required=True, choices=['xml', 'turtle'], help='File format')
    parser.add_argument('--labels',  action='store_true', default=False, help='use labels for generating names')

    args = parser.parse_args(argv)
    if args.output is None:
        out = str(Path(args.input).with_suffix('.clp'))
    else:
        out = args.output

    g = Graph()
    g.parse(args.input, format=args.format)

    print(f'OWL2CLIPS: translating {args.input} to CLIPS ...')

    classes, order, _ = build_hierarchy(g)

    if not classes:
        raise SystemExit('OWL2CLIPS: no classes found in the ontology')

    # CLIPS requires every superclass to be defined before its subclasses,
    # so the edges that close a subClassOf cycle are dropped
    position = {c.uriref: i for i, c in enumerate(order)}
    for c in order:
        kept = [p for p in c.parents if position[p.uriref] < position[c.uriref]]
        if len(kept) != len(c.parents):
            dropped = len(c.parents) - len(kept)
            print(f'owl2clips: warning: subClassOf cycle around {c.uriref}, '
                  f'dropping {dropped} superclass(es)', file=sys.stderr)
        c.parents = kept

    assign_symbols(order, args.labels)
    assign_symbols([p for c in order for p in c.properties.values()], args.labels)

    with open(out, 'w') as f:
        f.write(";;; ---------------------------------------------------------\n")
        f.write(f";;; {out}\n")
        f.write(";;; Translated by owl2clips\n")
        f.write(f";;; Translated to CLIPS from ontology {args.input}\n")
        f.write(f";;; :Date {time.strftime('%d/%m/%Y %H:%M:%S', time.localtime())}\n")
        f.write("\n")

        for c in order:
            f.write(c.toCLIPS(args.labels))
            f.write("\n")

        classes_dict = {c.uriref: c for c in order}

        individuals = get_individuals(g, classes_dict)
        assign_symbols(individuals, args.labels)
        symbols = {i.uriref: i.symbol for i in individuals}

        generate_individuals_clips(individuals, f, g, args.labels, symbols)


if __name__ == '__main__':
    main()
