"""
:mod:`modellang_core.language.diagnostics` module.

Report syntax errors and lint warnings in MODEL source.

Notes
-----
Positions use one-based Unicode columns in the original text.
"""

import re
from dataclasses import dataclass
from pathlib import Path

# SECTION: DATA CLASSES


@dataclass(frozen=True)
class Diagnostic:
    """
    A source line and its one-based Unicode diagnostic location.

    Attributes
    ----------
    path : str
        Source file or input label.
    line : int
        One-based source line number.
    column : int
        One-based Unicode column in the source line.
    code : str
        Stable diagnostic identifier.
    message : str
        Explanation of the diagnostic.
    source : str
        Original text of the source line.
    """

    path: str
    line: int
    column: int
    code: str
    message: str
    source: str

    # SECTION: Instance Methods

    def render(
        self: 'Diagnostic',
    ) -> str:
        """
        Format the location, message, and optional source caret.

        Returns
        -------
        str
            Diagnostic text with the original tab alignment.
        """
        head = f'{self.path}:{self.line}:{self.column}: {self.code} {self.message}'
        if not self.source:
            return head
        indent = ''.join(
            '\t' if c == '\t' else ' ' for c in self.source[: self.column - 1]
        )
        return head + '\n  ' + self.source + '\n  ' + indent + '^'

    # !SECTION


# !SECTION


# SECTION: ERRORS


class SourceError(ValueError):
    """A failure tied to the contents of an imported source file."""

    # SECTION: Magic Methods (Object Lifecycle)

    def __init__(
        self: 'SourceError',
        path: str | Path | None,
        source: str,
        message: str,
    ) -> None:
        """
        Record the original failure location.

        Parameters
        ----------
        source : str
            Original text before comment or whitespace removal.
        path : str or Path, optional
            Origin displayed in reports. None denotes standard input.
        message : str
            Explanation of the source failure.
        """
        self.path, self.source = path, source
        super().__init__(message)

    # !SECTION


# !SECTION


# SECTION: FUNCTIONS


def error(
    exc: Exception,
    source: str,
    path: str | Path | None,
) -> Diagnostic:
    """
    Locate an error using its line number or offending token.

    Parameters
    ----------
    exc : Exception
        Failure to report. SourceError overrides the caller location.
    source : str
        Original text before comment or whitespace removal.
    path : str or Path, optional
        Origin displayed in reports. None denotes standard input.

    Returns
    -------
    Diagnostic
        An E001 report with a best-effort column.
    """
    if isinstance(exc, SourceError):
        source, path = exc.source, exc.path
    msg = str(exc)
    lines = source.splitlines()
    match = re.search(r'\bline (\d+)\b', msg)
    number = int(match[1]) if match else 1
    token = None
    for pattern in (
        r'(?:free variable|unknown import alias|duplicate key|unknown section|'
        r'unknown scalar type|unexpected token) ([?\w.]+)',
        r'([\w.]+): expected (?:individual|class|predicate|math), found',
        r'invalid or reserved (?:individual|class|predicate|math) name ([\w.]+)',
        r'(?:unknown standard module|invalid cardinality|reversed cardinality) (\S+)',
        r"(?:(?:ambiguous|unqualified) (?:formula )?\w+|unknown \w+ \w+) '([^']+)'",
        r"invalid atom '([^']+)'",
        r'missing module (\S+)',
    ):
        hit = re.search(pattern, msg)
        if hit:
            token = hit[1]
            break
    if token and not match:
        number = next(
            (
                i
                for i, line in enumerate(lines, 1)
                if re.search(
                    r'(?<![\w.])' + re.escape(token) + r'(?![\w.])',
                    line.partition('#')[0],
                )
            ),
            number,
        )
    raw = lines[number - 1] if 1 <= number <= len(lines) else ''
    offset = raw.find(token) if token else -1
    if arity := re.search(r'([\w.]+) expects \d+ arguments?, got (\d+)', msg):
        # A formula may contain a valid call before the offending one.
        pattern = rf'(?<![\w.]){re.escape(arity[1])}\s*\(([^()]*)\)'
        for call in re.finditer(pattern, raw):
            count = call[1].count(',') + 1 if call[1].strip() else 0
            if count == int(arity[2]):
                offset = call.start()
                break
    if '\t' in raw and 'two spaces' in msg:
        offset = raw.index('\t')
    if offset < 0:
        offset = len(raw) - len(raw.lstrip())
    return Diagnostic(str(path or '<stdin>'), number, offset + 1, 'E001', msg, raw)


def lint(
    source: str,
    path: str | Path | None,
) -> list[Diagnostic]:
    """
    Find style warnings without modifying the ontology.

    Parameters
    ----------
    source : str
        Original text before comment or whitespace removal.
    path : str or Path, optional
        Origin displayed in reports. None denotes standard input.

    Returns
    -------
    list of Diagnostic
        Warnings in source order, including repeated facts.
    """
    lines = source.splitlines()
    clean = [s.partition('#')[0].rstrip() for s in lines]
    findings: list[Diagnostic] = []

    def report(
        i: int,
        col: int,
        code: str,
        message: str,
    ) -> None:
        """
        Append a warning with the original line.

        Parameters
        ----------
        i : int
            One-based line number.
        col : int
            One-based character position.
        code : str
            Stable warning identifier.
        message : str
            Explanation of the warning.
        """
        findings.append(
            Diagnostic(str(path or '<stdin>'), i, col, code, message, lines[i - 1]),
        )

    section = ''
    seen = set()
    for i, (raw, text) in enumerate(zip(lines, clean, strict=False), 1):
        if raw.rstrip() != raw:
            report(i, len(raw.rstrip()) + 1, 'W001', 'trailing whitespace')
        if not text:
            continue
        if not text.startswith(' '):
            section = text.partition(':')[0].strip()
        elif section == 'imports' and text.startswith('  '):
            alias = text.strip().partition(':')[0]
            if not any(
                j != i
                and re.search(r'(?<![\w.])' + re.escape(alias) + r'\.[a-zA-Z_]', line)
                for j, line in enumerate(clean, 1)
            ):
                report(
                    i,
                    3,
                    'W002',
                    f'alias {alias} is not referenced directly; '
                    'import may still supply facts or rules',
                )
        elif section == 'is_a':
            a, _, b = text.strip().partition(':')
            if a in [v.strip() for v in b.strip().strip('[]').split(',')]:
                report(i, 3, 'W003', f'redundant self-inclusion of {a}')
        elif section == 'facts' and text.strip().startswith('- '):
            fact = ' '.join(text.split())
            if fact in seen:
                report(i, 3, 'W004', 'repeated fact')
            seen.add(fact)
    return findings


# !SECTION
