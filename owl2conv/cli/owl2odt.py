"""
.. module:: owl2odt

owl2odt
******

:Description: owl2odt

    Transforms an OWL ontology to an OpenDocument Text document

:Authors:
    bejar

:Version:

:Date:  18/12/2026
"""
import argparse
import struct
import time
from pathlib import Path

from rdflib import Graph, RDFS

from odf.draw import Frame, Image
from odf.opendocument import OpenDocumentText
from odf.style import (MasterPage, PageLayout, PageLayoutProperties,
                       ParagraphProperties, Style, TableCellProperties,
                       TableColumnProperties, TableProperties, TextProperties)
from odf.table import Table, TableCell, TableColumn, TableRow
from odf.text import (H, IndexTitleTemplate, P, Span, TableOfContent,
                      TableOfContentSource)

from owl2conv.document import (build_document, property_characteristics,
                               range_names, term_list)
from owl2conv.mermaid import render_mermaid


MONOSPACE = 'Liberation Mono'
TEXT_WIDTH_CM = 17.0
CLASS_FIGURE_WIDTH_CM = 7.5
CLASS_FIGURE_HEIGHT_CM = 9.0


def paragraph_style(doc, name, size='11pt', bold=False, italic=False,
                    align=None, margin_top=None, margin_bottom=None,
                    color=None, font=None, background=None):
    """
    Defines a paragraph style

    :param doc:
    :param name:
    :param size:
    :param bold:
    :param italic:
    :param align:
    :param margin_top:
    :param margin_bottom:
    :param color:
    :param font:
    :param background:
    :return:
    """
    style = Style(name=name, family='paragraph')

    text_props = {'fontsize': size}
    if bold:
        text_props['fontweight'] = 'bold'
    if italic:
        text_props['fontstyle'] = 'italic'
    if color:
        text_props['color'] = color
    if font:
        text_props['fontfamily'] = font
    style.addElement(TextProperties(**text_props))

    para_props = {}
    if align:
        para_props['textalign'] = align
    if margin_top:
        para_props['margintop'] = margin_top
    if margin_bottom:
        para_props['marginbottom'] = margin_bottom
    if background:
        para_props['backgroundcolor'] = background
    if para_props:
        style.addElement(ParagraphProperties(**para_props))

    doc.styles.addElement(style)
    return style


def text_style(doc, name, bold=False):
    """
    Defines a character style

    :param doc:
    :param name:
    :param bold:
    :return:
    """
    style = Style(name=name, family='text')
    style.addElement(TextProperties(fontweight='bold' if bold else 'normal'))
    doc.styles.addElement(style)
    return style


def cell_style(doc, name, background=None):
    """
    Defines a table cell style

    :param doc:
    :param name:
    :param background:
    :return:
    """
    style = Style(name=name, family='table-cell')
    props = {'padding': '0.1cm', 'border': '0.02cm solid #aaaaaa',
             'verticalalign': 'top'}
    if background:
        props['backgroundcolor'] = background
    style.addElement(TableCellProperties(**props))
    doc.styles.addElement(style)
    return style


def page_setup(doc):
    """
    Defines an A4 page layout with 2cm margins

    :param doc:
    :return:
    """
    page = PageLayout(name='A4')
    page.addElement(PageLayoutProperties(pagewidth='21cm', pageheight='29.7cm',
                                        margintop='2cm', marginbottom='2cm',
                                        marginleft='2cm', marginright='2cm'))
    doc.automaticstyles.addElement(page)
    doc.masterstyles.addElement(MasterPage(name='Standard', pagelayoutname=page))


def define_styles(doc):
    """
    Defines the paragraph and table styles used by the document

    :param doc:
    :return:
    """
    paragraph_style(doc, 'Title', size='24pt', bold=True, align='center',
                    margin_bottom='0.3cm')
    paragraph_style(doc, 'Subtitle', size='11pt', align='center',
                    color='#555555', margin_bottom='0.2cm')
    paragraph_style(doc, 'Heading1', size='18pt', bold=True,
                    margin_top='0.8cm', margin_bottom='0.4cm')
    paragraph_style(doc, 'Heading2', size='14pt', bold=True,
                    margin_top='0.6cm', margin_bottom='0.3cm')
    paragraph_style(doc, 'Heading3', size='12pt', bold=True,
                    margin_top='0.4cm', margin_bottom='0.2cm')
    paragraph_style(doc, 'Body', size='11pt', margin_bottom='0.2cm')
    paragraph_style(doc, 'Meta', size='9.5pt', margin_bottom='0.05cm')
    paragraph_style(doc, 'Code', size='8pt', font=MONOSPACE,
                    margin_bottom='0cm', background='#f4f4f4')
    paragraph_style(doc, 'Caption', size='9pt', italic=True, align='center',
                    margin_top='0.1cm', margin_bottom='0.6cm')
    paragraph_style(doc, 'Subheading', size='10.5pt', bold=True,
                    margin_top='0.3cm', margin_bottom='0.2cm')
    paragraph_style(doc, 'Figure', size='11pt', align='center',
                    margin_top='0.2cm', margin_bottom='0.1cm')
    paragraph_style(doc, 'TableHeader', size='8.5pt', bold=True)
    paragraph_style(doc, 'TableCell', size='8.5pt')

    text_style(doc, 'MetaLabel', bold=True)
    cell_style(doc, 'HeaderCell', background='#dbe5f1')
    cell_style(doc, 'Cell')


def add_paragraph(doc, text='', stylename='Body'):
    """
    Adds a paragraph

    :param doc:
    :param text:
    :param stylename:
    :return:
    """
    p = P(stylename=stylename)
    if text:
        p.addText(str(text))
    doc.text.addElement(p)
    return p


def add_heading(doc, text, level):
    """
    Adds a heading

    :param doc:
    :param text:
    :param level:
    :return:
    """
    h = H(outlinelevel=level, stylename=f'Heading{level}')
    h.addText(str(text))
    doc.text.addElement(h)


def add_meta(doc, label, value):
    """
    Adds a metadata line with a bold label

    :param doc:
    :param label:
    :param value:
    :return:
    """
    p = P(stylename='Meta')
    p.addElement(Span(stylename='MetaLabel', text=f'{label}: '))
    p.addText(str(value))
    doc.text.addElement(p)


def add_code(doc, source):
    """
    Adds a block of monospaced source code

    :param doc:
    :param source:
    :return:
    """
    for line in source.rstrip('\n').split('\n'):
        add_paragraph(doc, line if line else ' ', stylename='Code')


def breakable(value):
    """
    Adds zero-width spaces so long URIs can wrap in table cells

    :param value:
    :return:
    """
    return str(value).replace('/', '/\u200b').replace('#', '#\u200b')


def png_size(path):
    """
    Returns the width and height of a PNG image

    :param path:
    :return:
    """
    with open(path, 'rb') as f:
        header = f.read(24)
    if header[:8] != b'\x89PNG\r\n\x1a\n':
        raise ValueError(f'{path} is not a PNG image')
    return struct.unpack('>II', header[16:24])


def fit_size(width_px, height_px, max_width, max_height):
    """
    Returns the size of an image fitted into the given maximum dimensions

    :param width_px:
    :param height_px:
    :param max_width:
    :param max_height:
    :return:
    """
    width = max_width
    height = width * height_px / width_px
    if height > max_height:
        height = max_height
        width = height * width_px / height_px
    return width, height


def add_image(doc, path, max_width, max_height, caption=None):
    """
    Adds an image scaled to fit the given maximum size

    :param doc:
    :param path:
    :param max_width:
    :param max_height:
    :param caption:
    :return:
    """
    width_px, height_px = png_size(path)
    width, height = fit_size(width_px, height_px, max_width, max_height)

    href = doc.addPicture(str(path))
    frame = Frame(width=f'{width:.2f}cm', height=f'{height:.2f}cm',
                  anchortype='as-char')
    frame.addElement(Image(href=href))

    p = P(stylename='Figure')
    p.addElement(frame)
    doc.text.addElement(p)

    if caption:
        add_paragraph(doc, caption, stylename='Caption')


def add_table(doc, name, headers, rows, widths):
    """
    Adds a table

    :param doc:
    :param name:
    :param headers:
    :param rows:
    :param widths:
    :return:
    """
    table_style = Style(name=f'{name}Table', family='table')
    table_style.addElement(TableProperties(width='100%'))
    doc.automaticstyles.addElement(table_style)

    table = Table(name=name, stylename=table_style)
    for i, width in enumerate(widths):
        column_style = Style(name=f'{name}Column{i}', family='table-column')
        column_style.addElement(TableColumnProperties(columnwidth=f'{width}cm'))
        doc.automaticstyles.addElement(column_style)
        table.addElement(TableColumn(stylename=column_style))

    row = TableRow()
    for header in headers:
        cell = TableCell(stylename='HeaderCell')
        cell.addElement(P(stylename='TableHeader', text=str(header)))
        row.addElement(cell)
    table.addElement(row)

    for values in rows:
        row = TableRow()
        for value in values:
            cell = TableCell(stylename='Cell')
            cell.addElement(P(stylename='TableCell', text=str(value)))
            row.addElement(cell)
        table.addElement(row)

    doc.text.addElement(table)


def add_toc(doc):
    """
    Adds a table of contents field

    :param doc:
    :return:
    """
    toc = TableOfContent(name='Table of Contents')
    source = TableOfContentSource(indexscope='document', outlinelevel=3,
                                 useoutlinelevel='true')
    title = IndexTitleTemplate()
    title.addText('Contents')
    source.addElement(title)
    toc.addElement(source)
    doc.text.addElement(toc)


def render_figures(document, figures):
    """
    Writes and renders the Mermaid sources as PNG images

    :param document:
    :param figures:
    :return:
    """
    figures.mkdir(parents=True, exist_ok=True)
    images = {}
    for key, _, source in document.sources:
        mmd = figures / f'{key}.mmd'
        mmd.write_text(source)
        image = figures / f'{key}.png'
        render_mermaid(mmd, image, width=1600)
        images[key] = image
    return images


def information_section(doc, document):
    """
    Adds the ontology information section

    :param doc:
    :param document:
    :return:
    """
    add_heading(doc, 'Ontology information', 1)
    uri = (str(document.ontology_uri)
           if document.ontology_uri is not None else 'not declared')
    rows = [
        ('Ontology URI', breakable(uri)),
        ('Source', document.input_file),
        ('Generated', time.strftime('%d/%m/%Y %H:%M:%S')),
        ('Classes', len(document.order)),
        ('Object properties', len(document.object_properties)),
        ('Data properties', len(document.data_properties)),
        ('Named individuals', document.individuals),
    ]
    add_table(doc, 'OntologyInformation', ['Field', 'Value'], rows, [4.5, 12.5])


def class_summary_rows(document, labels):
    """
    Builds the rows of the class summary table

    :param document:
    :param labels:
    :return:
    """
    rows = []
    for c in document.order:
        label = c.attributes.get(RDFS.label)
        parents = ', '.join(str(p.get_name(labels))
                            for p in sorted(c.parents, key=lambda p: str(p.uriref))) or '---'
        nobj = len([p for p in c.properties.values() if not p.is_datatype()])
        ndata = len(document.class_data[c.uriref])
        rows.append((str(c.get_name(labels)), str(label) if label else '---',
                     parents, str(nobj), str(ndata)))
    return rows


def hierarchy_section(doc, document, images, labels):
    """
    Adds the hierarchy section

    :param doc:
    :param document:
    :param images:
    :param labels:
    :return:
    """
    add_heading(doc, 'Class hierarchy', 1)
    add_image(doc, images['hierarchy'], TEXT_WIDTH_CM, 21, 'Class hierarchy')
    add_table(doc, 'ClassSummary',
              ['Class', 'Label', 'Superclasses', 'Object props', 'Data props'],
              class_summary_rows(document, labels), [3, 3, 5, 2.5, 2.5])


def class_section(doc, node, document, image, labels):
    """
    Adds the section of a class

    :param doc:
    :param node:
    :param document:
    :param image:
    :param labels:
    :return:
    """
    add_heading(doc, str(node.get_name(labels)), 2)

    label = node.attributes.get(RDFS.label)
    comment = node.attributes.get(RDFS.comment)
    parents = ', '.join(str(p.get_name(labels))
                        for p in sorted(node.parents, key=lambda p: str(p.uriref))) or '---'
    add_meta(doc, 'URI', breakable(node.uriref))
    add_meta(doc, 'Label', label if label else '---')
    add_meta(doc, 'Direct superclasses', parents)
    add_meta(doc, 'Comment', comment if comment else '---')

    add_image(doc, image, CLASS_FIGURE_WIDTH_CM, CLASS_FIGURE_HEIGHT_CM,
              f'Mermaid class diagram for {node.get_name(labels)}')

    add_paragraph(doc, 'Object properties', stylename='Subheading')
    obj = sorted([p for p in node.properties.values() if not p.is_datatype()],
                 key=lambda p: str(p.uriref))
    if obj:
        rows = [(str(p.get_name(labels)),
                 range_names(p, document.classes, labels),
                 'yes' if p.functional else 'no') for p in obj]
        add_table(doc, f'ObjectProperties_{node.symbol}', ['Name', 'Range', 'Functional'],
                  rows, [4, 7, 2.5])
    else:
        add_paragraph(doc, 'No object properties declared in this class.')

    add_paragraph(doc, 'Data properties', stylename='Subheading')
    data_props = document.class_data[node.uriref]
    if data_props:
        rows = []
        for prop, owner in data_props:
            declared = ('this class' if owner.uriref == node.uriref
                        else f'inherited from {owner.get_name(labels)}')
            rows.append((str(prop.get_name(labels)), prop.datatype_name(),
                         'yes' if prop.functional else 'no', declared))
        add_table(doc, f'DataProperties_{node.symbol}',
                  ['Name', 'Datatype', 'Functional', 'Declared in'],
                  rows, [4, 3, 2.5, 4])
    else:
        add_paragraph(doc, 'No data properties apply to this class.')


def object_properties_section(doc, graph, document, labels):
    """
    Adds the object properties section

    :param doc:
    :param graph:
    :param document:
    :param labels:
    :return:
    """
    add_heading(doc, 'Object properties', 1)
    rows = []
    for prop in sorted(document.object_properties.values(), key=lambda p: str(p.uriref)):
        rows.append((
            str(prop.get_name(labels)),
            breakable(prop.uriref),
            term_list(graph, prop.uriref, RDFS.domain, document.classes, labels),
            term_list(graph, prop.uriref, RDFS.range, document.classes, labels),
            property_characteristics(prop),
            prop.attributes.get(RDFS.comment) or '---',
        ))

    if rows:
        add_table(doc, 'ObjectPropertiesTable',
                  ['Name', 'URI', 'Domain', 'Range', 'Characteristics', 'Comment'],
                  rows, [2.3, 3.2, 2.4, 2.4, 2.3, 3.0])
    else:
        add_paragraph(doc, 'No object properties declared.')


def data_properties_section(doc, graph, document, labels):
    """
    Adds the data properties section

    :param doc:
    :param graph:
    :param document:
    :param labels:
    :return:
    """
    add_heading(doc, 'Data properties', 1)
    rows = []
    for prop in sorted(document.data_properties.values(), key=lambda p: str(p.uriref)):
        rows.append((
            str(prop.get_name(labels)),
            breakable(prop.uriref),
            term_list(graph, prop.uriref, RDFS.domain, document.classes, labels),
            term_list(graph, prop.uriref, RDFS.range, document.classes, labels),
            property_characteristics(prop),
            prop.attributes.get(RDFS.comment) or '---',
        ))

    if rows:
        add_table(doc, 'DataPropertiesTable',
                  ['Name', 'URI', 'Domain', 'Range', 'Characteristics', 'Comment'],
                  rows, [2.3, 3.2, 2.4, 2.4, 2.3, 3.0])
    else:
        add_paragraph(doc, 'No data properties declared.')


def appendix(doc, sources):
    """
    Adds the Mermaid sources appendix

    :param doc:
    :param sources:
    :return:
    """
    add_heading(doc, 'Mermaid sources', 1)
    for _, title, source in sources:
        add_heading(doc, title, 2)
        add_code(doc, source)


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument('--input', required=True, help='Input file')
    parser.add_argument('--output', default=None, help='Output ODT file')
    parser.add_argument('--format', required=True, choices=['xml', 'turtle'], help='File format')
    parser.add_argument('--labels', action='store_true', default=False,
                        help='use labels for generating names')
    parser.add_argument('--topclass', default=None, help='Document only a top class')
    parser.add_argument('--direct-only', action='store_true', default=False,
                        help='only data properties declared in each class')

    args = parser.parse_args(argv)

    if args.output is None:
        base = Path(args.input).with_suffix('')
    else:
        base = Path(args.output)
        if base.suffix.lower() == '.odt':
            base = base.with_suffix('')

    odtfile = Path(f'{base}.odt')
    figures = Path(f'{base}_figures')

    g = Graph()
    g.parse(args.input, format=args.format)

    print(f'OWL2ODT: translating {args.input} to ODT ...')

    document = build_document(g, args.input, args.labels,
                              args.topclass, args.direct_only)

    if not document.classes:
        raise SystemExit('OWL2ODT: no classes found in the ontology')

    if not document.order:
        print('OWL2ODT: Top class does not exists')
        return

    images = render_figures(document, figures)

    doc = OpenDocumentText()
    page_setup(doc)
    define_styles(doc)

    add_paragraph(doc, document.title, stylename='Title')
    add_paragraph(doc, 'Generated by owl2odt', stylename='Subtitle')
    add_paragraph(doc, time.strftime('%d/%m/%Y %H:%M:%S'), stylename='Subtitle')
    add_toc(doc)

    information_section(doc, document)

    hierarchy_section(doc, document, images, args.labels)

    add_heading(doc, 'Classes', 1)
    for i, c in enumerate(document.order, start=1):
        class_section(doc, c, document, images[f'class_{i:04d}'], args.labels)

    object_properties_section(doc, g, document, args.labels)
    data_properties_section(doc, g, document, args.labels)
    appendix(doc, document.sources)

    doc.save(str(odtfile))

    print(f'OWL2ODT: written {odtfile}')


if __name__ == '__main__':
    main()
