"""
:mod:`modellang_core.language.repairs` module.

Describe reviewable edits without writing files or changing SDK errors.
"""

import re
from dataclasses import asdict
from difflib import get_close_matches
from hashlib import sha256
from pathlib import Path
from typing import Any

from ..lexical import ID, REF
from .diagnostics import Diagnostic, SourceError, error, lint
from .introspection import SECTIONS, normalize_connectives
from .records import ResolutionError
from .serialization import dump_ir
from .validation import prepare

# SECTION: CONSTANTS

EXPLANATIONS = {
    'E001': 'Inspect the reported source and validate it again. Never change a premise or goal to force a proof.',
    'E101': 'Check the section spelling against the grammar.',
    'E102': 'Check the declaration and its kind before replacing a name.',
    'E103': 'Choose the intended declaration and qualify the reference with its import alias.',
    'E104': 'Compare the argument count with the predicate signature.',
    'W001': 'Remove trailing spaces or tabs only if the resolved program stays identical.',
    'W002': 'Review the import. It can supply premises even without a direct reference.',
    'W003': 'Review the redundant self-inclusion.',
    'W004': 'Check the repeated fact and its attribution before removing it.',
}

# !SECTION


# SECTION: FUNCTIONS


def diagnose(
    source: str,
    path: Path | None,
) -> list[dict[str, Any]]:
    """
    Validate a document and return warnings or its first error.

    Parameters
    ----------
    source : str
        Original UTF-8 text.
    path : Path or None
        File used for import resolution.

    Returns
    -------
    list
        Structured findings tied to the actual source revision.
    """
    try:
        prepare(source, path)
    except (ValueError, OSError, RecursionError) as exc:
        origin = (
            exc.source
            if isinstance(exc, SourceError)
            and (not path or not exc.path or Path(exc.path).resolve() != path.resolve())
            else source
        )
        return [report(error(exc, source, path), origin, cause=exc)]
    digest = revision(source)
    return [report(item, source, digest) for item in lint(source, path)]


def format_key(
    line: str,
) -> str:
    """
    Normalize spacing around the first declaration colon only.

    Parameters
    ----------
    line : str
        One line without its newline.

    Returns
    -------
    str
        Declaration preserving indentation, body, and comments.
    """
    clean = re.sub(rf'^( *)({ID}) *: *(?=\S)', r'\1\2: ', line)
    return re.sub(rf'^( *)({ID}) +:$', r'\1\2:', clean)


def normalize_lines(
    lines: list[str],
    *,
    formatting: bool,
    operators: bool,
) -> str:
    """
    Prepare optional style changes for subsequent semantic validation.

    Parameters
    ----------
    lines : list of str
        Source lines including original terminators.
    formatting : bool
        Apply editor key spacing.
    operators : bool
        Normalize Boolean tokens in named single-line formulas.

    Returns
    -------
    str
        Candidate source with comments and line endings preserved.
    """
    result = []
    section = ''
    for line in lines:
        text = line.rstrip('\r\n')
        ending = line[len(text) :]
        if formatting:
            text = format_key(text.rstrip(' \t'))
        body, marker, comment = text.partition('#')
        if body.strip() and not body.startswith(' '):
            section = body.partition(':')[0].strip()
        elif operators and section in {'axioms', 'lemmas', 'theorems'}:
            key, colon, expression = body.partition(':')
            if colon and re.fullmatch(rf'  {ID} *', key):
                body = key + colon + normalize_connectives(expression)
        result.append(body + marker + comment + ending)
    return ''.join(result)


def report(
    issue: Diagnostic,
    source: str,
    digest: str | None = None,
    cause: BaseException | None = None,
) -> dict[str, Any]:
    """
    Extend one legacy diagnostic with a one-based half-open range.

    Parameters
    ----------
    issue : Diagnostic
        Existing source location and compatibility code.
    source : str
        Full document where the issue occurred.
    digest : str, optional
        Precomputed revision shared by findings in the same document.
    cause : BaseException, optional
        Original compiler error with scoped declarations.

    Returns
    -------
    dict
        Diagnostic with candidate replacements and review requirements.
    """
    reason = issue.code
    kind = 'source' if reason == 'E001' else 'declaration'
    raw = issue.source
    start = issue.column - 1
    token = raw[start:].rstrip()
    choices: list[str] = []
    policy = 'review'
    msg = issue.message
    if reason == 'W001':
        kind, token = 'end of line', raw[start:]
        if token and not token.strip(' \t'):
            choices, policy = [''], 'safe'
    elif match := re.search(rf'unknown section ({ID})', msg):
        reason, kind, token = 'E101', 'section', match[1]
        choices = get_close_matches(token, SECTIONS, cutoff=0.7)
    elif match := re.search(
        r"(?:ambiguous|unqualified) ([\w ]+) '([^']+)'; use (.+)",
        msg,
    ):
        reason, kind, token = 'E103', match[1], match[2]
        choices = [name for name in match[3].split(' or ') if re.fullmatch(REF, name)]
    elif match := re.search(rf'({REF}): expected ([\w ]+), found ', msg):
        reason, token, kind = 'E102', match[1], match[2]
        while cause is not None and not isinstance(cause, ResolutionError):
            cause = cause.__context__
        if cause is not None:
            choices = cause.candidates
            if choices and all(name.endswith('.' + token) for name in choices):
                reason = 'E103'
    elif match := re.search(rf'({REF}) expects (\d+) arguments?, got ', msg):
        reason, token, kind = 'E104', match[1], f'{match[2]} arguments'
    if reason in ('E101', 'E102', 'E103', 'E104'):
        positions = list(
            re.finditer(
                rf'(?<![\w.]){re.escape(token)}(?![\w.])',
                raw.partition('#')[0],
            ),
        )
        if len(positions) == 1:
            start = positions[0].start()
        elif not positions or not any(m.start() == start for m in positions):
            choices, token = [], ''
        elif len(positions) > 1:
            choices = []
    if len(choices) > 1:
        policy = 'choice'
    region = dict(
        start=dict(line=issue.line, column=start + 1),
        end=dict(line=issue.line, column=start + len(token) + 1),
    )
    return asdict(issue) | dict(
        reason_code=reason,
        severity='error' if reason.startswith('E') else 'warning',
        explanation=EXPLANATIONS[reason],
        range=region,
        expected_kind=kind,
        candidates=[dict(original=token, replacement=name) for name in choices],
        revision=digest or revision(source),
        review_policy=policy,
    )


def revision(
    source: str,
) -> str:
    """
    Identify the exact source text including line endings.

    Parameters
    ----------
    source : str
        Original document.

    Returns
    -------
    str
        Hexadecimal SHA-256 digest of its UTF-8 bytes.
    """
    return sha256(source.encode()).hexdigest()


def revised(
    source: str,
    path: Path | None,
    findings: list[dict[str, Any]],
    choice: str | None = None,
    *,
    formatting: bool = False,
    operators: bool = False,
) -> str:
    """
    Revalidate one reviewed replacement or normalize whitespace safely.

    Parameters
    ----------
    source : str
        Unmodified document.
    path : Path or None
        Origin for resolving imports.
    findings : list
        Diagnostics for this source.
    choice : str, optional
        Exact replacement selected by a reviewer.
    formatting : bool, optional
        Normalize key spacing.
    operators : bool, optional
        Normalize supported Boolean aliases.

    Returns
    -------
    str
        Validated replacement text with original line endings.

    Raises
    ------
    ValueError
        If the revision, location, choice, or resolved meaning is invalid.
    """
    if choice is not None and (operators or formatting):
        raise ValueError('review a single choice separately from normalization')
    digest = revision(source)
    lines = source.splitlines(keepends=True)
    for finding in findings:
        same_source = (
            finding['path'] == '<stdin>'
            if path is None
            else Path(finding['path']).resolve() == path.resolve()
        )
        if finding['revision'] != digest or not same_source:
            raise ValueError('stale revision or different source')
        if choice is None and finding['review_policy'] != 'safe':
            if finding['code'].startswith('E'):
                raise ValueError('explicit review and choice required')
            continue
        edits = finding['candidates']
        if choice is not None:
            if finding['review_policy'] == 'safe':
                raise ValueError('use --safe for normalization')
            edits = [e for e in edits if e['replacement'] == choice]
        if len(edits) != 1 or choice is not None and len(findings) != 1:
            raise ValueError('select exactly one suggested replacement')
        pos = finding['range']['start']
        row, col = pos['line'] - 1, pos['column'] - 1
        original = edits[0]['original']
        if (
            not 0 <= row < len(lines)
            or col < 0
            or not lines[row].startswith(original, col)
        ):
            raise ValueError('stale edit')
        if choice is None and (
            not original
            or lines[row][col + len(original) :].strip('\r\n')
            or finding['code'] != 'W001'
            or original.strip(' \t')
            or edits[0]['replacement']
        ):
            raise ValueError('unsafe edit')
        lines[row] = (
            lines[row][:col]
            + edits[0]['replacement']
            + lines[row][col + len(original) :]
        )
    if choice is not None and not findings:
        raise ValueError('no suggestion to apply')
    changed = (
        normalize_lines(lines, formatting=formatting, operators=operators)
        if formatting or operators
        else ''.join(lines)
    )
    if changed != source:
        after = prepare(changed, path)
        if choice is None and dump_ir(prepare(source, path).program) != dump_ir(
            after.program,
        ):
            raise ValueError('normalization changed resolved meaning')
    return changed


# !SECTION
