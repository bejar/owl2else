"""
.. module:: document

document
******

:Description: document

    Shared model for the documents generated from an ontology

:Authors:
    bejar

:Version:

:Date:
"""
from dataclasses import dataclass
from pathlib import Path

from rdflib import BNode, OWL, RDF, RDFS, URIRef

from owl2conv.hierarchy import build_hierarchy, selected_classes
from owl2conv.mermaid import mermaid_label, mermaid_symbol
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


@dataclass
class OntologyDocument:
    """
    Data needed to render an ontology document
    """
    title: str
    ontology_uri: object
    input_file: str
    classes: dict
    order: list
    children: dict
    class_data: dict
    object_properties: dict
    data_properties: dict
    sources: list
    individuals: int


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
    return display_name(term, classes, labels)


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
    return ', '.join(display_name(r, classes, labels) for r in ranges if r) or '---'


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


def build_document(graph, input_file, labels=False, topclass=None, direct_only=False):
    """
    Collects the information needed to render an ontology document

    :param graph:
    :param input_file:
    :param labels:
    :param topclass:
    :param direct_only:
    :return:
    """
    classes, order, children = build_hierarchy(graph)

    selected = (selected_classes(classes, order, children, labels, topclass)
                if classes else set())
    selected_order = [c for c in order if c.uriref in selected]

    if selected_order:
        assign_symbols(selected_order, labels, mermaid_symbol)
    symbols = {c.uriref: c.symbol for c in selected_order}

    class_data = {}
    all_data = []
    for c in selected_order:
        data = applicable_data_properties(c, direct_only)
        class_data[c.uriref] = data
        all_data.extend(p for p, _ in data)
    if all_data:
        assign_symbols(all_data, labels, mermaid_symbol)

    object_props = collect_properties(graph, OWL.ObjectProperty)
    data_props = collect_properties(graph, OWL.DatatypeProperty)
    if topclass is not None and selected_order:
        object_props = filter_properties(object_props, selected_order, graph)
        data_props = filter_properties(data_props, selected_order, graph)

    sources = []
    if selected_order:
        sources.append(('hierarchy', 'Class hierarchy',
                        hierarchy_diagram(selected_order, children, labels, symbols)))
        for i, c in enumerate(selected_order, start=1):
            sources.append((f'class_{i:04d}',
                            f'Class {c.get_name(labels)}',
                            class_diagram(c, class_data[c.uriref], labels)))

    onto = graph.value(predicate=RDF.type, object=OWL.Ontology)
    title = graph.value(onto, RDFS.label) if onto is not None else None
    title = str(title) if title else Path(input_file).stem
    individuals = len(set(graph.subjects(RDF.type, OWL.NamedIndividual)))

    return OntologyDocument(title=title,
                            ontology_uri=onto,
                            input_file=input_file,
                            classes=classes,
                            order=selected_order,
                            children=children,
                            class_data=class_data,
                            object_properties=object_props,
                            data_properties=data_props,
                            sources=sources,
                            individuals=individuals)
