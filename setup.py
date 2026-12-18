"""
.. module:: setup.py

setup.py
******

:Description: setup.py

    Different Auxiliary functions used for different purposes

:Authors:
    bejar

:Version: 

:Date:  10/08/2020
"""

import setuptools

with open("README.md", "r") as fh:
    long_description = fh.read()

setuptools.setup(
    name="owl2else",
    version="1.2.0",
    author="Javier Bejar",
    author_email="bejar@cs.upc.edu",
    description="Utilities to transform ontology OWL2 files to other formats",
    long_description=long_description,
    long_description_content_type="text/markdown",
    url="https://github.com/bejar/owl2else",
    packages=setuptools.find_packages(),
    entry_points={
        'console_scripts': [
            'owl2clips = owl2conv.cli.owl2clips:main',
            'owl2plot = owl2conv.cli.owl2plot:main',
            'owl2rdflib = owl2conv.cli.owl2rdflib:main',
            'owl2mermaid = owl2conv.cli.owl2mermaid:main',
            'owl2latex = owl2conv.cli.owl2latex:main',
            'owl2odt = owl2conv.cli.owl2odt:main',
        ],
    },
    install_requires=['rdflib', 'graphviz'],
    extras_require={'mermaid': ['mermaidx'], 'odt': ['odfpy', 'mermaidx']},
    classifiers=[
        "Programming Language :: Python :: 3",
        "License :: OSI Approved :: MIT License",
        "Operating System :: OS Independent",
    ],
    python_requires='>=3.7',
)
