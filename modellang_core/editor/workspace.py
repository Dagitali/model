"""
:mod:`modellang_core.editor.workspace` module.

Coordinate workspace files, completions, and cross-document edits.
"""

from __future__ import annotations

import os
import re
from collections.abc import Iterator
from pathlib import Path
from typing import Any, Self

from ..language.syntax import parse
from ..lexical import ID
from ..ontology import STD
from ..ontology.standard_library import standard_terms
from ..ontology.vocabulary import dictionary_terms, validate_dictionary
from .document import Doc, overlay
from .positions import offset, path_of, protected, span

# SECTION: CONSTANTS


KEYS = {
    'worlds': 'Possible worlds and their local facts.',
    'accessibility': 'Directed edges between possible worlds.',
    'agents': 'Per-agent knowledge partitions and belief alternatives.',
    'fuzzy': 'Graded sets with exact membership functions.',
    'laws': 'Formulas checked at every world under all valuations.',
    'timeline': 'Dated memberships. The until boundary is exclusive.',
    'temporal': 'Relations to prove between named intervals.',
    'contexts': 'Independent assumption sets with optional parent inheritance.',
    'spatial': 'Opt-in inverse, symmetric and transitive spatial relations.',
    'instance_of': 'Class membership in typed facts and proofs, a relation in implicit mode.',
    'predicates': 'Declare first-order predicates with ordered argument types.',
    'propositions': 'Declare Boolean names without assigning truth values.',
    'equivalent_to': 'Mutual class inclusion.',
    'disjoint_with': 'No individual may belong to both classes.',
    'is_a': 'Membership or subclass relationship.',
    'has_a': 'Assigns a property value.',
    'given': 'Assumptions local to the theorem.',
    'prove': 'Goal to establish.',
    'apply': 'Apply a named rule to derive one new conclusion.',
    'citations': 'Source passages bound to existing ontology statements.',
    'qed': 'End a checked proof.',
    'automatic': 'Search for relevant premises and replay each successful proof step.',
    'uncertain': 'Tentative memberships supply no proof premises.',
    'imports': 'Bind an alias to a local, standard or locked package module.',
    'proofs': 'Ground claims to check against the linked ontology.',
}
MATH = {
    'box': '□',
    'diamond': '◇',
    'forall': '∀',
    'exists': '∃',
    'and': '∧',
    'or': '∨',
    'xor': '⊕',
    'not': '¬',
    'implies': '⇒',
    'iff': '⇔',
    'in': '∈',
    'notin': '∉',
    'subseteq': '⊆',
    'subset': '⊂',
    'union': '∪',
    'cap': '∩',
    'cup': '∪',
    'emptyset': '∅',
    'neq': '≠',
    'le': '≤',
    'ge': '≥',
    'divides': '∣',
    'equiv': '≡',
    'nat': 'ℕ',
    'int': 'ℤ',
    'real': 'ℝ',
    'rat': 'ℚ',
    'mapsto': '↦',
}
SECTIONS = """
ontology version declarations namespace imports classes individuals propositions predicates
attributes relations is_a has_a properties instances instance_of facts rules
proofs prove theorems queries definitions axioms lemmas strategies vocabulary
sets numbers tuples binary_relations functions evaluate symbols algebra base_uri
uris equivalent provenance uncertain constraints goals timeline temporal
intervals ordering contexts spatial modal worlds accessibility agents laws
counterfactuals random_variables joint_distributions bayesian causal fuzzy claims
sequences discover conjectures structures induction natural_functions citations
analogy physics chemistry biology geology meteorology astronomy computer_science
categories
""".split()


# !SECTION


# SECTION: CLASSES


class Workspace:
    """Coordinate open documents, project files, and cross-file edits."""

    def __init__(self: Self) -> None:
        """Initialize the buffer and version registries."""
        self.buffers: dict[Path, str] = {}
        self.roots: list[Path] = []
        self.versions: dict[Path, int] = {}
        self.uris: dict[Path, str] = {}

    def complete(
        self: Self,
        doc: Doc,
        pos: dict[str, int],
    ) -> list[dict[str, Any]]:
        """
        Suggest completions in the current syntactic context.

        Parameters
        ----------
        doc : Doc
            Source buffer and its symbol index.
        pos : dict
            Zero-based line and UTF-16 character position.

        Returns
        -------
        list
            Distinct completion items for the current cursor.
        """
        i, line, col = doc.position(pos)
        head = line[:col]
        section = doc.sections[i]
        options = {}

        def add(
            label: str,
            kind: int = 6,
            desc: str = 'MODEL symbol',
            value: str | None = None,
        ) -> None:
            """
            Register a completion item and its replacement text.

            Parameters
            ----------
            label : str
                Name used to identify the statement in reports.
            kind : int, optional
                Language server completion item code.
            desc : str, optional
                Description shown by the editor.
            value : str, optional
                Replacement text for the completion.
            """
            options[label] = dict(
                label=label,
                kind=kind,
                detail=desc,
                insertText=value or label,
            )

        math = re.search(r'\\([a-z]*)$', head)
        if math:
            return [
                dict(
                    label='\\' + k,
                    kind=24,
                    detail=v,
                    textEdit=dict(range=span(i, line, math.start(), col), newText=v),
                )
                for k, v in MATH.items()
                if k.startswith(math[1])
            ]
        alias = re.search(rf'({ID})\.{ID}?$', head) or re.search(rf'({ID})\.$', head)
        if section == 'imports' and head.startswith(' '):
            if 'pkg.' not in head and 'std.' not in head:
                for path in sorted(doc.path.parent.glob('*.model')):
                    if path != doc.path and not path.is_symlink():
                        add(path.name, 17, 'Local ontology')
                for path in sorted(doc.path.parent.glob('*/*.model')):
                    if path.resolve().is_relative_to(doc.path.parent):
                        add(
                            path.relative_to(doc.path.parent).as_posix(),
                            17,
                            'Local ontology',
                        )
            for p in STD.glob('*.model') if 'pkg.' not in head else []:
                add(
                    p.stem if 'std.' in head else 'std.' + p.stem,
                    9,
                    'Standard ontology',
                )
            if doc.path.parent.name == 'src' and 'std.' not in head:
                from ..distribution.packages import installed

                try:
                    project = installed(doc.path.parent.parent)
                    for n in project.main.deps:
                        add(n if 'pkg.' in head else 'pkg.' + n, 9, 'Locked package')
                except (OSError, ValueError):
                    pass
        elif not head.startswith(' '):
            for k in SECTIONS:
                add(k, 14, 'MODEL section', k + ': ')
        else:
            owner = doc
            if alias:
                target = doc.target(alias[1])
                if not target or not (target.exists() or target in self.buffers):
                    return []
                owner = self.doc(target)
            else:
                if match := re.search(
                    r'(?:\b(?:is_a|instance_of)|^\s+(?:domain|range):)\s+(\w*)$'
                    if section not in ('instances', 'instance_of')
                    else r':\s+(\w*)$',
                    head,
                ):
                    end = col
                    while end < len(line) and (line[end].isalnum() or line[end] == '_'):
                        end += 1
                    for ref, word in self.dictionary_classes(doc, match[1]).items():
                        add(ref, 7, 'Dictionary class')
                        options[ref]['filterText'] = word
                        options[ref]['textEdit'] = dict(
                            range=span(i, line, match.start(1), end),
                            newText=ref,
                        )
                if section == 'classes' and head.startswith('    ') and doc.level >= 17:
                    from ..ontology.concepts import KEYS as CLASS_FIELDS

                    for k in sorted(CLASS_FIELDS):
                        add(k, 14, 'Class definition', k + ': ')
                if (
                    section
                    in (
                        'proofs',
                        'prove',
                        'worlds',
                        'laws',
                        'counterfactuals',
                    )
                    and doc.level >= 20
                ):
                    for word in (
                        'knows',
                        'believes',
                        'necessarily',
                        'possibly',
                        'impossibly',
                        'contingently',
                        'actually',
                    ):
                        add(word, 14, 'Modal operator', word + ' ')
                if section == 'strategies' and doc.level >= 24:
                    add('automatic', 14, KEYS['automatic'])
                if section in ('proofs', 'evaluate') and doc.level >= 21:
                    from ..math.probability import FUNCTIONS

                    if section in ('proofs', 'evaluate') and re.search(
                        r'(?m)^fuzzy *:',
                        doc.text,
                    ):
                        add('degree', 3, 'Fuzzy membership', 'degree(')
                    for word in FUNCTIONS.split('|'):
                        add(word, 3, 'Exact probability', word + '(')
                for a in doc.imports:
                    add(a, 9, 'Module alias')
                if section in ('rules', 'theorems', 'proofs', 'facts'):
                    for k in (
                        'is_a',
                        'instance_of',
                        'has_a',
                        'given',
                        'prove',
                        'apply',
                        'qed',
                    ):
                        add(k, 14, KEYS[k])
            for name, (kind, *_) in owner.symbols.items():
                if re.search(r'(?:is_a|domain:)\s+\S*$', head) and kind != 'classes':
                    continue
                if 'has_a ' in head and kind not in ('attributes', 'relations'):
                    continue
                if 'apply:' in head and kind != 'rules':
                    continue
                add(name, 7 if kind == 'classes' else 6, kind + ' · ' + owner.path.name)
        return list(options.values())

    def dictionary_classes(
        self: Self,
        doc: Doc,
        prefix: str,
    ) -> dict[str, str]:
        """
        Find qualified class completions even in an unfinished parent file.

        Parameters
        ----------
        doc : Doc
            Importing document.
        prefix : str
            Partial identifier at the cursor.

        Returns
        -------
        dict
            Qualified replacements mapped to matching English spellings.
        """
        dictionaries = {}
        matches: dict[str, str] = {}
        for alias, rel in sorted(doc.imports.items()):
            target = doc.target(alias)
            if target is None:
                continue
            try:
                if rel.endswith('.model') and target in self.buffers:
                    text = self.buffers[target]
                elif target.is_file():
                    text = target.read_text(encoding='utf8')
                else:
                    continue
                if target.parent == STD:
                    for term in standard_terms(target, text):
                        if term.kind == 'class' and term.symbol.casefold().startswith(
                            prefix.casefold(),
                        ):
                            matches[f'{alias}.{term.symbol}'] = term.symbol
                    continue
                if 'vocabulary' not in text:
                    continue
                dictionaries[alias] = validate_dictionary(text, target)
            except (OSError, ValueError, RecursionError):
                continue  # Import diagnostics remain available while editing.
        for kind, word, reference in dictionary_terms(dictionaries):
            if (
                kind == 'class'
                and '.' not in word
                and word.startswith(prefix.casefold())
            ):
                matches.setdefault(reference, word)
        return matches

    def doc(
        self: Self,
        path: Path,
    ) -> Doc:
        """
        Read a document, preferring its open buffer.

        Parameters
        ----------
        path : Path
            Location of the source or artifact.

        Returns
        -------
        Doc
            Index of the latest available source text.
        """
        return Doc(
            path,
            self.buffers[path]
            if path in self.buffers
            else path.read_text(encoding='utf8'),
            uri=self.uris.get(path),
        )

    def files(
        self: Self,
        path: Path,
    ) -> list[Path]:
        """
        Collect the source files participating in a workspace request.

        Parameters
        ----------
        path : Path
            Location of the source or artifact.

        Returns
        -------
        list
            Paths eligible for cross-file references.

        Raises
        ------
        ValueError
            If the workspace exceeds the reference search limit.
        """
        paths = {path, *self.buffers}
        for root in self.roots:
            if not path.is_relative_to(root):
                continue
            for folder, dirs, files in os.walk(root):
                dirs[:] = [
                    d
                    for d in dirs
                    if not d.startswith('.')
                    and d not in ('node_modules', 'dist', 'build', 'venv')
                ]
                for f in files:
                    p = Path(folder) / f
                    if f.endswith('.model') and not p.is_symlink():
                        paths.add(p)
                    if len(paths) > 500:
                        raise ValueError(
                            'Open a smaller workspace for references and rename (500 MODEL files maximum)',
                        )
        return sorted(paths)

    def occurrences(
        self: Self,
        owner: Doc,
        name: str,
        include: bool = True,
    ) -> Iterator[dict[str, Any]]:
        """
        Enumerate matching source locations across the workspace.

        Parameters
        ----------
        owner : Doc
            Document containing the declaration.
        name : str
            Identifier to look up or declare.
        include : bool, optional
            Whether to include the declaration itself.

        Yields
        ------
        dict
            Source location of a matching occurrence.
        """
        decl = owner.declaration(name)
        for path in self.files(owner.path):
            d = self.doc(path)
            aliases = {a for a in d.imports if d.target(a) == owner.path}
            if path != owner.path and not aliases:
                continue
            for alias, word, i, a, b in d.tokens:
                if word != name or not (
                    (alias is None and path == owner.path) or alias in aliases
                ):
                    continue
                loc = d.loc(i, a, b)
                if loc != decl:
                    yield loc
        if include:
            yield decl

    def rename(
        self: Self,
        owner: Doc | None,
        name: str | None,
        new: str,
    ) -> dict[str, Any]:
        """
        Prepare workspace edits for a validated rename.

        Parameters
        ----------
        owner : Doc or None
            Document containing the declaration.
        name : str or None
            Identifier to look up or declare.
        new : str
            Replacement identifier.

        Returns
        -------
        dict
            Text replacements grouped by document URI.

        Raises
        ------
        ValueError
            If the symbol is protected or the new name conflicts.
        """
        if not owner or not name or not owner.can_rename(name):
            raise ValueError(
                'Rename requires an editable class, individual or property in hierarchical syntax',
            )
        if (
            not re.fullmatch(ID, new)
            or new in owner.symbols
            or new in SECTIONS
            or new in KEYS
        ):
            raise ValueError('Invalid or conflicting name')
        edits: dict[str, list[dict[str, Any]]] = {}
        for loc in self.occurrences(owner, name):
            edits.setdefault(loc['uri'], []).append(
                {'range': loc['range'], 'newText': new},
            )
        updated = dict(self.buffers)
        for uri, changes in edits.items():
            path = path_of(uri)
            d = self.doc(path)
            if protected(path) or d.table:
                raise ValueError('Cannot refactor managed or table sources')
            parse(d.text, path)
            lines = d.lines.copy()
            for change in sorted(
                changes,
                key=lambda e: (
                    e['range']['start']['line'],
                    e['range']['start']['character'],
                ),
                reverse=True,
            ):
                r = change['range']
                i, line, a = d.position(r['start'])
                b = offset(line, r['end']['character'])
                lines[i] = lines[i][:a] + new + lines[i][b:]
            updated[path] = '\n'.join(lines)
        with overlay(updated):
            for uri in edits:
                path = path_of(uri)
                parse(updated[path], path)
        return {'changes': edits}

    def target(
        self: Self,
        doc: Doc,
        pos: dict[str, int],
    ) -> tuple[Doc | None, str | None]:
        """
        Resolve a reference to its owner and declared name.

        Parameters
        ----------
        doc : Doc
            Source buffer and its symbol index.
        pos : dict
            Zero-based line and UTF-16 character position.

        Returns
        -------
        tuple
            Owning document and symbol, or two None values.
        """
        alias, name = doc.word(pos)
        i, line, col = doc.position(pos)
        if doc.sections[i] == 'vocabulary' and len(line) - len(line.lstrip()) > 2:
            return None, None
        if doc.sections[i] == 'provenance' and not line.strip().startswith(
            'statement:',
        ):
            return None, None
        if not alias and name in doc.imports:
            return doc, name
        path = doc.target(alias) if alias else doc.path
        if not path or not (path in self.buffers or path.is_file()):
            return None, None
        dest = self.doc(path)
        return (dest, name) if name in dest.symbols else (None, None)


# !SECTION
