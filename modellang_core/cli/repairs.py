"""
:mod:`modellang_core.cli.repairs` module.

Preview diagnostics and apply revision-checked edits to local source files.
"""

import argparse
import json
import os
import stat
import sys
from difflib import unified_diff
from pathlib import Path
from tempfile import NamedTemporaryFile
from typing import Any

from ..language.repairs import EXPLANATIONS, diagnose, revised, revision
from ..ontology import STD
from .arguments import parse_arguments

# SECTION: PROTECTED FUNCTIONS


def _diff(
    path: str,
    source: str,
    changed: str,
) -> str:
    """
    Keep removed and added lines separate even without a final newline.

    Parameters
    ----------
    path : str
        Display name.
    source : str
        Original source.
    changed : str
        Validated edits.

    Returns
    -------
    str
        Unified preview with missing newline markers.
    """
    diff = unified_diff(
        source.splitlines(True),
        changed.splitlines(True),
        fromfile=path,
        tofile=path,
    )
    return ''.join(
        line
        if line.endswith(('\n', '\r'))
        else line + '\n\\ No newline at end of file\n'
        for line in diff
    )


def _replace(
    path: Path,
    source: str,
    changed: str,
) -> None:
    """
    Commit a validated UTF-8 replacement after a final revision check.

    Parameters
    ----------
    path : Path
        Local source file.
    source : str
        Text read before preview.
    changed : str
        Validated replacement.

    Raises
    ------
    ValueError
        If the file is protected or stale.
    """
    resolved = path.resolve()
    if path.is_symlink() or resolved.is_relative_to(STD) or '.model' in resolved.parts:
        raise ValueError('protected source')
    with NamedTemporaryFile(dir=path.parent, delete_on_close=False) as file:
        file.write(changed.encode())
        file.close()
        temporary = Path(file.name)
        temporary.chmod(stat.S_IMODE(path.stat().st_mode))
        if path.is_symlink() or path.read_bytes() != source.encode():
            raise ValueError('stale revision')
        os.replace(temporary, path)


# !SECTION


# SECTION: FUNCTIONS


def command(
    argv: list[str],
) -> int:
    """
    Diagnose a source, explain a code, or preview and apply a repair.

    Parameters
    ----------
    argv : list
        Command name followed by options.

    Returns
    -------
    int
        Zero for success, one for warnings, or two for errors.

    Raises
    ------
    ValueError
        Invalid choices and stale sources are caught and reported as
        status two.
    """
    action = argv[0]
    parser = argparse.ArgumentParser(prog='model ' + action)
    parser.add_argument('file', metavar='CODE' if action == 'explain-error' else 'FILE')
    parser.add_argument('--json', action='store_true')
    if action == 'fix':
        parser.add_argument(
            '--dry-run',
            action='store_true',
            help='preview without writing',
        )
        parser.add_argument(
            '--format',
            action='store_true',
            help='include editor key spacing in normalization',
        )
        parser.add_argument(
            '--operators',
            action='store_true',
            help='include canonical Boolean operators in named formulas',
        )
        mode = parser.add_mutually_exclusive_group()
        mode.add_argument(
            '--safe',
            action='store_true',
            help='normalize trailing whitespace after checking meaning',
        )
        mode.add_argument(
            '--choice',
            help='select one suggested replacement by spelling',
        )
        parser.add_argument(
            '--revision',
            help='require the exact source SHA-256 from the preview',
        )
    args = parse_arguments(parser, argv[1:])
    if isinstance(args, int):
        return args
    try:
        if action == 'explain-error':
            if args.file not in EXPLANATIONS:
                raise ValueError('unknown diagnostic code')
            text = EXPLANATIONS[args.file]
            print(
                json.dumps(dict(code=args.file, explanation=text))
                if args.json
                else text,
            )
            return 0
        style = action == 'fix' and (args.format or args.operators)
        if style and args.choice is not None:
            raise ValueError('review --choice separately from normalization')
        path = None if args.file == '-' else Path(args.file)
        source = sys.stdin.read() if path is None else path.read_bytes().decode()
        digest = revision(source)
        if action == 'fix' and args.revision is not None and args.revision != digest:
            raise ValueError('stale revision')
        findings = diagnose(source, path)
        result: dict[str, Any] = dict(revision=digest, diagnostics=findings)
        status = (
            2
            if any(row['code'].startswith('E') for row in findings)
            else int(bool(findings))
        )
        if action == 'fix':
            preview = args.dry_run or not (args.safe or args.choice is not None)
            result.update(applied=False, diff='')
            choice = args.choice
            if (
                preview
                and not args.safe
                and not style
                and choice is None
                and status == 2
            ):
                edits = findings[0]['candidates']
                if len(edits) == 1 and findings[0]['revision'] == digest:
                    choice = edits[0]['replacement']
            if choice is not None or status != 2:
                if not preview and args.choice is not None and not args.revision:
                    raise ValueError('reviewed edits require --revision')
                changed = revised(
                    source,
                    path,
                    findings,
                    choice,
                    formatting=args.format,
                    operators=args.operators,
                )
                result['diff'] = _diff(args.file, source, changed)
                if not preview and changed != source:
                    if path is None:
                        raise ValueError('cannot write to stdin')
                    _replace(path, source, changed)
                    result.update(applied=True, new_revision=revision(changed))
                status = 0
            elif preview and not args.safe and not style:
                if not findings[0]['candidates']:
                    result['review'] = (
                        'No automatic edit. Review this diagnostic manually.'
                    )
                status = 0
            else:
                result['message'] = 'explicit review and choice required'
        if args.json:
            print(json.dumps(result, ensure_ascii=False))
        else:
            print('Revision', digest)
            for row in findings:
                pos = row['range']['start']
                print(
                    f'{row['path']}:{pos['line']}:{pos['column']} {row['reason_code']} {row['message']}',
                )
                print(' ', row['explanation'])
                for edit in row['candidates']:
                    print(
                        f'  {row['review_policy']} {edit['original']!r} → {edit['replacement']!r}',
                    )
            if result.get('review'):
                print(result['review'])
            if result.get('message'):
                print(result['message'], file=sys.stderr)
            if result.get('diff'):
                print(result['diff'], end='')
            if result.get('applied'):
                print('Applied', result['new_revision'])
        return status
    except (OSError, ValueError, RecursionError) as exc:
        if args.json:
            print(json.dumps(dict(status='ERROR', message=str(exc))))
        else:
            print(str(exc), file=sys.stderr)
        return 2


# !SECTION
