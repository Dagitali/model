"""
:mod:`tools.benchmark_audiences` module.

Score offline CLI tasks against an installed MODEL wheel.

Notes
-----
Read one answer per line. Never execute participant input as a shell command.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import platform
import shlex
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Any

# SECTION: CONSTANTS

SOURCE = """ontology: Tile
version: 1
propositions:
  - P
  - Q
axioms:
  observed: Q
  rule: P → Q
theorems:
  converse: P
"""
TEXT = {
    'help-text': 'Display the plain text guide to checking a file.',
    'validate-text': 'Validate tile.model without requiring its goals, in plain text.',
    'explain-text': 'Explain the invalid converse in tile.model in plain text.',
}
TASKS = {
    **TEXT,
    'validate': 'Check declarations and premises in tile.model as JSON without requiring proof of every goal.',
    'witness': 'Find a falsifying assignment for the converse in tile.model as JSON.',
    'limit': 'Request a JSON trace of tile.model limited to two truth-table rows.',
    'diagnose': 'Return lint diagnostics for broken.model as JSON.',
    'signature': 'Inspect the Boolean signature and aliases of implication as JSON.',
    'engines': 'List available reasoning engines and the default row limit as JSON.',
    'ambiguous': 'Ask for the unqualified standard definition of Square as JSON and expose ambiguity.',
    'resolve': 'Look up the standard geometry definition of Square by qualified name as JSON.',
}
COMMANDS = {
    'help-text': 'guide check',
    'validate-text': 'check tile.model',
    'explain-text': 'explain tile.model',
    'validate': 'check tile.model --json',
    'witness': 'counterexample tile.model --json',
    'limit': 'trace tile.model --max-rows 2 --json',
    'diagnose': 'lint broken.model --json',
    'signature': 'signature implication --json',
    'engines': 'capabilities --json',
    'ambiguous': 'show Square --json',
    'resolve': 'show StdGeometry.Square --json',
}
BROKEN = 'ontology: Tile\nversion: 1\nclasses\n  - Broken\n'
COMMON = ('validate', 'witness', 'limit', 'diagnose')

# !SECTION


# SECTION: FUNCTIONS


def accepted(
    task: str,
    code: int,
    data: Any,
) -> bool:
    """
    Require an independently specified semantic result for each task.

    Parameters
    ----------
    task : str
        Task identifier.
    code : int
        Observed process exit code.
    data : object
        Decoded output.

    Returns
    -------
    bool
        Whether both process status and evidence satisfy the task.
    """
    if code != (2 if task in ('diagnose', 'ambiguous') else 0):
        return False
    if task == 'validate-text':
        return isinstance(data, str) and 'Tile' in data and 'VALID' in data.splitlines()
    if task in TEXT:
        expected = {
            'help-text': ('usage: model check FILE', 'premises'),
            'explain-text': ('INVALID:', 'P = false, Q = true'),
        }
        return isinstance(data, str) and all(word in data for word in expected[task])
    if task == 'diagnose':
        return isinstance(data, list) and bool(data) and data[0].get('line') == 3
    if not isinstance(data, dict):
        return False
    if task == 'validate':
        return data.get('status') == 'VALID' and data.get('ontology') == 'Tile'
    if task == 'witness':
        return any(
            row.get('name') == 'Tile.converse'
            and row.get('status') == 'INVALID'
            and row.get('counterexample') == {'Tile.P': False, 'Tile.Q': True}
            for row in data.get('results', [])
        )
    if task == 'limit':
        return (
            data.get('status') == 'INCONCLUSIVE'
            and data.get('max_rows') == 2
            and 'results' not in data
        )
    if task == 'signature':
        return (
            data.get('inputs') == ['Boolean', 'Boolean']
            and data.get('output') == 'Boolean'
            and {'implies', '→', '->', '=>'} <= set(data.get('aliases', []))
        )
    if task == 'engines':
        return 'logic' in data.get('engines', []) and data.get('max_rows') == 1024
    if task == 'ambiguous':
        return data.get('status') == 'ERROR' and all(
            word in data.get('message', '')
            for word in ('ambiguous', 'StdGeometry.Square', 'StdAlgebra.square')
        )
    return (
        task == 'resolve'
        and data.get('symbol') == 'Square'
        and data.get('namespace') == 'StdGeometry'
    )


def attempt(
    task: str,
    answer: str,
    directory: Path,
) -> dict[str, object]:
    """
    Run only allowlisted queries in a fresh interpreter without a shell.

    Parameters
    ----------
    task : str
        Evaluation target.
    answer : str
        Participant's proposed command.
    directory : Path
        Isolated fixture directory.

    Returns
    -------
    dict
        Anonymous outcome and subprocess time, excluding participant time.
    """
    try:
        words = shlex.split(answer)
    except ValueError:
        words = []
    options = list(COMMANDS.values()) + [
        'trace tile.model --json',
        'trace tile.model --max-rows 2',
        'counterexample tile.model',
        'signature implies --json',
        'signature ⇒ --json',
        'signature → --json',
        'signature -> --json',
        'signature => --json',
    ]
    if words.count('--json') == 1:
        words.remove('--json')
        words.append('--json')
    if words not in [['model', *cmd.split()] for cmd in options]:
        return dict(success=False, outcome='outside protocol', process_ms=None)
    start = time.perf_counter()
    try:
        result = subprocess.run(
            [sys.executable, '-I', '-X', 'utf8', '-m', 'modellang_core', *words[1:]],
            cwd=directory,
            capture_output=True,
            encoding='utf8',
            timeout=15,
            stdin=subprocess.DEVNULL,
            check=False,
        )
    except subprocess.TimeoutExpired:
        return dict(success=False, outcome='timeout', process_ms=15000)
    elapsed = round((time.perf_counter() - start) * 1000, 2)
    try:
        data = result.stdout if task in TEXT else json.loads(result.stdout)
    except ValueError:
        data = None
    success = accepted(task, result.returncode, data)
    return dict(
        success=success,
        outcome='accepted' if success else 'unexpected result',
        process_ms=elapsed,
        exit_code=result.returncode,
        output_bytes=len(result.stdout.encode()),
    )


def main() -> None:
    """Run live or scripted trials and print one anonymous report."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--mode', choices=['human', 'agent', 'scripted'], required=True)
    parser.add_argument('--task', choices=TASKS)
    parser.add_argument(
        '--suite',
        choices=['common', 'discovery', 'text', 'all'],
        default='common',
    )
    parser.add_argument(
        '--condition',
        choices=['unaided', 'guided', 'prior-exposure'],
        default='unaided',
    )
    args = parser.parse_args()
    suites = {
        'common': COMMON,
        'text': tuple(TEXT),
        'discovery': tuple(t for t in TASKS if t not in COMMON and t not in TEXT),
        'all': tuple(TASKS),
    }
    tasks = [args.task] if args.task else suites[args.suite]
    rows: list[dict[str, Any]] = []
    if args.mode != 'scripted':
        print(
            'Enter one model command per line, or skip. Three attempts per task.',
            file=sys.stderr,
        )
    with tempfile.TemporaryDirectory() as tmp:
        directory = Path(tmp)
        (directory / 'tile.model').write_text(SOURCE, encoding='utf8')
        (directory / 'broken.model').write_text(BROKEN, encoding='utf8')
        version = subprocess.check_output(
            [sys.executable, '-I', '-X', 'utf8', '-m', 'modellang_core', '--version'],
            cwd=directory,
            text=True,
            timeout=15,
        ).strip()
        for task in tasks:
            attempts = []
            live = args.mode != 'scripted'
            if live:
                print(task, TASKS[task], file=sys.stderr, flush=True)
            start = time.perf_counter()
            for _ in range(3 if live else 1):
                if live:
                    answer = sys.stdin.readline()
                    if not answer or answer.strip().lower() == 'skip':
                        break
                else:
                    answer = 'model ' + COMMANDS[task]
                row = attempt(task, answer, directory)
                attempts.append(row)
                if live:
                    print(row['outcome'], file=sys.stderr, flush=True)
                if row['success']:
                    break
            rows.append(
                dict(
                    task=task,
                    attempts=attempts,
                    corrections=max(0, len(attempts) - 1),
                    success=bool(attempts and attempts[-1]['success']),
                    elapsed_ms=round((time.perf_counter() - start) * 1000, 2)
                    if live and sys.stdin.isatty()
                    else None,
                ),
            )
    print(
        json.dumps(
            dict(
                protocol='model-audiences/1',
                version=version,
                mode=args.mode,
                condition=args.condition if args.mode != 'scripted' else None,
                python=platform.python_version(),
                system=platform.system(),
                machine=platform.machine(),
                runner_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                tasks=rows,
                completed=sum(row['success'] for row in rows),
                first_try=sum(
                    bool(row['attempts'] and row['attempts'][0]['success'])
                    for row in rows
                ),
                assigned=len(rows),
            ),
            indent=2,
        ),
    )


# !SECTION


# SECTION: MAIN ENTRY POINT

if __name__ == '__main__':
    main()

# !SECTION
