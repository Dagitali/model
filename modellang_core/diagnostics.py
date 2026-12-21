"""Diagnostics use one-based Unicode columns in the original source."""

import re
from dataclasses import dataclass


@dataclass(frozen=True)
class Diagnostic:
    path: str
    line: int
    column: int
    code: str
    message: str
    source: str

    def render(self):
        head = f'{self.path}:{self.line}:{self.column}: {self.code} {self.message}'
        if not self.source:
            return head
        indent = ''.join(
            '\t' if c == '\t' else ' ' for c in self.source[: self.column - 1]
        )
        return head + '\n  ' + self.source + '\n  ' + indent + '^'


class SourceError(ValueError):
    def __init__(self, path, source, message):
        self.path, self.source = path, source
        super().__init__(message)


def error(exc, source, path):
    if isinstance(exc, SourceError):
        source, path = exc.source, exc.path
    msg = str(exc)
    lines = source.splitlines()
    match = re.search(r'\bline (\d+)\b', msg)
    number = int(match[1]) if match else 1
    token = None
    for pattern in (
        r'(?:free variable|unknown import alias|duplicate key|unknown section|unknown scalar type|unexpected token) ([?\w.]+)',
        r'([\w.]+): expected (?:individual|class|predicate|math), found',
        r'invalid or reserved (?:individual|class|predicate|math) name ([\w.]+)',
        r'(?:unknown standard module|invalid cardinality|reversed cardinality) (\S+)',
        r"(?:ambiguous \w+|unknown \w+ \w+) '([^']+)'",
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
    if '\t' in raw and 'two spaces' in msg:
        offset = raw.index('\t')
    if offset < 0:
        offset = len(raw) - len(raw.lstrip())
    return Diagnostic(str(path or '<stdin>'), number, offset + 1, 'E001', msg, raw)


def lint(source, path):
    lines = source.splitlines()
    clean = [s.partition('#')[0].rstrip() for s in lines]
    findings = []

    def report(i, col, code, message):
        findings.append(
            Diagnostic(str(path or '<stdin>'), i, col, code, message, lines[i - 1])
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
                    f'alias {alias} is not referenced directly; import may still supply facts or rules',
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
