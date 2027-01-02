"""
:mod:`modellang_core.editor.document` module.

Index source buffers, locate declarations, and report proof diagnostics.
"""

from __future__ import annotations

import io
import re
from collections.abc import Generator
from contextlib import contextmanager, redirect_stdout
from pathlib import Path
from typing import Any, Self

from ..language.diagnostics import error, lint
from ..language.loading import BUFFERS
from ..language.repairs import report, revision
from ..language.source import document_level
from ..language.validation import Prepared, prepare
from ..lexical import ID
from ..ontology import STD
from ..ontology.standard_library import standard_terms
from ..runtime.execution import execute_prepared
from .positions import code, offset, protected, span

# SECTION: CONSTANTS


EDITABLE = {'classes', 'individuals', 'instances', 'attributes', 'relations'}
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


# !SECTION


# SECTION: FUNCTIONS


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


# !SECTION


# SECTION: CLASSES


class Doc:
    """Index a source buffer for navigation, diagnostics, and proof results."""

    # SECTION: Magic Methods (Object Lifecycle)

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

    # !SECTION

    # SECTION: Instance Methods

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
        cause: BaseException | None = None
        comparison = None
        try:
            prepared = prepare(self.text, self.path)
            comparison = getattr(prepared.program[1], 'schema', {}).get('analogy')
            findings = lint(self.text, self.path)
        except (ValueError, OSError, RecursionError) as exc:
            cause = exc
            findings = [error(exc, self.text, self.path)]
        result = []
        digest = revision(self.text) if findings else None
        for d in findings:
            i = max(0, min(d.line - 1, len(self.lines) - 1))
            col = d.column - 1
            msg = d.message
            data = {}
            end = len(self.lines[i].rstrip())
            if d.path == str(self.path):
                data = report(d, self.text, digest, cause)
                col = data['range']['start']['column'] - 1
                end = data['range']['end']['column'] - 1
            else:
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
                end = len(self.lines[i].rstrip())
            result.append(
                dict(
                    range=span(i, self.lines[i], col, end),
                    data=data,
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
            from ..distribution.packages import installed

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

    # !SECTION

    # SECTION: Protected Instance Methods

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
                execute_prepared(prepared, prove_only=True)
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
            and not getattr(prepared.program[1], 'schema', {}).get('formulas')
            and all(r['status'] == 'PROVED' for r in results)
        ):
            from ..presentation.explanations import explain
            from ..verification.certificates import certificate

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

    # !SECTION


# !SECTION
