"""
.. module:: hierarchy

hierarchy
******

:Description: hierarchy

    Utilities to extract and represent the class hierarchy of an ontology

:Authors:
    bejar

:Version:

:Date:
"""
from rdflib import RDF, RDFS, OWL, URIRef

from owl2conv.owlobjects import owlclass


def get_class_graph(g):
    """
    Extracts the subClassOf graph of an ontology

    :return: (classes, parents, children) where parents and children map a
             class URI to the set of its direct superclasses/subclasses
    """
    classes = set()
    parents = {}
    children = {}

    def add_edge(child, parent):
        classes.add(child)
        classes.add(parent)
        parents.setdefault(child, set()).add(parent)
        children.setdefault(parent, set()).add(child)

    for child, parent in g.subject_objects(RDFS.subClassOf):
        if not (isinstance(child, URIRef) and isinstance(parent, URIRef)):
            continue
        if child == OWL.Thing or child == parent:
            continue
        if parent == OWL.Thing:
            # owl:Thing is not represented, its subclasses are roots
            classes.add(child)
            continue
        add_edge(child, parent)

    # classes with no subClassOf relation also belong to the hierarchy
    for c in g.subjects(RDF.type, OWL.Class):
        if isinstance(c, URIRef) and c != OWL.Thing:
            classes.add(c)

    for c in classes:
        parents.setdefault(c, set())
        children.setdefault(c, set())

    return classes, parents, children


def class_order(classes, parents, children):
    """
    Returns the classes sorted so that every class comes after its parents.
    Classes involved in a subClassOf cycle are appended at the end.
    """
    pending = {c: len(parents[c]) for c in classes}
    ready = sorted((c for c in classes if pending[c] == 0), key=str)
    order = []
    while ready:
        c = ready.pop(0)
        order.append(c)
        for child in sorted(children[c], key=str):
            pending[child] -= 1
            if pending[child] == 0:
                ready.append(child)
        ready.sort(key=str)

    # subClassOf cycles cannot be topologically sorted
    order.extend(sorted(classes - set(order), key=str))
    return order


def selected_classes(classes, order, children, labels, topclass):
    """
    Returns the URIs of the classes to plot. If topclass is given, only it
    and its descendants are selected.

    :param classes:
    :param order:
    :param children:
    :param labels:
    :param topclass:
    :return:
    """
    if topclass is None:
        return set(classes)

    selected = set()
    pending = [c.uriref for c in order if str(c.get_name(labels)) == topclass]
    while pending:
        uri = pending.pop()
        if uri in selected:
            continue
        selected.add(uri)
        pending.extend(children[uri])
    return selected


def build_hierarchy(g):
    """
    Builds the class hierarchy of an ontology

    :return: (classes, order, children): a dict from URI to owlclass, the
             classes in parents-before-children order, and the child map
    """
    uris, parents, children = get_class_graph(g)
    classes = {}
    for uri in sorted(uris, key=str):
        node = owlclass(uri)
        node.get_attributes_from_graph(g)
        node.get_properties_from_graph(g)
        classes[uri] = node

    for uri, parent_uris in parents.items():
        classes[uri].parents = [classes[p] for p in sorted(parent_uris, key=str)]

    return classes, [classes[u] for u in class_order(uris, parents, children)], children
