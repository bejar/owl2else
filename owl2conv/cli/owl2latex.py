"""
.. module:: owl2latex

owl2latex
******

:Description: owl2latex

    Transforms an OWL ontology to a LaTeX document

:Authors:
    bejar

:Version:

:Date:  18/12/2026
"""
import argparse
import shutil
import subprocess
import time
from pathlib import Path

from rdflib import BNode, Graph, OWL, RDF, RDFS, URIRef

from owl2conv.hierarchy import build_hierarchy, selected_classes
from owl2conv.mermaid import mermaid_label, mermaid_symbol, render_mermaid
from owl2conv.owlobjects import assign_symbols, chop, owlprop


CHARACTERISTICS = [
    (OWL.FunctionalProperty, 'functional'),
    (OWL.InverseFunctionalProperty, 'inverse functional'),
    (OWL.TransitiveProperty, 'transitive'),
    (OWL.SymmetricProperty, 'symmetric'),
    (OWL.AsymmetricProperty, 'asymmetric'),
    (OWL.ReflexiveProperty, 'reflexive'),
    (OWL.IrreflexiveProperty, 'irreflexive'),
]

LATEX_ESCAPES = {
    '\\': r'\textbackslash{}',
    '&': r'\&',
    '%': r'\%',
    '$': r'\$',
    '#': r'\#',
    '_': r'\_',
    '{': r'\{',
    '}': r'\}',
    '~': r'\textasciitilde{}',
    '^': r'\textasciicircum{}',
}


def latex_escape(value):
    """
    Escapes a value so it can be embedded in LaTeX text

    :param value:
    :return:
    """
    return ''.join(LATEX_ESCAPES.get(c, c) for c in str(value))


def latex_url(uri):
    """
    Builds a LaTeX URL that tolerates braces in the URI

    :param uri:
    :return:
    """
    value = str(uri).replace('{', '%7B').replace('}', '%7D')
    return r'\url{' + value + '}'


def display_name(term, classes, labels):
    """
    Returns the display name of a class-like term

    :param term:
    :param classes:
    :param labels:
    :return:
    """
    if isinstance(term, URIRef) and term in classes:
        return str(classes[term].get_name(labels))
    return str(chop(term))


def term_text(term, graph, classes, labels):
    """
    Renders a domain/range term, expanding unions of classes

    :param term:
    :param graph:
    :param classes:
    :param labels:
    :return:
    """
    if isinstance(term, BNode):
        union = graph.value(term, OWL.unionOf)
        if union is not None:
            members = ', '.join(term_text(t, graph, classes, labels)
                               for t in graph.items(union))
            return f'union of {members}'
        return 'anonymous'
    return latex_escape(display_name(term, classes, labels))


def term_list(graph, subject, predicate, classes, labels):
    """
    Renders all the objects of a subject/predicate pair

    :param graph:
    :param subject:
    :param predicate:
    :param classes:
    :param labels:
    :return:
    """
    terms = sorted(graph.objects(subject, predicate), key=str)
    return ', '.join(term_text(t, graph, classes, labels) for t in terms) or '---'


def range_names(prop, classes, labels):
    """
    Returns the display names of the range of a property

    :param prop:
    :param classes:
    :param labels:
    :return:
    """
    ranges = prop.attributes.get(RDFS.range, [])
    if not isinstance(ranges, (list, tuple, set)):
        ranges = [ranges]
    return ', '.join(latex_escape(display_name(r, classes, labels))
                     for r in ranges if r) or '---'


def property_characteristics(prop):
    """
    Returns the OWL characteristics of a property

    :param prop:
    :return:
    """
    names = [name for term, name in CHARACTERISTICS if term in prop.types]
    return ', '.join(names) or '---'


def applicable_data_properties(node, direct_only=False):
    """
    Returns the data properties that apply to a class, with the class that
    declares each one. Inherited properties are included unless direct_only.
    """
    if direct_only:
        return [(p, node) for p in
                sorted(node.properties.values(), key=lambda p: str(p.uriref))
                if p.is_datatype()]

    found = {}
    pending = [node]
    seen = set()
    while pending:
        c = pending.pop(0)
        if c.uriref in seen:
            continue
        seen.add(c.uriref)
        for prop in sorted(c.properties.values(), key=lambda p: str(p.uriref)):
            if prop.is_datatype() and prop.uriref not in found:
                found[prop.uriref] = (prop, c)
        pending.extend(sorted(c.parents, key=lambda p: str(p.uriref)))
    return sorted(found.values(), key=lambda item: str(item[0].uriref))


def collect_properties(graph, rdf_type):
    """
    Collects all the properties of a given OWL type

    :param graph:
    :param rdf_type:
    :return:
    """
    props = {}
    for uri in graph.subjects(RDF.type, rdf_type):
        if isinstance(uri, URIRef):
            prop = owlprop(uri)
            prop.get_attributes_from_graph(graph)
            prop.get_functional()
            props[uri] = prop
    return props


def filter_properties(props, selected, graph):
    """
    Keeps the properties attached to the selected classes (or without domain)
    """
    allowed = {uri for c in selected for uri in c.properties}
    return {uri: p for uri, p in props.items()
            if uri in allowed or not list(graph.objects(uri, RDFS.domain))}


def hierarchy_diagram(selected_order, children, labels, symbols):
    """
    Builds the Mermaid diagram of the class hierarchy

    :param selected_order:
    :param children:
    :param labels:
    :param symbols:
    :return:
    """
    lines = ['classDiagram', '    direction LR']
    for c in selected_order:
        lines.append(f'    class {c.symbol}["{mermaid_label(c.get_name(labels))}"]')

    selected = {c.uriref for c in selected_order}
    for parent_uri in sorted(children, key=str):
        if parent_uri not in selected:
            continue
        for child_uri in sorted(children[parent_uri], key=str):
            if child_uri in selected:
                lines.append(f'    {symbols[parent_uri]} <|-- {symbols[child_uri]}')

    return '\n'.join(lines) + '\n'


def class_diagram(node, data_props, labels):
    """
    Builds the Mermaid class diagram of a class and its data properties

    :param node:
    :param data_props:
    :param labels:
    :return:
    """
    label = mermaid_label(node.get_name(labels))
    lines = ['classDiagram']
    if data_props:
        lines.append(f'    class {node.symbol}["{label}"] {{')
        for prop, _ in data_props:
            lines.append(f'        +{prop.datatype_name()} {prop.symbol}')
        lines.append('    }')
    else:
        lines.append(f'    class {node.symbol}["{label}"]')
    return '\n'.join(lines) + '\n'


def longtable(spec, header, rows):
    """
    Builds a longtable

    :param spec:
    :param header:
    :param rows:
    :return:
    """
    lines = [r'{\footnotesize', rf'\begin{{longtable}}{{{spec}}}', r'\toprule',
             ' & '.join(header) + r' \\', r'\midrule', r'\endhead']
    lines.extend(rows)
    lines.extend([r'\bottomrule', r'\end{longtable}', r'}'])
    return lines


def figure(image, caption):
    """
    Builds a figure environment

    :param image:
    :param caption:
    :return:
    """
    return [r'\begin{figure}[H]',
            r'  \centering',
            rf'  \includegraphics[width=\linewidth]{{{image}}}',
            rf'  \caption{{{caption}}}',
            r'\end{figure}']


def preamble(title):
    """
    Builds the document preamble

    :param title:
    :return:
    """
    return [
        r'\documentclass[11pt,a4paper]{article}',
        '',
        r'\usepackage[T1]{fontenc}',
        r'\usepackage[utf8]{inputenc}',
        r'\usepackage{lmodern}',
        r'\usepackage[margin=2.5cm]{geometry}',
        r'\usepackage{microtype}',
        r'\usepackage[colorlinks=true,linkcolor=blue,urlcolor=blue]{hyperref}',
        r'\usepackage{graphicx}',
        r'\usepackage{booktabs}',
        r'\usepackage{longtable}',
        r'\usepackage{array}',
        r'\usepackage{xcolor}',
        r'\usepackage{listings}',
        r'\usepackage{enumitem}',
        r'\usepackage{float}',
        '',
        r'\lstdefinestyle{mermaid}{',
        r'    basicstyle=\ttfamily\footnotesize,',
        r'    breaklines=true,',
        r'    columns=fullflexible,',
        r'    keepspaces=true,',
        r'    showstringspaces=false,',
        r'    frame=single,',
        r'    rulecolor=\color{gray!50},',
        r'}',
        r'\lstset{style=mermaid}',
        '',
        rf'\title{{{latex_escape(title)}}}',
        r'\author{Generated by owl2latex}',
        r'\date{\today}',
        '',
        r'\begin{document}',
        r'\maketitle',
        r'\tableofcontents',
        r'\newpage',
    ]


def information_section(onto, input_file, nclasses, nobject, ndata, nindividuals):
    """
    Builds the ontology information section

    :param onto:
    :param input_file:
    :param nclasses:
    :param nobject:
    :param ndata:
    :param nindividuals:
    :return:
    """
    uri = latex_url(onto) if onto is not None else 'not declared'
    return [r'\section{Ontology information}',
            r'\begin{description}[leftmargin=*,style=nextline]',
            rf'\item[Ontology URI] {uri}',
            rf'\item[Source] {latex_escape(input_file)}',
            rf'\item[Generated] {time.strftime("%d/%m/%Y %H:%M:%S")}',
            rf'\item[Classes] {nclasses}',
            rf'\item[Object properties] {nobject}',
            rf'\item[Data properties] {ndata}',
            rf'\item[Named individuals] {nindividuals}',
            r'\end{description}']


def class_summary_rows(selected_order, class_data, labels):
    """
    Builds the rows of the class summary table

    :param selected_order:
    :param class_data:
    :param labels:
    :return:
    """
    rows = []
    for c in selected_order:
        label = c.attributes.get(RDFS.label)
        parents = ', '.join(latex_escape(p.get_name(labels))
                            for p in sorted(c.parents, key=lambda p: str(p.uriref))) or '---'
        nobj = len([p for p in c.properties.values() if not p.is_datatype()])
        ndata = len(class_data[c.uriref])
        rows.append(f'{latex_escape(c.get_name(labels))} & '
                    f'{latex_escape(label) if label else "---"} & '
                    f'{parents} & {nobj} & {ndata} \\\\')
    return rows


def class_section(node, data_props, image, labels, classes):
    """
    Builds the section of a class

    :param node:
    :param data_props:
    :param image:
    :param labels:
    :param classes:
    :return:
    """
    name = latex_escape(node.get_name(labels))
    label = node.attributes.get(RDFS.label)
    comment = node.attributes.get(RDFS.comment)
    parents = ', '.join(latex_escape(p.get_name(labels))
                        for p in sorted(node.parents, key=lambda p: str(p.uriref))) or '---'

    lines = [rf'\subsection{{{name}}}',
             r'\begin{description}[leftmargin=*,style=nextline]',
             rf'\item[URI] {latex_url(node.uriref)}',
             rf'\item[Label] {latex_escape(label) if label else "---"}',
             rf'\item[Direct superclasses] {parents}',
             rf'\item[Comment] {latex_escape(comment) if comment else "---"}',
             r'\end{description}']
    lines.extend(figure(image, f'Mermaid class diagram for {name}'))

    obj = sorted([p for p in node.properties.values() if not p.is_datatype()],
                 key=lambda p: str(p.uriref))
    lines.append(r'\paragraph{Object properties}')
    if obj:
        rows = [f'{latex_escape(p.get_name(labels))} & '
                f'{range_names(p, classes, labels)} & '
                f'{"yes" if p.functional else "no"} \\\\'
                for p in obj]
        lines.extend(longtable('@{}p{4cm}p{7cm}p{2cm}@{}',
                               [r'\textbf{Name}', r'\textbf{Range}', r'\textbf{Functional}'],
                               rows))
    else:
        lines.append('No object properties declared in this class.')

    lines.append(r'\paragraph{Data properties}')
    if data_props:
        rows = []
        for prop, owner in data_props:
            declared = ('this class' if owner.uriref == node.uriref
                        else f'inherited from {latex_escape(owner.get_name(labels))}')
            rows.append(f'{latex_escape(prop.get_name(labels))} & '
                        f'{prop.datatype_name()} & '
                        f'{"yes" if prop.functional else "no"} & {declared} \\\\')
        lines.extend(longtable('@{}p{4cm}p{3cm}p{2cm}p{4cm}@{}',
                               [r'\textbf{Name}', r'\textbf{Datatype}',
                                r'\textbf{Functional}', r'\textbf{Declared in}'],
                               rows))
    else:
        lines.append('No data properties apply to this class.')

    return lines


def object_properties_section(props, graph, classes, labels):
    """
    Builds the object properties section

    :param props:
    :param graph:
    :param classes:
    :param labels:
    :return:
    """
    lines = [r'\section{Object properties}']
    rows = []
    for prop in sorted(props.values(), key=lambda p: str(p.uriref)):
        rows.append(' & '.join([
            latex_escape(prop.get_name(labels)),
            latex_url(prop.uriref),
            term_list(graph, prop.uriref, RDFS.domain, classes, labels),
            term_list(graph, prop.uriref, RDFS.range, classes, labels),
            property_characteristics(prop),
            latex_escape(prop.attributes.get(RDFS.comment) or '---'),
        ]) + r' \\')

    if rows:
        lines.extend(longtable(
            '@{}p{2.2cm}p{2.6cm}p{2cm}p{2cm}p{2.5cm}p{2cm}@{}',
            [r'\textbf{Name}', r'\textbf{URI}', r'\textbf{Domain}',
             r'\textbf{Range}', r'\textbf{Characteristics}', r'\textbf{Comment}'],
            rows))
    else:
        lines.append('No object properties declared.')
    return lines


def data_properties_section(props, graph, classes, labels):
    """
    Builds the data properties section

    :param props:
    :param graph:
    :param classes:
    :param labels:
    :return:
    """
    lines = [r'\section{Data properties}']
    rows = []
    for prop in sorted(props.values(), key=lambda p: str(p.uriref)):
        rows.append(' & '.join([
            latex_escape(prop.get_name(labels)),
            latex_url(prop.uriref),
            term_list(graph, prop.uriref, RDFS.domain, classes, labels),
            term_list(graph, prop.uriref, RDFS.range, classes, labels),
            property_characteristics(prop),
            latex_escape(prop.attributes.get(RDFS.comment) or '---'),
        ]) + r' \\')

    if rows:
        lines.extend(longtable(
            '@{}p{2.2cm}p{2.6cm}p{2cm}p{2cm}p{2.5cm}p{2cm}@{}',
            [r'\textbf{Name}', r'\textbf{URI}', r'\textbf{Domain}',
             r'\textbf{Range}', r'\textbf{Characteristics}', r'\textbf{Comment}'],
            rows))
    else:
        lines.append('No data properties declared.')
    return lines


def appendix(sources):
    """
    Builds the Mermaid sources appendix

    :param sources:
    :return:
    """
    lines = [r'\appendix', r'\section{Mermaid sources}']
    for title, source in sources:
        lines.append(rf'\subsection*{{{latex_escape(title)}}}')
        lines.extend([r'\begin{lstlisting}', source.rstrip('\n'), r'\end{lstlisting}'])
    return lines


def compile_latex(texfile):
    """
    Compiles a LaTeX document with latexmk

    :param texfile:
    :return:
    """
    latexmk = shutil.which('latexmk')
    if latexmk is None:
        raise SystemExit('OWL2LATEX: latexmk is not installed')
    subprocess.run([latexmk, '-pdf', '-interaction=nonstopmode',
                    '-halt-on-error', texfile.name],
                   cwd=str(texfile.parent), check=True)


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument('--input', required=True, help='Input file')
    parser.add_argument('--output', default=None, help='Output LaTeX file')
    parser.add_argument('--format', required=True, choices=['xml', 'turtle'], help='File format')
    parser.add_argument('--labels', action='store_true', default=False,
                        help='use labels for generating names')
    parser.add_argument('--topclass', default=None, help='Document only a top class')
    parser.add_argument('--figure-format', default='pdf', choices=['pdf', 'png'],
                        help='Mermaid figure format')
    parser.add_argument('--direct-only', action='store_true', default=False,
                        help='only data properties declared in each class')
    parser.add_argument('--compile', action='store_true', default=False,
                        help='compile the LaTeX document with latexmk')

    args = parser.parse_args(argv)

    if args.output is None:
        base = Path(args.input).with_suffix('')
    else:
        base = Path(args.output)
        if base.suffix.lower() == '.tex':
            base = base.with_suffix('')

    texfile = Path(f'{base}.tex')
    figures = Path(f'{base}_figures')

    g = Graph()
    g.parse(args.input, format=args.format)

    print(f'OWL2LATEX: translating {args.input} to LaTeX ...')

    classes, order, children = build_hierarchy(g)

    if not classes:
        raise SystemExit('OWL2LATEX: no classes found in the ontology')

    selected = selected_classes(classes, order, children, args.labels, args.topclass)

    if not selected:
        print('OWL2LATEX: Top class does not exists')
        return

    selected_order = [c for c in order if c.uriref in selected]
    assign_symbols(selected_order, args.labels, mermaid_symbol)
    symbols = {c.uriref: c.symbol for c in selected_order}

    class_data = {}
    all_data = []
    for c in selected_order:
        data = applicable_data_properties(c, args.direct_only)
        class_data[c.uriref] = data
        all_data.extend(p for p, _ in data)
    assign_symbols(all_data, args.labels, mermaid_symbol)

    object_props = collect_properties(g, OWL.ObjectProperty)
    data_props = collect_properties(g, OWL.DatatypeProperty)
    if args.topclass is not None:
        object_props = filter_properties(object_props, selected_order, g)
        data_props = filter_properties(data_props, selected_order, g)

    sources = [('Class hierarchy',
                hierarchy_diagram(selected_order, children, args.labels, symbols))]
    for i, c in enumerate(selected_order, start=1):
        sources.append((f'Class {c.get_name(args.labels)}',
                        class_diagram(c, class_data[c.uriref], args.labels)))

    figures.mkdir(parents=True, exist_ok=True)
    images = {}
    for i, (_, source) in enumerate(sources):
        name = 'hierarchy' if i == 0 else f'class_{i:04d}'
        mmd = figures / f'{name}.mmd'
        mmd.write_text(source)
        image = figures / f'{name}.{args.figure_format}'
        render_mermaid(mmd, image)
        images[name] = f'{figures.name}/{image.name}'

    onto = g.value(predicate=RDF.type, object=OWL.Ontology)
    title = g.value(onto, RDFS.label) if onto is not None else None
    title = str(title) if title else Path(args.input).stem
    individuals = len(set(g.subjects(RDF.type, OWL.NamedIndividual)))

    lines = preamble(title)
    lines.extend(information_section(onto, args.input, len(selected_order),
                                     len(object_props), len(data_props), individuals))
    lines.append(r'\section{Class hierarchy}')
    lines.extend(figure(images['hierarchy'], 'Class hierarchy'))
    lines.extend(longtable(
        '@{}p{2.8cm}p{2.8cm}p{4.8cm}p{1.8cm}p{1.8cm}@{}',
        [r'\textbf{Class}', r'\textbf{Label}', r'\textbf{Superclasses}',
         r'\textbf{Object props}', r'\textbf{Data props}'],
        class_summary_rows(selected_order, class_data, args.labels)))

    lines.append(r'\section{Classes}')
    for i, c in enumerate(selected_order, start=1):
        lines.extend(class_section(c, class_data[c.uriref], images[f'class_{i:04d}'],
                                   args.labels, classes))

    lines.extend(object_properties_section(object_props, g, classes, args.labels))
    lines.extend(data_properties_section(data_props, g, classes, args.labels))
    lines.extend(appendix(sources))
    lines.append(r'\end{document}')

    with open(texfile, 'w') as f:
        f.write('\n'.join(lines) + '\n')

    print(f'OWL2LATEX: written {texfile}')
    if args.compile:
        compile_latex(texfile)


if __name__ == '__main__':
    main()
