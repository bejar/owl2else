"""
.. module:: owlobjects

owlobjects
******

:Description: owlobjects

    Classes for representing owl objects

:Authors:
    bejar

:Version: 

:Date:  08/05/2020
"""
import re

from rdflib import RDFS, RDF, OWL, XSD, URIRef, Literal, BNode

__author__ = 'bejar'

datatypes = {XSD.string: 'STRING',
             XSD.normalizedString: 'STRING',
             XSD.token: 'STRING',
             XSD.language: 'STRING',
             XSD.anyURI: 'STRING',
             XSD.hexBinary: 'STRING',
             XSD.base64Binary: 'STRING',
             XSD.dateTime: 'STRING',
             XSD.date: 'STRING',
             XSD.time: 'STRING',
             XSD.duration: 'STRING',
             XSD.gYear: 'STRING',
             XSD.gYearMonth: 'STRING',
             XSD.gMonth: 'STRING',
             XSD.gMonthDay: 'STRING',
             XSD.gDay: 'STRING',
             XSD.boolean: 'SYMBOL',
             XSD.integer: 'INTEGER',
             XSD.int: 'INTEGER',
             XSD.long: 'INTEGER',
             XSD.short: 'INTEGER',
             XSD.byte: 'INTEGER',
             XSD.nonNegativeInteger: 'INTEGER',
             XSD.positiveInteger: 'INTEGER',
             XSD.nonPositiveInteger: 'INTEGER',
             XSD.negativeInteger: 'INTEGER',
             XSD.unsignedLong: 'INTEGER',
             XSD.unsignedInt: 'INTEGER',
             XSD.unsignedShort: 'INTEGER',
             XSD.unsignedByte: 'INTEGER',
             XSD.float: 'FLOAT',
             XSD.decimal: 'FLOAT',
             XSD.double: 'FLOAT'}

def chop(uriref):
    if not isinstance(uriref, str):
        return uriref
    value = uriref.rstrip('#/')
    if '#' in value:
        return value.rsplit('#', 1)[-1]
    if '/' in value:
        return value.rsplit('/', 1)[-1]
    return value


def get_label(uri, graph):
    label = graph.value(uri, RDFS.label)
    if label is None:
        label = chop(uri)
    return label


def clips_string(value):
    """
    Escapes a value so it can be embedded in a CLIPS string
    """
    return str(value).replace('\\', '\\\\').replace('"', '\\"').replace('\n', ' ')


def clips_symbol(value):
    """
    Builds a valid CLIPS symbol from a name
    """
    return re.sub(r'[^A-Za-z0-9_.-]', '_', str(value))


def clips_comment(value):
    """
    Builds a single line CLIPS comment
    """
    return ' '.join(str(value).split())


def graphviz_record(value):
    """
    Escapes a value so it can be embedded in a graphviz record label
    """
    return (str(value).replace('\\', '\\\\')
            .replace('{', '\\{').replace('}', '\\}')
            .replace('|', '\\|').replace('<', '\\<').replace('>', '\\>'))


def assign_symbols(objects, labels=False, sanitizer=clips_symbol):
    """
    Assigns a unique symbol to each object. Objects sharing the same
    URI share the same symbol; objects with the same name get a numeric suffix.
    """
    by_uri = {obj.uriref: obj for obj in objects}
    symbols = {}
    used = set()
    for uri in sorted(by_uri, key=str):
        base = sanitizer(by_uri[uri].get_name(labels))
        symbol = base
        i = 2
        while symbol in used:
            symbol = f'{base}_{i}'
            i += 1
        used.add(symbol)
        symbols[uri] = symbol
    for obj in objects:
        obj.symbol = symbols[obj.uriref]
    return symbols

class owlobject:
    def __init__(self, uriref):
        """
        Initialize the class
        """
        self.uriref = uriref
        self.name = chop(uriref)
        self.symbol = None
        self.attributes = {RDFS.comment: '', RDFS.label: ''}

    def get_attributes_from_graph(self, graph):
        for predicate in self.attributes:
            v = graph.value(self.uriref, predicate)
            self.attributes[predicate] = v if v is not None else ''

    def get_name(self, labels=False):
        """
        Returns the label of the object if requested and available,
        otherwise its local name
        """
        if labels:
            label = self.attributes.get(RDFS.label)
            if label:
                return label
        return self.name


class owlclass(owlobject):
    """
    Class for representing the data for an OWL class
    """

    def __init__(self, uriref):
        """
        Initialize the class
        """
        super(owlclass, self).__init__(uriref)
        self.properties = {}
        self.parents = []

    def get_properties_from_graph(self, graph):
        # Get all properties that have this class as domain
        props = graph.subjects(RDFS.domain, self.uriref)
        # Properties with domain equal to the class URI
        for p in props:
            pr = owlprop(p)
            pr.get_attributes_from_graph(graph)
            pr.get_functional()
            pr.adjust_range(graph)
            self.properties[pr.uriref] = pr
        
        # Properties that are in the union of a domain
        props = graph.subject_objects(RDFS.domain)
        for s, o in props:
            if isinstance(o, BNode):
                union = graph.value(o, OWL.unionOf)
                if union is not None:
                    uof = self._get_union(union, graph)
                    if self.uriref in uof:
                        pr = owlprop(s)
                        if pr.uriref not in self.properties:
                            pr.get_attributes_from_graph(graph)
                            pr.get_functional()
                            pr.adjust_range(graph)
                            self.properties[pr.uriref] = pr

    def _get_union(self, uri, graph):
        """
        Get elements that compose a union
        :param graph:
        :return:
        """
        return list(graph.items(uri))

    def __repr__(self):
        s = f'N= {self.name} '
        for a in self.attributes:
            s += f'{chop(a)} = {self.attributes[a]}'

        for prop in self.properties.values():
            s += f'\n PR= {prop.__repr__()} '

        return s

    def node_text(self, labels):
        name = self.get_name(labels)

        nlabel = f' <l> {graphviz_record(name)}'
        fields = []
        links = []
        for prop in sorted(self.properties.values(), key=lambda p: str(p.uriref)):
            text = prop.node_text(labels)
            if 'link' in text:
                links.append((text['name'], text['link']))
            else:
                fields.append('{ ' + graphviz_record(text['name']) + ' |' +
                              graphviz_record(text['type']) + '}')
        if fields:
            nlabel += ' | ' + '|'.join(fields)
        return self.uriref, nlabel, links

    def toCLIPS(self, labels):
        """
        Generates a representation of the class using COOL CLIPS language
        :return:
        """
        name = self.symbol or clips_symbol(self.get_name(labels))
        comment = clips_string(self.attributes[RDFS.comment]).strip()
        s = f'(defclass {name} "{comment}"\n' if comment != '' else f'(defclass {name}\n'
        if not self.parents:
            s += '    (is-a USER)\n'
        else:
            pnames = ' '.join(
                p.symbol or clips_symbol(p.get_name(labels))
                for p in sorted(self.parents, key=lambda p: str(p.uriref)))
            s += f'    (is-a {pnames})\n'
        s += '    (role concrete)\n    (pattern-match reactive)\n'
        for prop in sorted(self.properties.values(), key=lambda p: str(p.uriref)):
            s += '    ' + prop.toCLIPS(labels)

        s += ')\n'
        return s


class owlprop(owlobject):
    """
    class for OWL properties
    """
    functional = False

    def __init__(self, uriref):
        """
        Initialize the class
        """
        super(owlprop, self).__init__(uriref)
        self.attributes[RDFS.range] = ''
        self.types = set()

    def get_attributes_from_graph(self, graph):
        super(owlprop, self).get_attributes_from_graph(graph)
        self.types = set(graph.objects(self.uriref, RDF.type))

    def get_functional(self):
        """
        Checks if the property is defined as functional (cardinality 1)
        :return:
        """
        self.functional = OWL.FunctionalProperty in self.types

    def is_datatype(self):
        """
        Checks if the property is a datatype property
        :return:
        """
        if OWL.DatatypeProperty in self.types:
            return True
        range_ = self.attributes.get(RDFS.range)
        return isinstance(range_, URIRef) and str(range_).startswith(str(XSD))

    def adjust_range(self, graph):
        if not self.is_datatype():
            self.attributes[RDFS.range] = sorted(graph.objects(self.uriref, RDFS.range), key=str)

    def datatype_name(self):
        """
        Returns the CLIPS type corresponding to the range of the property
        """
        range_ = self.attributes.get(RDFS.range)
        if isinstance(range_, list):
            return 'SYMBOL'
        return datatypes.get(range_, 'SYMBOL')

    def __repr__(self):
        s = f'N= {self.name} '
        for a, value in self.attributes.items():
            s += f'{chop(a)} = {value} '
        s += f'types = {[chop(t) for t in self.types]} '
        return s

    def node_text(self, labels):
        text = {}
        text['name'] = str(self.get_name(labels)).replace(' ', '_')

        if self.is_datatype():
            text['type'] = self.datatype_name()
        else:
            text['link'] = self.attributes[RDFS.range]

        return text

    def toCLIPS(self, labels=False):
        comment = clips_comment(self.attributes[RDFS.comment])
        name = self.symbol or clips_symbol(self.get_name(labels))
        if self.functional:
            s = f'(slot {name}'
        else:
            s = f'(multislot {name}'
        if self.is_datatype():
            s += f'\n        (type {self.datatype_name()})'
        else:
            s += '\n        (type INSTANCE)'
        s+= '\n        (create-accessor read-write)'
        return f';;; {comment}\n    ' + s + ')\n' if (comment != '') else s + ')\n'


class owlinstance(owlobject):

    def __init__(self, uriref):
        """
        Initialize the class
        """
        super(owlinstance, self).__init__(uriref)
        self.iclass = None
        self.iclass_label = None 
        self.properties = {}

    def get_info_from_graph(self, graph, cdict):
        """
        Extract from the graph the properties for the instance and record the information from the class of the instance
        :param graph:
        :param cdict:
        :return:
        """
        types = [c for c in graph.objects(self.uriref, RDF.type)
                 if c != OWL.NamedIndividual]
        if not types:
            raise NameError(f'Instance {self.name} has no class!!!')

        # Prefers a class that is part of the ontology hierarchy
        curi = next((c for c in types if c in cdict), types[0])
        jclass = cdict.get(curi)
        if jclass is None:
            raise NameError(f'Instance {self.name} has unknown class {chop(curi)}')

        self.iclass = curi
        self.iclass_label = jclass.symbol or clips_symbol(jclass.get_name())

        lclasses = []
        pending = [jclass]
        seen = set()
        while pending:
            c = pending.pop(0)
            if c.uriref in seen:
                continue
            seen.add(c.uriref)
            lclasses.append(c)
            pending.extend(sorted(c.parents, key=lambda p: str(p.uriref)))

        for jclass in lclasses:
            for prop in jclass.properties.values():
                val = sorted(graph.objects(self.uriref, prop.uriref), key=str)
                if val:
                    self.properties[prop.uriref] = (val,
                                                   prop.attributes[RDFS.range],
                                                   prop.symbol or clips_symbol(prop.get_name()))

    def toCLIPS(self, graph, labels=False, symbols=None):
        """
        Generate the CLIPS representation for an instace
        :return:
        """
        level = '    '
        symbols = symbols or {}
        comment = clips_comment(self.attributes[RDFS.comment])
        name = self.symbol or clips_symbol(self.get_name(labels))
        s = f"([{name}] of {self.iclass_label}"
        pr = '\n'
        for uri in sorted(self.properties, key=str):
            values, _, slot = self.properties[uri]
            rendered = ''
            for val in values:
                if isinstance(val, URIRef):
                    iname = symbols.get(val) or clips_symbol(get_label(val, graph))
                    rendered += f' [{iname}]'
                elif isinstance(val, Literal):
                    dtype = datatypes.get(val.datatype)
                    if dtype in ['INTEGER', 'FLOAT']:
                        rendered += f' {val}'
                    elif dtype == 'SYMBOL':
                        rendered += f' {clips_symbol(val)}'
                    else:
                        rendered += f' "{clips_string(val)}"'
            if rendered:
                pr += f'{level}{level} ({slot}{rendered})\n'

        body = level + s + pr + f'{level})\n'
        return f'{level};;; {comment}\n' + body if comment != '' else body
