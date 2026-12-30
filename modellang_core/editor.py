"""
:mod:`modellang_core.editor` module.

Position-aware MODEL source index shared by language server requests.
"""

from __future__ import annotations

import io
import os
import re
from collections.abc import Generator, Iterator
from contextlib import contextmanager, redirect_stdout
from pathlib import Path
from typing import Any, Self
from urllib.parse import urlsplit
from urllib.request import url2pathname

from .diagnostics import error, lint
from .execution import report
from .lexical import ID
from .module_loading import BUFFERS
from .ontology import STD
from .ontology.standard_library import standard_terms
from .ontology.vocabulary import dictionary_terms, validate_dictionary
from .syntax import document_level, parse
from .validation import Prepared, prepare

# SECTION: CONSTANTS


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
TYPES = {
    'classes': 5,
    'individuals': 13,
    'propositions': 17,
    'predicates': 12,
    'instances': 13,
    'attributes': 7,
    'relations': 7,
    'rules': 12,
    'theorems': 12,
    'lemmas': 12,
    'axioms': 12,
    'functions': 12,
    'imports': 2,
    'definitions': 5,
    'numbers': 14,
    'sets': 18,
    'symbols': 13,
    'tuples': 18,
    'binary_relations': 12,
}
EDITABLE = {'classes', 'individuals', 'instances', 'attributes', 'relations'}


# !SECTION


# SECTION: FUNCTIONS


def code(
    line: str,
) -> str:
    """
    Mask comments and URI literals while preserving offsets.

    Parameters
    ----------
    line : str
        Input line to interpret.

    Returns
    -------
    str
        Line with non-code regions replaced by spaces.
    """
    return re.sub(r'<[^<>\s]+>|#.*', lambda m: ' ' * len(m[0]), line).rstrip()


def offset(
    line: str,
    units: int,
) -> int:
    """
    Convert a UTF-16 column to a Python string index.

    Parameters
    ----------
    line : str
        Input line to interpret.
    units : int
        Position measured in UTF-16 code units.

    Returns
    -------
    int
        Character offset in the original line.
    """
    return len(line.encode('utf-16-le')[: 2 * units].decode('utf-16-le', 'ignore'))


@contextmanager
def overlay(
    sources: dict[Path, str],
) -> Generator[None]:
    """
    Apply unsaved source buffers for the duration of a request.

    Parameters
    ----------
    sources : dict
        In-memory text indexed by source path.

    Yields
    ------
    None
        Control while the temporary buffers are visible.
    """
    token = BUFFERS.set(sources)
    try:
        yield
    finally:
        BUFFERS.reset(token)


def path_of(
    uri: str,
) -> Path:
    """
    Decode a local file URI to an absolute path.

    Parameters
    ----------
    uri : str
        File URI supplied by the language client.

    Returns
    -------
    Path
        Absolute filesystem path.

    Raises
    ------
    ValueError
        If the URI does not identify a local file.
    """
    u = urlsplit(uri)
    if u.scheme != 'file' or u.netloc not in ('', 'localhost'):
        raise ValueError('expected local file URI')
    return Path(url2pathname(u.path)).resolve()


def point(
    n: int,
    s: str,
) -> dict[str, int]:
    """
    Count UTF-16 code units up to a source position.

    Parameters
    ----------
    n : int
        Zero-based line number.
    s : str
        Source prefix ending at the cursor.

    Returns
    -------
    dict
        Protocol line and character coordinates.
    """
    return {'line': n, 'character': len(s.encode('utf-16-le')) // 2}


def protected(
    p: Path,
) -> bool:
    """
    Identify standard library and installed package files.

    Parameters
    ----------
    p : Path
        File being considered for editing.

    Returns
    -------
    bool
        Whether editing the file is prohibited.
    """
    return p.is_relative_to(STD) or '.model' in p.parts


def span(
    n: int,
    line: str,
    a: int,
    b: int,
) -> dict[str, dict[str, int]]:
    """
    Convert a source span to a language server range.

    Parameters
    ----------
    n : int
        Zero-based line number.
    line : str
        Input line to interpret.
    a : int
        Starting character offset.
    b : int
        Exclusive end offset.

    Returns
    -------
    dict
        Start and end positions in UTF-16 units.
    """
    return {'start': point(n, line[:a]), 'end': point(n, line[:b])}


# !SECTION


# SECTION: CLASSES


class Doc:
    """Index a source buffer for navigation, diagnostics, and proof results."""

    def __init__(
        self: Self,
        path: Path,
        text: str,
        uri: str | None = None,
    ) -> None:
        """
        Index the current contents of a source document.

        Parameters
        ----------
        path : Path
            Location of the source or artifact.
        text : str
            Source text to interpret.
        uri : str, optional
            Original client URI for an open document.
        """
        self.uri = uri
        self.path, self.text = path, text
        self.lines = text.split('\n')
        self.symbols: dict[str, tuple[str, int, int, int]] = {}
        self.imports = {}
        self.sections = []
        self.tokens = []
        self.goals: list[tuple[int, str | None]] = []
        self.table = False
        section = ''
        self.level = document_level(text)
        semantic = self.level >= 17
        field = ''
        for i, line in enumerate(self.lines):
            s = code(line)
            depth = len(s) - len(s.lstrip())
            if s and not depth:
                section = re.split(r'[:\[\{ ]', s)[0]
                if semantic:
                    section = {'prove': 'proofs', 'instance_of': 'instances'}.get(
                        section,
                        section,
                    )
                self.table |= '[' in s.split(':')[0] or '{' in s.split(':')[0]
            self.sections.append(section)
            if not s or not depth:
                continue
            m = re.match(rf'\s*(?:- )?({ID})\b', s)
            if (
                section in ('proofs', 'laws')
                and depth in (2, 4)
                and (depth == 2 or s.strip().startswith('- '))
                and not s.endswith(':')
            ):
                self.goals.append((i, None))
            if section == 'induction' and depth == 2 and m:
                self.goals.append((i, m[1]))
            if semantic and section == 'classes' and depth == 4:
                field = s.strip().partition(':')[0]
            if (
                semantic
                and section == 'classes'
                and m
                and depth == 6
                and field in ('has', 'where')
            ):
                self.symbols.setdefault(m[1], ('attributes', i, m.start(1), m.end(1)))
            elif m and (
                section == 'classes'
                and not (
                    semantic
                    and depth == 4
                    and field
                    in {
                        'is',
                        'has',
                        'where',
                        'iff',
                        'implies',
                        'disjoint_with',
                        'equivalent_to',
                    }
                )
                or depth == 2
                and section in TYPES
            ):
                name = m[1]
                if section in ('theorems', 'lemmas'):
                    self.goals.append((i, name))
                if section == 'imports':
                    self.imports[name] = s.partition(':')[2].strip()
                if not (section == 'instances' and '[' in s):
                    self.symbols.setdefault(name, (section, i, m.start(1), m.end(1)))
            if section == 'imports' or section == 'vocabulary' and depth > 2:
                continue
            if section == 'provenance' and not s.strip().startswith('statement:'):
                continue
            for t in re.finditer(rf'(?<![?\w.])(?:({ID})\.)?({ID})\b', s):
                if section in (
                    'attributes',
                    'relations',
                    'predicates',
                    'functions',
                    'binary_relations',
                    'rules',
                    'theorems',
                    'lemmas',
                    'axioms',
                    'queries',
                    'strategies',
                    'definitions',
                    'sets',
                    'numbers',
                    'uncertain',
                    'evaluate',
                    'symbols',
                    'tuples',
                    'algebra',
                ) and s[t.end() :].startswith(':'):
                    continue
                self.tokens.append((t[1], t[2], i, t.start(2), t.end(2)))

        if path.parent == STD:
            try:
                terms = standard_terms(path, text)
            except ValueError:
                return  # Keep the partial symbol index for incomplete buffers.
            for term in terms:
                if term.section == 'facts':
                    row = term.line - 1
                    start = self.lines[row].index(term.symbol)
                    self.symbols[term.symbol] = (
                        'individuals',
                        row,
                        start,
                        start + len(term.symbol),
                    )

    def can_rename(
        self: Self,
        name: str,
    ) -> bool:
        """
        Check whether a declared symbol permits workspace renaming.

        Parameters
        ----------
        name : str
            Local declaration name.

        Returns
        -------
        bool
            Whether the declaration is editable in this source.
        """
        return (
            not self.table
            and self.symbols[name][0] in EDITABLE
            and not protected(self.path)
        )

    def declaration(
        self: Self,
        name: str,
    ) -> dict[str, Any]:
        """
        Locate the declaration of a local symbol.

        Parameters
        ----------
        name : str
            Identifier to look up or declare.

        Returns
        -------
        dict
            Location of the named declaration.
        """
        return self.loc(*self.symbols[name][1:])

    def diagnostics(self: Self) -> list[dict[str, Any]]:
        """
        Collect diagnostics for this document.

        Returns
        -------
        list
            Diagnostics for the current document contents.
        """
        prepared = None
        comparison = None
        try:
            prepared = prepare(self.text, self.path)
            comparison = getattr(prepared.program[1], 'schema', {}).get('analogy')
            findings = lint(self.text, self.path)
        except (ValueError, OSError, RecursionError) as exc:
            findings = [error(exc, self.text, self.path)]
        result = []
        for d in findings:
            i = max(0, min(d.line - 1, len(self.lines) - 1))
            col = d.column - 1
            msg = d.message
            if d.path != str(self.path):
                msg = f'{d.path}:{d.line}: {msg}'
                i = next(
                    (
                        self.symbols[a][1]
                        for a in self.imports
                        if str(self.target(a)) == d.path
                    ),
                    0,
                )
                col = 0
            result.append(
                dict(
                    range=span(i, self.lines[i], col, len(self.lines[i].rstrip())),
                    severity=1 if d.code.startswith('E') else 2,
                    source='MODEL',
                    code=d.code,
                    message=msg,
                ),
            )
        if prepared is not None and not any(item['severity'] == 1 for item in result):
            if comparison and comparison['status'] == 'BLOCKED':
                line = (
                    self.sections.index('analogy') if 'analogy' in self.sections else 0
                )
                blocked = [
                    t['name']
                    for t in comparison['transfers']
                    if t['status'] == 'BLOCKED'
                ]
                result.append(
                    dict(
                        range=span(line, self.lines[line], 0, len(self.lines[line])),
                        severity=2,
                        source='MODEL',
                        code='proof-blocked',
                        message='BLOCKED · '
                        + (', '.join(blocked) or 'unverified mapping'),
                    ),
                )
            for proof in self._proofs(prepared):
                status = proof['status']
                if status == 'PROVED':
                    continue
                i = proof['line']
                result.append(
                    dict(
                        range=span(i, self.lines[i], 0, len(self.lines[i].rstrip())),
                        severity=1 if status in ('DISPROVED', 'REFUTED') else 2,
                        source='MODEL',
                        code='proof-' + status.lower(),
                        message=status + ' · ' + proof['goal'],
                    ),
                )
        return result

    def loc(
        self: Self,
        i: int,
        a: int,
        b: int,
    ) -> dict[str, Any]:
        """
        Build a location for a span in this document.

        Parameters
        ----------
        i : int
            Zero-based index in the current sequence.
        a : int
            Starting character offset.
        b : int
            Exclusive end offset.

        Returns
        -------
        dict
            Document URI and source range.
        """
        return dict(
            uri=self.uri or self.path.as_uri(),
            range=span(i, self.lines[i], a, b),
        )

    def position(
        self: Self,
        pos: dict[str, int],
    ) -> tuple[int, str, int]:
        """
        Resolve a protocol position to its line and offset.

        Parameters
        ----------
        pos : dict
            Zero-based line and UTF-16 character position.

        Returns
        -------
        tuple
            Line index, text, and character offset.
        """
        i = pos['line']
        line = self.lines[i]
        return i, line, offset(line, pos['character'])

    def proofs(self: Self) -> list[dict[str, Any]]:
        """
        Order proof results by source location.

        Returns
        -------
        list
            Proof summaries ordered by source line.
        """
        if not self.goals:
            return []
        try:
            prepared = prepare(self.text, self.path)
        except (ValueError, OSError, RecursionError):
            return []
        return self._proofs(prepared)

    def target(
        self: Self,
        alias: str,
    ) -> Path | None:
        """
        Locate the file associated with an import.

        Parameters
        ----------
        alias : str
            Import prefix used to qualify names.

        Returns
        -------
        Path or None
            Resolved path, or None for an unknown alias.
        """
        rel = self.imports.get(alias, '')
        if not rel:
            return None
        if rel.endswith('.model'):
            dest = (self.path.parent / rel).resolve()
            if dest.is_relative_to(self.path.parent):
                return dest
        elif re.fullmatch(r'std\.[a-z_]+', rel):
            return STD / (rel[4:] + '.model')
        elif rel.startswith('pkg.'):
            from .distribution.packages import installed

            try:
                return installed(self.path.parent.parent).resolve(self.path, rel[4:])
            except (OSError, ValueError):
                pass
        return None

    def word(
        self: Self,
        pos: dict[str, int],
    ) -> tuple[str | None, str | None]:
        """
        Identify the import alias and word at the cursor.

        Parameters
        ----------
        pos : dict
            Zero-based line and UTF-16 character position.

        Returns
        -------
        tuple
            Alias and identifier, with None for absent parts.
        """
        i, line, col = self.position(pos)
        for m in re.finditer(ID, code(line)):
            if m.start() <= col <= m.end():
                if m.start() and line[m.start() - 1] == '?':
                    return None, None
                prev = re.search(rf'({ID})\.$', line[: m.start()])
                return prev[1] if prev else None, m[0]
        return None, None

    def _proofs(
        self: Self,
        prepared: Prepared,
    ) -> list[dict[str, Any]]:
        """
        Match the shared execution report to goals in this buffer.

        Parameters
        ----------
        prepared : Prepared
            Program validated against the current editor overlay.

        Returns
        -------
        list
            Located verdicts and supporting details.
        """
        if not self.goals:
            return []
        buf = io.StringIO()
        try:
            with redirect_stdout(buf):
                report(prepared, prove_only=True)
        except (ValueError, OSError, RecursionError):
            return []
        results: list[dict[str, Any]] = []
        pending = self.goals.copy()
        current = []
        for line in buf.getvalue().splitlines()[1:]:
            if line.startswith(('First-order logic |', 'Logic |')):
                continue
            current.append(line)
            match = re.match(
                r'^(PROVED|DISPROVED|UNKNOWN|REFUTED|UNPROVED|INCONCLUSIVE) (.+)',
                line,
            )
            if match:
                target = (
                    match[2].split()[0]
                    if ' induction]' in match[2]
                    else match[2].split()[-1].split('.')[-1]
                )
                if not pending:
                    continue
                # Prefer a matching name, then an unnamed goal, then source order.
                item = next((goal for goal in pending if goal[1] == target), None)
                if item is None:
                    item = next(
                        (goal for goal in pending if goal[1] is None),
                        pending[0],
                    )
                pending.remove(item)
                results.append(
                    dict(
                        line=item[0],
                        status=match[1],
                        goal=match[2],
                        detail='\n'.join(current),
                    ),
                )
                current = []
            elif results and line.startswith('  ') and len(current) == 1:
                results[-1]['detail'] += '\n' + line
                current = []
        # When possible, give the learner a checked step-by-step trace as well.
        if (
            results
            and hasattr(prepared.program[1], 'module')
            and all(r['status'] == 'PROVED' for r in results)
        ):
            from .certificates import certificate
            from .presentation import explain

            try:
                data = certificate(prepared.program)['payload']
                if len(data['claims']) == len(results):
                    for row, claim in zip(results, data['claims'], strict=False):
                        row['detail'] += '\n\n' + explain(
                            {**data, 'claims': [claim]},
                            'beginner',
                            False,
                        )
            except ValueError:
                pass  # Formula goals have the native solver trace instead.
        return sorted(results, key=lambda x: x['line'])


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
                from .distribution.packages import installed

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
                    from .concepts import KEYS as CLASS_FIELDS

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
                    from .math.probability import FUNCTIONS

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
