"""
:mod:`modellang_core.language.module_syntax` module.

Partition a single source into its native program and extension blocks.
"""

from __future__ import annotations

import re

from ..lexical import ID
from ..logic.formulas import SECTIONS
from ..math.expressions.parser import SECTIONS as MATH_SECTIONS
from ..numeric_syntax import is_fuzzy, is_probabilistic
from .declarations import Module
from .source import CURRENT_HEADERS, Node, source_header, source_level, tree
from .syntax import compile_native

# SECTION: CONSTANTS


# Only unconditional sections belong here. Structured goals depend on layout.
SECTION_LEVELS = {
    0: {'namespace', 'imports', 'individuals', 'attributes', 'relations'},
    4: SECTIONS,
    5: MATH_SECTIONS,
    6: {'algebra', 'symbols', 'strategies'},
    8: {'vocabulary'},
    9: {'base_uri', 'uris', 'equivalent', 'provenance'},
    11: {'uncertain'},
    18: {'constraints', 'goals'},
    19: {'timeline', 'temporal', 'intervals', 'ordering', 'contexts', 'spatial'},
    21: {'random_variables', 'bayesian', 'claims'},
    22: {'discover', 'sequences', 'conjectures'},
    23: {'structures', 'induction'},
    25: {'natural_functions'},
    26: {'citations'},
    27: {
        'analogy',
        'physics',
        'chemistry',
        'biology',
        'geology',
        'meteorology',
        'astronomy',
        'computer_science',
        'categories',
        'causal',
        'fuzzy',
        'joint_distributions',
    },
}


# !SECTION


# SECTION: FUNCTIONS


def split(
    source: str,
) -> tuple[Module, dict[str, Node]]:
    """
    Separate declarations from the native program and its extensions.

    Parameters
    ----------
    source : str
        Source text to interpret.

    Returns
    -------
    tuple
        Module and its remaining declaration blocks.

    Raises
    ------
    ValueError
        If the source lacks a valid module header or declaration.
    """
    original = source
    if source_level(source_header(source)) >= 21:
        # Also accept a continuation aligned under the text after a list bullet.
        source = re.sub(r'(?m)^(  - [^\n]*= *)\n      (?=\S)', r'\1\n    ', source)
    lines = source.splitlines()
    blocks: dict[str, Node] = {}
    fuzzy_proofs: list[Node] = []
    probability_proofs: list[Node] = []
    extensions = []
    root = tree(source)
    entries = list(root.mapping())
    version = next((v for k, v, _ in entries if k == 'version'), '')
    minor = source_level(version)
    extra = {
        key for level, keys in SECTION_LEVELS.items() if minor >= level for key in keys
    }
    if minor >= 21:
        has_fuzzy = minor >= 27 and any(k == 'fuzzy' for k, _, _ in entries)

        for header, _, section in entries:
            if header != 'prove' or not all(
                c.text.startswith('- ') for c in section.children
            ):
                continue
            retained = []
            for item in section.children:
                full_text = ' '.join(
                    [item.text, *(child.text for child in item.children)],
                )
                fuzzy_goal = has_fuzzy and is_fuzzy(full_text)
                if not fuzzy_goal and not is_probabilistic(full_text):
                    retained.append(item)
                    continue
                text = item.text[2:]
                lines[item.line - 1] = ''
                if item.children:
                    item.check(
                        len(item.children) == 1 and text.endswith('='),
                        'expected one continuation after =',
                    )
                    text += ' ' + item.children[0].leaf()
                    lines[item.children[0].line - 1] = ''
                proofs = fuzzy_proofs if fuzzy_goal else probability_proofs
                proofs.append(Node(item.line, text))
            section.children = retained
            if not retained:
                lines[section.line - 1] = ''
    if minor >= 20:
        from ..logic.frames import SECTIONS as MODAL

        extra.update(MODAL)
    nested = {key for key, _, node in entries if any(c.children for c in node.children)}
    if minor >= 19 and 'prove' in nested:
        extra.add('prove')
    if 'theorems' in nested:
        extra.discard('theorems')
    for i, (key, value, node) in enumerate(entries):
        if key != 'version' and key not in extra:
            continue
        if key == 'version':
            node.check(source_level(value) >= 3, 'imports require version: 1')
        elif key == 'base_uri':
            node.check(value, 'expected an absolute URI')
        elif key == 'namespace':
            node.check(re.fullmatch(ID, value), 'expected namespace identifier')
        else:
            node.check(node.children, f'{key} requires an indented block')
        blocks[key] = node
        end = (
            root.children[i + 1].line - 1 if i + 1 < len(root.children) else len(lines)
        )
        start = node.line - 1
        if key != 'version':
            extensions.append('\n'.join(lines[start:end]).rstrip())
        lines[start:end] = [''] * (end - start)
    if 'version' not in blocks:
        raise ValueError('imported module must declare version: 1')
    program = compile_native(
        '\n'.join(lines),
        scripts=minor >= 10,
        concepts=minor >= 17,
    )
    namespace = (
        blocks['namespace'].text.split(':', 1)[1].strip()
        if 'namespace' in blocks
        else program[0]
    )
    module = Module(
        namespace,
        program,
        '\n'.join(extensions),
        version.removesuffix('.0') if version not in CURRENT_HEADERS else version,
        fuzzy_proofs=fuzzy_proofs,
        probability_proofs=probability_proofs,
    )
    module.namespace_line = next(
        node.line
        for key, _, node in entries
        if key == ('namespace' if 'namespace' in blocks else 'ontology')
    )
    module.source = original
    module.graph_blocks = blocks
    return module, blocks


# !SECTION
