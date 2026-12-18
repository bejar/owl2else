"""
.. module:: mermaid

mermaid
******

:Description: mermaid

    Utilities to build and render Mermaid diagrams

:Authors:
    bejar

:Version:

:Date:
"""
import re
from pathlib import Path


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


def render_mermaid(source, output, **options):
    """
    Renders a Mermaid file using the mermaidx library

    :param source:
    :param output:
    :param options: extra options passed to the mermaidx save method
    :return:
    """
    try:
        import mermaidx
    except ImportError:
        raise SystemExit('mermaidx is not installed '
                         '(install it with "pip install .[mermaid]")') from None

    diagram = mermaidx.render(Path(source).read_text())
    diagram.save(str(output), **options)
