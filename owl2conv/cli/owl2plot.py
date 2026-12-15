"""
.. module:: owl2plot

owl2plot
******

:Description: owl2plot

    Transforms an OWL ontology to a plot using the graphviz library

:Authors:
    bejar

:Version:

:Date:  24/12/2021
"""
import argparse
from pathlib import Path

from rdflib import Graph
import graphviz as gv

from owl2conv.hierarchy import build_hierarchy, selected_classes
from owl2conv.owlobjects import assign_symbols, clips_symbol


def plot_class(graph, node, labels, symbols):
    """
    Adds a class and its property links to the graphviz graph

    :param graph:
    :param node:
    :param labels:
    :param symbols:
    :return:
    """
    _, plabel, links = node.node_text(labels)
    if links:
        for name, nodes in links:
            for n in (nodes if isinstance(nodes, (list, tuple, set)) else [nodes]):
                graph.edge(node.symbol, symbols.get(n, clips_symbol(str(n))),
                           label=name, color='red', headport='l')
    graph.node(node.symbol, label=plabel)


def plot_hierarchy(graph, order, children, labels, symbols, selected):
    """
    Adds the selected classes and their is-a edges to the graphviz graph

    :param graph:
    :param order:
    :param children:
    :param labels:
    :param symbols:
    :param selected:
    :return:
    """
    for c in order:
        if c.uriref in selected:
            plot_class(graph, c, labels, symbols)

    for parent_uri in sorted(children, key=str):
        if parent_uri not in selected:
            continue
        for child_uri in sorted(children[parent_uri], key=str):
            if child_uri in selected:
                graph.edge(symbols[child_uri], symbols[parent_uri], label='is-a')


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument('--input',  required=True, help='Input file')
    parser.add_argument('--output', default=None, help='Output file')
    parser.add_argument('--format', required=True, choices=['xml', 'turtle'], help='File format')
    parser.add_argument('--gformat', default='pdf', choices=['pdf', 'png', 'jpg', 'svg'], help='output format')
    parser.add_argument('--labels',  action='store_true', default=False, help='use labels for generating names')
    parser.add_argument('--dot',  action='store_true', default=False, help='keep dot file')
    parser.add_argument('--topclass',  default=None, help='Plot only a top class')

    args = parser.parse_args(argv)

    gformat = args.gformat

    if args.output is None:
        out = str(Path(args.input).with_suffix(''))
    else:
        out = args.output
        suffix = Path(args.output).suffix.lstrip('.').lower()
        if suffix in ['pdf', 'png', 'jpg', 'svg']:
            out = str(Path(args.output).with_suffix(''))
            gformat = suffix

    g = Graph()
    g.parse(args.input, format=args.format)

    print(f'OWL2PLOT: generating plot from {args.input} ...')

    classes, order, children = build_hierarchy(g)

    if not classes:
        raise SystemExit('OWL2PLOT: no classes found in the ontology')

    assign_symbols(order, args.labels)
    symbols = {c.uriref: c.symbol for c in order}

    selected = selected_classes(classes, order, children, args.labels, args.topclass)

    if not selected:
        print('OWL2PLOT: Top class does not exists')
        return

    u = gv.Digraph(out, format=gformat,
                   graph_attr={'rankdir': 'LR', 'concentrate': 'true'},
                   node_attr={'color': 'lightblue2', 'shape': 'record'})

    plot_hierarchy(u, order, children, args.labels, symbols, selected)

    u.unflatten(stagger=3).render(outfile=f'{out}.{gformat}',
                                 cleanup=not args.dot, quiet=True)


if __name__ == '__main__':
    main()
