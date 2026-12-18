owl2else
=========

Utilities to transform ontology OWL 2 files to other formats.

- `owl2clips` transforms OWL 2 ontologies to the COOL CLIPS language
- `owl2plot` transforms OWL 2 ontologies to a plot using graphviz
- `owl2rdflib` transforms OWL 2 to a python file with a RDFlib
  `ClosedNamespace` object containing the vocabulary of the ontology
- `owl2mermaid` transforms OWL 2 ontologies to a Mermaid class diagram
- `owl2latex` transforms OWL 2 ontologies to a LaTeX document with the class
  hierarchy graph, classes, object properties and data properties

## Documentation

The complete command reference is in [docs/owl2else.md](docs/owl2else.md),
with a LaTeX version in [docs/owl2else.tex](docs/owl2else.tex).

## Installation

```
pip install .
```

This installs the `owl2clips`, `owl2plot`, `owl2rdflib`, `owl2mermaid` and
`owl2latex` commands. The scripts in `bin/` are kept as wrappers for running
the tools from a source checkout.

## Usage

All tools take the input ontology and its serialization format
(`xml` or `turtle`):

```
owl2clips   --input ontology.ttl --format turtle
owl2plot    --input ontology.ttl --format turtle --output ontology.pdf
owl2rdflib  --input ontology.ttl --format turtle
owl2mermaid --input ontology.ttl --format turtle --output ontology.mmd
owl2latex   --input ontology.ttl --format turtle --output ontology.tex
```

Common options:

- `--output FILE`: output file (defaults to the input name)
- `--labels`: use `rdfs:label` values instead of local names
- `--topclass CLASS` (`owl2plot`, `owl2mermaid`, `owl2latex`): plot only the
  given class and its descendants
- `--gformat {pdf,png,jpg,svg}` and `--dot` (`owl2plot`): output format and
  whether to keep the generated DOT file
- `--namespace URI` (`owl2rdflib`): namespace to use when the ontology has no
  `owl:Ontology` declaration
- `--figure-format {pdf,png}`, `--direct-only` and `--compile` (`owl2latex`):
  Mermaid figure format, only data properties declared in each class, and
  compile the generated document with `latexmk`

`owl2mermaid` always writes the Mermaid source (`.mmd`). With
`--gformat png|svg` (or an output ending in `.png`/`.svg`) it also renders
the diagram. `owl2latex` renders its Mermaid figures as part of the document
generation. Both use the `mermaidx` Python package
(`pip install .[mermaid]`), which must be installed separately.

## Development

Install the runtime dependencies (`rdflib`, `graphviz`), `mermaidx` for
diagram rendering, and pytest, then run:

```
pytest
```
