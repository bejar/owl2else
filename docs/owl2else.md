# owl2else documentation

`owl2else` is a collection of command-line tools that read an OWL 2 ontology
and translate it into other representations. Four commands are provided:

| Command | Result |
|---|---|
| `owl2clips` | COOL CLIPS classes and instances |
| `owl2plot` | A Graphviz plot of the class hierarchy and properties |
| `owl2rdflib` | A Python file with a RDFlib `ClosedNamespace` vocabulary |
| `owl2mermaid` | A Mermaid class diagram, optionally rendered to PNG/SVG |

## Contents

- [Overview](#overview)
- [Installation](#installation)
- [Common options](#common-options)
- [Output names](#output-names)
- [owl2clips](#owl2clips)
- [owl2plot](#owl2plot)
- [owl2rdflib](#owl2rdflib)
- [owl2mermaid](#owl2mermaid)
- [Examples](#examples)

## Overview

Every tool reads an RDF ontology with `rdflib`. The hierarchy-based tools
(`owl2clips`, `owl2plot`, `owl2mermaid`) walk:

- classes declared with `owl:Class` or referenced by `rdfs:subClassOf`;
- `rdfs:subClassOf` relations, including multiple inheritance and cycles;
- `owl:ObjectProperty` and `owl:DatatypeProperty` declarations with their
  `rdfs:domain` and `rdfs:range`;
- `owl:NamedIndividual` instances and their property values.

`owl:Thing` is treated as a virtual top class: it is not emitted, and its
subclasses become roots of the hierarchy. `owl2rdflib` instead collects the
classes, properties and named individuals as vocabulary terms.

The tools are available as installed commands and as wrappers in `bin/`.

## Installation

```bash
pip install .
```

This installs the `owl2clips`, `owl2plot`, `owl2rdflib` and `owl2mermaid`
commands.

Runtime requirements:

- `rdflib` and the `graphviz` Python package (installed with the project);
- the Graphviz `dot` executable for `owl2plot`;
- the `mermaidx` Python package (install with `pip install .[mermaid]`)
  only when `owl2mermaid` is asked to render PNG or SVG output.

## Common options

All four tools accept the same basic options:

| Option | Required | Default | Description |
|---|---|---|---|
| `--input FILE` | yes | — | Ontology file to read. |
| `--output FILE` | no | derived from the input | Output file or base name. Its exact meaning depends on the tool (see [Output names](#output-names)). |
| `--format {xml,turtle}` | yes | — | Serialization of the input file. |
| `--labels` | no | off | Use `rdfs:label` values (sanitized) instead of local names when generating identifiers. Missing labels fall back to local names. |
| `-h`, `--help` | no | — | Show usage and exit. |

## Output names

- **`owl2clips`**: without `--output`, writes `<input stem>.clp`. With
  `--output`, the value is used exactly as given (no extension is added).
- **`owl2plot`**: without `--output`, writes `<input stem>.<gformat>`
  (`pdf` by default). With `--output`, a final `.pdf`, `.png`, `.jpg` or
  `.svg` suffix selects the graphic format and is stripped from the base
  name; any other name is used as the base and `--gformat` decides the
  extension.
- **`owl2rdflib`**: writes `<base>.py`. A `.py` suffix on `--output` is
  stripped; the namespace variable is the upper-case, sanitized output
  basename.
- **`owl2mermaid`**: always writes `<base>.mmd`. When rendering is requested,
  it also writes `<base>.<gformat>`. An `--output` ending in `.png` or `.svg`
  selects the render format.

## owl2clips

**Purpose:** translate an ontology into the COOL object language of CLIPS.
Each OWL class becomes a `defclass` (with slots for its properties), and each
named individual becomes an entry in `definstances`.

**Synopsis**

```bash
owl2clips --input ontology.ttl --format turtle
           [--output ontology.clp] [--labels]
```

**Tool-specific options:** none; `owl2clips` accepts the
[common options](#common-options) only.

**Output:** a `.clp` file containing:

- one `(defclass ...)` per class, in an order where superclasses are defined
  before subclasses;
- `(is-a ...)` with every direct superclass (CLIPS multiple inheritance);
- one `(definstances instances ...)` block with the individuals, their class
  and their property values.

Classes without a superclass inherit from `USER`. Datatype properties become
slots of type `STRING`, `INTEGER`, `FLOAT` or `SYMBOL`; object properties
become slots of type `INSTANCE`.

**Notes:**

- A cycle in `rdfs:subClassOf` is reported on stderr and one edge is dropped so
  the CLIPS output stays acyclic.
- An individual whose class is not part of the hierarchy is reported on
  stderr and skipped.
- If the ontology contains no classes, the command prints a message and exits
  with status 1.

## owl2plot

**Purpose:** draw the class hierarchy and property links with Graphviz.
Inheritance edges are labelled `is-a`; object-property links are drawn in red
with the property name. Datatype properties are shown as fields of the class
record.

**Synopsis**

```bash
owl2plot --input ontology.ttl --format turtle
          [--output ontology.pdf]
          [--gformat {pdf,png,jpg,svg}] [--labels]
          [--dot] [--topclass CLASS]
```

**Tool-specific options**

| Option | Required | Default | Description |
|---|---|---|---|
| `--gformat {pdf,png,jpg,svg}` | no | `pdf` | Graphic format of the rendered file. |
| `--dot` | no | off | Keep the intermediate Graphviz source (`<base>.gv`). |
| `--topclass CLASS` | no | all classes | Draw only `CLASS` and its descendants. |

**Output:** a rendered graphic in the selected format. With `--dot`, the
Graphviz source is kept next to it.

**Notes:**

- If `--topclass` does not match any class, a message is printed and no file
  is written.
- A class with several superclasses produces one `is-a` edge per parent.
- Cycles are allowed and are drawn as cycles.
- If the ontology contains no classes, the command prints a message and exits
  with status 1.

## owl2rdflib

**Purpose:** generate a Python module that defines a RDFlib
`ClosedNamespace` for the ontology vocabulary, so terms can be used as
`PEOPLE.Person` instead of writing URIs by hand.

**Synopsis**

```bash
owl2rdflib --input ontology.ttl --format turtle
            [--output ontology.py] [--labels]
            [--namespace URI]
```

**Tool-specific options**

| Option | Required | Default | Description |
|---|---|---|---|
| `--namespace URI` | no | the `owl:Ontology` URI | Namespace URI of the generated `ClosedNamespace` when the ontology has no `owl:Ontology` declaration. If neither is available, the input file URI is used. |

**Output:** a `.py` file containing:

```python
from rdflib import URIRef
from rdflib.namespace import ClosedNamespace

PEOPLE = ClosedNamespace(
    uri=URIRef('http://example.org/people/'),
    terms=[
        # Classes
        'Person',
        ...
    ]
)
```

Classes, object properties, datatype properties and named individuals are
written in separate commented groups. With `--labels`, the terms are the
sanitized labels instead of the local names.

**Notes:**

- The namespace variable is the upper-case output basename with every
  non-identifier character replaced by `_` (`my-vocab` becomes `MY_VOCAB`).
- Terms are written with Python `repr`, so quotes and other special
  characters in labels are escaped safely.

## owl2mermaid

**Purpose:** translate the ontology into a Mermaid `classDiagram` that can be
rendered by Mermaid or pasted into a Mermaid-compatible editor.

**Synopsis**

```bash
owl2mermaid --input ontology.ttl --format turtle
             [--output ontology.mmd]
             [--labels] [--topclass CLASS]
             [--gformat {png,svg}]
```

**Tool-specific options**

| Option | Required | Default | Description |
|---|---|---|---|
| `--topclass CLASS` | no | all classes | Diagram only `CLASS` and its descendants. |
| `--gformat {png,svg}` | no | source only | Render the diagram with `mermaidx` in addition to writing the `.mmd` source. |

**Output:** a Mermaid class diagram with `direction LR`:

- one `class` declaration per class, with datatype properties as members
  (`+STRING hasName`);
- one inheritance line per parent (`Parent <|-- Child`);
- one association per object property and range
  (`Domain --> Range : property`);
- referenced classes outside the selected subtree are declared too.

**Notes:**

- The `.mmd` source is always written, even when rendering is requested.
- Rendering requires `mermaidx`. If it is not installed, the command
  exits with an error after writing the source.
- If `--topclass` does not match any class, a message is printed and no file
  is written.
- If the ontology contains no classes, the command prints a message and exits
  with status 1.

## Examples

The examples use this small ontology, `people.ttl`:

```turtle
@prefix : <http://example.org/people/> .
@prefix owl: <http://www.w3.org/2002/07/owl#> .
@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .
@prefix xsd: <http://www.w3.org/2001/XMLSchema#> .

<http://example.org/people/> a owl:Ontology .

:Person a owl:Class .
:Employee a owl:Class ; rdfs:subClassOf :Person .
:Organization a owl:Class .

:hasName a owl:DatatypeProperty ; rdfs:domain :Person ; rdfs:range xsd:string .
:worksFor a owl:ObjectProperty ; rdfs:domain :Employee ; rdfs:range :Organization .

:alice a owl:NamedIndividual, :Employee ; :hasName "Alice" ; :worksFor :acme .
:acme a owl:NamedIndividual, :Organization .
```

### CLIPS

```bash
owl2clips --input people.ttl --format turtle
```

```clips
(defclass Person
    (is-a USER)
    ...
    (multislot hasName
        (type STRING)
        ...)
)

(defclass Employee
    (is-a Person)
    ...
)

(definstances instances
    ([alice] of Employee
         (hasName "Alice")
         (worksFor [acme])
    )

    ([acme] of Organization
    )
)
```

### Graphviz plot

```bash
owl2plot --input people.ttl --format turtle --output people.svg
```

```dot
digraph people {
    Person      [label=" <l> Person | { hasName |STRING}"];
    Employee    [label=" <l> Employee"];
    Organization [label=" <l> Organization"];
    Employee -> Person       [label="is-a"];
    Employee -> Organization:l [label=worksFor, color=red];
}
```

The command renders this to `people.svg` (or another `--gformat`).

### RDFlib namespace

```bash
owl2rdflib --input people.ttl --format turtle
```

```python
PEOPLE = ClosedNamespace(
    uri=URIRef('http://example.org/people/'),
    terms=[
        # Classes
        'Employee',
        'Organization',
        'Person',

        # Object properties
        'worksFor',

        # Data properties
        'hasName',

        # Named Individuals
        'acme',
        'alice'
    ]
)
```

### Mermaid diagram

```bash
owl2mermaid --input people.ttl --format turtle
```

```mermaid
classDiagram
    direction LR
    class Employee["Employee"]
    class Organization["Organization"]
    class Person["Person"] {
        +STRING hasName
    }
    Person <|-- Employee
    Employee --> Organization : worksFor
```

Adding `--gformat svg` also renders `people.svg` with `mermaidx`.
# owl2else documentation

`owl2else` is a collection of command-line tools that read an OWL 2 ontology
and translate it into other representations. Five commands are provided:

| Command | Result |
|---|---|
| `owl2clips` | COOL CLIPS classes and instances |
| `owl2plot` | A Graphviz plot of the class hierarchy and properties |
| `owl2rdflib` | A Python file with a RDFlib `ClosedNamespace` vocabulary |
| `owl2mermaid` | A Mermaid class diagram, optionally rendered to PNG/SVG |
| `owl2latex` | A LaTeX document with hierarchy, classes and properties |

## Contents

- [Overview](#overview)
- [Installation](#installation)
- [Common options](#common-options)
- [Output names](#output-names)
- [owl2clips](#owl2clips)
- [owl2plot](#owl2plot)
- [owl2rdflib](#owl2rdflib)
- [owl2mermaid](#owl2mermaid)
- [owl2latex](#owl2latex)
- [Examples](#examples)

## Overview

Every tool reads an RDF ontology with `rdflib`. The hierarchy-based tools
(`owl2clips`, `owl2plot`, `owl2mermaid`, `owl2latex`) walk:

- classes declared with `owl:Class` or referenced by `rdfs:subClassOf`;
- `rdfs:subClassOf` relations, including multiple inheritance and cycles;
- `owl:ObjectProperty` and `owl:DatatypeProperty` declarations with their
  `rdfs:domain` and `rdfs:range`;
- `owl:NamedIndividual` instances and their property values.

`owl:Thing` is treated as a virtual top class: it is not emitted, and its
subclasses become roots of the hierarchy. `owl2rdflib` instead collects the
classes, properties and named individuals as vocabulary terms.

The tools are available as installed commands and as wrappers in `bin/`.

## Installation

```bash
pip install .
```

This installs the `owl2clips`, `owl2plot`, `owl2rdflib`, `owl2mermaid` and
`owl2latex` commands.

Runtime requirements:

- `rdflib` and the `graphviz` Python package (installed with the project);
- the Graphviz `dot` executable for `owl2plot`;
- the `mermaidx` Python package (install with `pip install .[mermaid]`)
  for `owl2mermaid` rendering and for `owl2latex` figures;
- `latexmk` (optional) when `owl2latex --compile` is used.

## Common options

All five tools accept the same basic options:

| Option | Required | Default | Description |
|---|---|---|---|
| `--input FILE` | yes | — | Ontology file to read. |
| `--output FILE` | no | derived from the input | Output file or base name. Its exact meaning depends on the tool (see [Output names](#output-names)). |
| `--format {xml,turtle}` | yes | — | Serialization of the input file. |
| `--labels` | no | off | Use `rdfs:label` values (sanitized) instead of local names when generating identifiers. Missing labels fall back to local names. |
| `-h`, `--help` | no | — | Show usage and exit. |

## Output names

- **`owl2clips`**: without `--output`, writes `<input stem>.clp`. With
  `--output`, the value is used exactly as given (no extension is added).
- **`owl2plot`**: without `--output`, writes `<input stem>.<gformat>`
  (`pdf` by default). With `--output`, a final `.pdf`, `.png`, `.jpg` or
  `.svg` suffix selects the graphic format and is stripped from the base
  name; any other name is used as the base and `--gformat` decides the
  extension.
- **`owl2rdflib`**: writes `<base>.py`. A `.py` suffix on `--output` is
  stripped; the namespace variable is the upper-case, sanitized output
  basename.
- **`owl2mermaid`**: always writes `<base>.mmd`. When rendering is requested,
  it also writes `<base>.<gformat>`. An `--output` ending in `.png` or `.svg`
  selects the render format.
- **`owl2latex`**: writes `<base>.tex` and a `<base>_figures/` directory with
  the Mermaid sources and rendered figures. A `.tex` suffix on `--output` is
  stripped from the base name.

## owl2clips

**Purpose:** translate an ontology into the COOL object language of CLIPS.
Each OWL class becomes a `defclass` (with slots for its properties), and each
named individual becomes an entry in `definstances`.

**Synopsis**

```bash
owl2clips --input ontology.ttl --format turtle
           [--output ontology.clp] [--labels]
```

**Tool-specific options:** none; `owl2clips` accepts the
[common options](#common-options) only.

**Output:** a `.clp` file containing:

- one `(defclass ...)` per class, in an order where superclasses are defined
  before subclasses;
- `(is-a ...)` with every direct superclass (CLIPS multiple inheritance);
- one `(definstances instances ...)` block with the individuals, their class
  and their property values.

Classes without a superclass inherit from `USER`. Datatype properties become
slots of type `STRING`, `INTEGER`, `FLOAT` or `SYMBOL`; object properties
become slots of type `INSTANCE`.

**Notes:**

- A cycle in `rdfs:subClassOf` is reported on stderr and one edge is dropped so
  the CLIPS output stays acyclic.
- An individual whose class is not part of the hierarchy is reported on
  stderr and skipped.
- If the ontology contains no classes, the command prints a message and exits
  with status 1.

## owl2plot

**Purpose:** draw the class hierarchy and property links with Graphviz.
Inheritance edges are labelled `is-a`; object-property links are drawn in red
with the property name. Datatype properties are shown as fields of the class
record.

**Synopsis**

```bash
owl2plot --input ontology.ttl --format turtle
          [--output ontology.pdf]
          [--gformat {pdf,png,jpg,svg}] [--labels]
          [--dot] [--topclass CLASS]
```

**Tool-specific options**

| Option | Required | Default | Description |
|---|---|---|---|
| `--gformat {pdf,png,jpg,svg}` | no | `pdf` | Graphic format of the rendered file. |
| `--dot` | no | off | Keep the intermediate Graphviz source (`<base>.gv`). |
| `--topclass CLASS` | no | all classes | Draw only `CLASS` and its descendants. |

**Output:** a rendered graphic in the selected format. With `--dot`, the
Graphviz source is kept next to it.

**Notes:**

- If `--topclass` does not match any class, a message is printed and no file
  is written.
- A class with several superclasses produces one `is-a` edge per parent.
- Cycles are allowed and are drawn as cycles.
- If the ontology contains no classes, the command prints a message and exits
  with status 1.

## owl2rdflib

**Purpose:** generate a Python module that defines a RDFlib
`ClosedNamespace` for the ontology vocabulary, so terms can be used as
`PEOPLE.Person` instead of writing URIs by hand.

**Synopsis**

```bash
owl2rdflib --input ontology.ttl --format turtle
            [--output ontology.py] [--labels]
            [--namespace URI]
```

**Tool-specific options**

| Option | Required | Default | Description |
|---|---|---|---|
| `--namespace URI` | no | the `owl:Ontology` URI | Namespace URI of the generated `ClosedNamespace` when the ontology has no `owl:Ontology` declaration. If neither is available, the input file URI is used. |

**Output:** a `.py` file containing:

```python
from rdflib import URIRef
from rdflib.namespace import ClosedNamespace

PEOPLE = ClosedNamespace(
    uri=URIRef('http://example.org/people/'),
    terms=[
        # Classes
        'Person',
        ...
    ]
)
```

Classes, object properties, datatype properties and named individuals are
written in separate commented groups. With `--labels`, the terms are the
sanitized labels instead of the local names.

**Notes:**

- The namespace variable is the upper-case output basename with every
  non-identifier character replaced by `_` (`my-vocab` becomes `MY_VOCAB`).
- Terms are written with Python `repr`, so quotes and other special
  characters in labels are escaped safely.

## owl2mermaid

**Purpose:** translate the ontology into a Mermaid `classDiagram` that can be
rendered by Mermaid or pasted into a Mermaid-compatible editor.

**Synopsis**

```bash
owl2mermaid --input ontology.ttl --format turtle
             [--output ontology.mmd]
             [--labels] [--topclass CLASS]
             [--gformat {png,svg}]
```

**Tool-specific options**

| Option | Required | Default | Description |
|---|---|---|---|
| `--topclass CLASS` | no | all classes | Diagram only `CLASS` and its descendants. |
| `--gformat {png,svg}` | no | source only | Render the diagram with `mermaidx` in addition to writing the `.mmd` source. |

**Output:** a Mermaid class diagram with `direction LR`:

- one `class` declaration per class, with datatype properties as members
  (`+STRING hasName`);
- one inheritance line per parent (`Parent <|-- Child`);
- one association per object property and range
  (`Domain --> Range : property`);
- referenced classes outside the selected subtree are declared too.

**Notes:**

- The `.mmd` source is always written, even when rendering is requested.
- Rendering requires `mermaidx`. If it is not installed, the command
  exits with an error after writing the source.
- If `--topclass` does not match any class, a message is printed and no file
  is written.
- If the ontology contains no classes, the command prints a message and exits
  with status 1.

## owl2latex

**Purpose:** translate the ontology into a standalone LaTeX document containing
the ontology information, a Mermaid-rendered class hierarchy, one section per
class, and the object and data property tables.

**Synopsis**

```bash
owl2latex --input ontology.ttl --format turtle
           [--output ontology.tex]
           [--labels] [--topclass CLASS]
           [--figure-format {pdf,png}]
           [--direct-only] [--compile]
```

**Tool-specific options**

| Option | Required | Default | Description |
|---|---|---|---|
| `--topclass CLASS` | no | all classes | Document only `CLASS` and its descendants. |
| `--figure-format {pdf,png}` | no | `pdf` | Format of the rendered Mermaid figures. |
| `--direct-only` | no | off | Per-class diagrams list only data properties declared in that class, not inherited ones. |
| `--compile` | no | off | Compile the generated document to PDF with `latexmk`. |

**Output:** a `.tex` document and a `<base>_figures/` directory with one `.mmd`
source and one rendered figure for the hierarchy and for every class.

The document contains:

- ontology information (URI, source, date, counts);
- the class hierarchy as a Mermaid figure plus a summary table;
- a Classes section with one subsection per class: URI, label, direct
  superclasses, comment, object-property and data-property tables, and a
  Mermaid class diagram listing all applicable data properties;
- Object properties and Data properties sections with domain, range,
  characteristics and comments;
- an appendix listing every generated Mermaid source.

**Notes:**

- Text and labels are escaped for both LaTeX and Mermaid.
- Inherited data properties are included in per-class diagrams by default;
  `--direct-only` restricts them to properties declared in the class itself.
- Figures are rendered with `mermaidx`. If it is not installed, the command
  exits with an error.
- `--compile` requires `latexmk` and a LaTeX installation.
- If `--topclass` does not match any class, a message is printed and no file
  is written.
- If the ontology contains no classes, the command prints a message and exits
  with status 1.

## Examples

The examples use this small ontology, `people.ttl`:

```turtle
@prefix : <http://example.org/people/> .
@prefix owl: <http://www.w3.org/2002/07/owl#> .
@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .
@prefix xsd: <http://www.w3.org/2001/XMLSchema#> .

<http://example.org/people/> a owl:Ontology .

:Person a owl:Class .
:Employee a owl:Class ; rdfs:subClassOf :Person .
:Organization a owl:Class .

:hasName a owl:DatatypeProperty ; rdfs:domain :Person ; rdfs:range xsd:string .
:worksFor a owl:ObjectProperty ; rdfs:domain :Employee ; rdfs:range :Organization .

:alice a owl:NamedIndividual, :Employee ; :hasName "Alice" ; :worksFor :acme .
:acme a owl:NamedIndividual, :Organization .
```

### CLIPS

```bash
owl2clips --input people.ttl --format turtle
```

```clips
(defclass Person
    (is-a USER)
    ...
    (multislot hasName
        (type STRING)
        ...)
)

(defclass Employee
    (is-a Person)
    ...
)

(definstances instances
    ([alice] of Employee
         (hasName "Alice")
         (worksFor [acme])
    )

    ([acme] of Organization
    )
)
```

### Graphviz plot

```bash
owl2plot --input people.ttl --format turtle --output people.svg
```

```dot
digraph people {
    Person      [label=" <l> Person | { hasName |STRING}"];
    Employee    [label=" <l> Employee"];
    Organization [label=" <l> Organization"];
    Employee -> Person       [label="is-a"];
    Employee -> Organization:l [label=worksFor, color=red];
}
```

The command renders this to `people.svg` (or another `--gformat`).

### RDFlib namespace

```bash
owl2rdflib --input people.ttl --format turtle
```

```python
PEOPLE = ClosedNamespace(
    uri=URIRef('http://example.org/people/'),
    terms=[
        # Classes
        'Employee',
        'Organization',
        'Person',

        # Object properties
        'worksFor',

        # Data properties
        'hasName',

        # Named Individuals
        'acme',
        'alice'
    ]
)
```

### Mermaid diagram

```bash
owl2mermaid --input people.ttl --format turtle
```

```mermaid
classDiagram
    direction LR
    class Employee["Employee"]
    class Organization["Organization"]
    class Person["Person"] {
        +STRING hasName
    }
    Person <|-- Employee
    Employee --> Organization : worksFor
```

Adding `--gformat svg` also renders `people.svg` with `mermaidx`.

### LaTeX document

```bash
owl2latex --input people.ttl --format turtle
```

```latex
\section{Class hierarchy}
\begin{figure}[H]
  \centering
  \includegraphics[width=\linewidth]{people_figures/hierarchy.pdf}
  \caption{Class hierarchy}
\end{figure}

\section{Classes}
\subsection{Employee}
...
\begin{longtable}{@{}p{4cm}p{3cm}p{2cm}p{4cm}@{}}
\toprule
\textbf{Name} & \textbf{Datatype} & \textbf{Functional} & \textbf{Declared in} \\
\midrule
hasAge & INTEGER & no & inherited from Person \\
hasName & STRING & no & inherited from Person \\
\bottomrule
\end{longtable}
```

The full document and figures are written to `people.tex` and
`people_figures/`; adding `--compile` builds `people.pdf` with `latexmk`.
