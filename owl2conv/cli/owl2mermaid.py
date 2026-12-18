"""
.. module:: owl2mermaid

owl2mermaid
******

:Description: owl2mermaid

    Transforms an OWL ontology to a Mermaid class diagram

:Authors:
    bejar

:Version:

:Date:  15/12/2026
"""
import argparse
import re
from pathlib import Path

from rdflib import Graph, RDFS

from owl2conv.hierarchy import build_hierarchy, selected_classes
from owl2conv.owlobjects import assign_symbols, chop


def mermaid_symbol(value):
    """
    Builds a valid Mermaid class name from a name

    :param value:
    :return:
    """
    symbol = re.sub(r'[^A-Za-z0-9_]', '_', str(value))
    if not symbol:
        return 'Class'
    if symbol[0].isdigit():
        symbol = '_' + symbol
    return symbol


def mermaid_label(value):
    """
    Escapes a value so it can be embedded in a Mermaid label

    :param value:
    :return:
    """
    return (str(value)
            .replace('"', '#quot;')
            .replace('<', '#lt;')
            .replace('>', '#gt;')
            .replace('\n', ' '))


def class_declaration(node, labels):
    """
    Returns the Mermaid lines that declare a class and its datatype attributes

    :param node:
    :param labels:
    :return:
    """
    members = []
    for prop in sorted(node.properties.values(), key=lambda p: str(p.uriref)):
        if prop.is_datatype():
            members.append(f'        +{prop.datatype_name()} {prop.symbol}')

    line = f'    class {node.symbol}["{mermaid_label(node.get_name(labels))}"]'
    if not members:
        return [line]

    return [line + ' {'] + members + ['    }']


def mermaid_source(classes, order, children, labels, selected):
    """
    Builds a Mermaid class diagram for the selected classes

    :param classes:
    :param order:
    :param children:
    :param labels:
    :param selected:
    :return:
    """
    class_symbols = assign_symbols(order, labels, mermaid_symbol)
    assign_symbols([p for c in order for p in c.properties.values()],
                   labels, mermaid_symbol)

    lines = ['classDiagram', '    direction LR']
    declared = set()

    for c in order:
        if c.uriref in selected:
            lines.extend(class_declaration(c, labels))
            declared.add(c.symbol)

    # Classes referenced as ranges but outside the selected subtree
    referenced = set()
    for c in order:
        if c.uriref not in selected:
            continue
        for prop in c.properties.values():
            if prop.is_datatype():
                continue
            ranges = prop.attributes.get(RDFS.range, [])
            if not isinstance(ranges, (list, tuple, set)):
                ranges = [ranges]
            referenced.update(r for r in ranges if r)

    used = set(class_symbols.values())
    external = {}
    for uri in sorted(referenced, key=str):
        if uri in selected:
            continue
        if uri in class_symbols:
            symbol = class_symbols[uri]
            label = classes[uri].get_name(labels)
        else:
            if uri not in external:
                base = mermaid_symbol(chop(uri))
                symbol = base
                i = 2
                while symbol in used:
                    symbol = f'{base}_{i}'
                    i += 1
                used.add(symbol)
                external[uri] = symbol
            symbol = external[uri]
            label = chop(uri)
        if symbol not in declared:
            lines.append(f'    class {symbol}["{mermaid_label(label)}"]')
            declared.add(symbol)

    for parent_uri in sorted(children, key=str):
        if parent_uri not in selected:
            continue
        for child_uri in sorted(children[parent_uri], key=str):
            if child_uri in selected:
                lines.append(f'    {class_symbols[parent_uri]} <|-- {class_symbols[child_uri]}')

    for c in order:
        if c.uriref not in selected:
            continue
        for prop in sorted(c.properties.values(), key=lambda p: str(p.uriref)):
            if prop.is_datatype():
                continue
            ranges = prop.attributes.get(RDFS.range, [])
            if not isinstance(ranges, (list, tuple, set)):
                ranges = [ranges]
            label = mermaid_label(prop.get_name(labels))
            for r in ranges:
                if not r:
                    continue
                symbol = class_symbols.get(r, external.get(r, mermaid_symbol(chop(r))))
                lines.append(f'    {c.symbol} --> {symbol} : {label}')

    return '\n'.join(lines) + '\n'


def render_mermaid(source, output):
    """
    Renders a Mermaid file using the mermaidx library

    :param source:
    :param output:
    :return:
    """
    try:
        import mermaidx
    except ImportError:
        raise SystemExit('OWL2MERMAID: mermaidx is not installed') from None

    diagram = mermaidx.render(Path(source).read_text())
    diagram.save(str(output))


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument('--input', required=True, help='Input file')
    parser.add_argument('--output', default=None, help='Output file')
    parser.add_argument('--format', required=True, choices=['xml', 'turtle'], help='File format')
    parser.add_argument('--labels', action='store_true', default=False, help='use labels for generating names')
    parser.add_argument('--topclass', default=None, help='Diagram only a top class')
    parser.add_argument('--gformat', default=None, choices=['png', 'svg'],
                        help='render the diagram with mermaidx')

    args = parser.parse_args(argv)

    gformat = args.gformat
    if args.output is None:
        base = Path(args.input).with_suffix('')
    else:
        base = Path(args.output)
        suffix = base.suffix.lstrip('.').lower()
        if suffix in ('png', 'svg'):
            gformat = suffix
            base = base.with_suffix('')
        elif suffix in ('mmd', 'md'):
            base = base.with_suffix('')

    g = Graph()
    g.parse(args.input, format=args.format)

    print(f'OWL2MERMAID: translating {args.input} to Mermaid ...')

    classes, order, children = build_hierarchy(g)

    if not classes:
        raise SystemExit('OWL2MERMAID: no classes found in the ontology')

    selected = selected_classes(classes, order, children, args.labels, args.topclass)

    if not selected:
        print('OWL2MERMAID: Top class does not exists')
        return

    source = Path(f'{base}.mmd')
    with open(source, 'w') as f:
        f.write(mermaid_source(classes, order, children, args.labels, selected))

    if gformat is not None:
        output = Path(f'{base}.{gformat}')
        print(f'OWL2MERMAID: rendering {source} to {output} ...')
        render_mermaid(source, output)


if __name__ == '__main__':
    main()
