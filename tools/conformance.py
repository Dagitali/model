"""
:mod:`tools.conformance` module.

Run portable contract cases against the installed MODEL implementation.
"""

from __future__ import annotations

import contextlib
import io
import json
import re
from collections import Counter
from collections.abc import Callable, Mapping
from pathlib import Path
from typing import Any

from modellang_core import v1
from modellang_core.cli import main

# SECTION: CONSTANTS


ROOT = Path(__file__).resolve().parents[1]


# !SECTION


# SECTION: FUNCTIONS


def grammar(
    text: str,
) -> int:
    """
    Check EBNF references and count the reachable productions.

    Parameters
    ----------
    text : str
        Source text to interpret.

    Returns
    -------
    int
        Number of grammar productions.

    Raises
    ------
    ValueError
        If a production is invalid, missing, or unreachable.
    """
    clean = re.sub(r'\(\*.*?\*\)|"[^"]*"|\?[^?]*\?', ' ', text, flags=re.S)
    graph = {}
    rules = clean.split(';')
    if rules.pop().strip():
        raise ValueError('missing production terminator')
    for rule in rules:
        lhs, sep, rhs = rule.partition('=')
        name = lhs.strip()
        if not sep or '=' in rhs or not name.isidentifier() or name in graph:
            raise ValueError('invalid or duplicate production ' + name)
        stack = []
        for token in re.findall(r'[\[\]{}()]', rhs):
            if token in '([{':
                stack.append(token)
            elif not stack or stack.pop() != {')': '(', ']': '[', '}': '{'}[token]:
                raise ValueError('unbalanced production ' + name)
        if stack:
            raise ValueError('unbalanced production ' + name)
        graph[name] = set(re.findall(r'\w+', rhs))
    reached = set()
    todo = ['source']
    while todo:
        name = todo.pop()
        if name not in graph:
            raise ValueError('undefined production ' + name)
        if name not in reached:
            reached.add(name)
            todo.extend(graph[name] - reached)
    if reached != graph.keys():
        raise ValueError(
            'unreachable productions ' + str(sorted(graph.keys() - reached)),
        )
    return len(graph)


def run_case(
    case: dict[str, Any],
) -> None:
    """
    Check one portable case against its expected result or error.

    Parameters
    ----------
    case : dict
        Contract input with its expected outcome.

    Raises
    ------
    AssertionError
        If the actual outcome differs from the contract.
    """
    params = dict(case['params'])
    if 'file' in params:
        params['file'] = ROOT / params['file']
    try:
        operations: dict[str, Callable[..., Mapping[str, object]]] = {
            'check': v1.check,
            'infer': v1.infer,
            'ask': v1.ask,
            'select': v1.select,
        }
        result = operations[case['method']](**params)
    except v1.SDKError as exc:
        if (
            exc.code != case.get('error')
            or case.get('contains', '').lower() not in str(exc).lower()
        ):
            raise AssertionError(f'{case.get('name')}: {exc.code} {exc}') from exc
    else:
        want = case.get('expected')
        if not want or any(k not in result or result[k] != v for k, v in want.items()):
            raise AssertionError(
                f'{case.get('name')}: expected {want or case.get('error')}, got {result}',
            )


def run() -> dict[str, int | dict[str, int]]:
    """
    Run the compatibility, grammar, and SDK checks and summarize outcomes.

    Returns
    -------
    dict
        Counts and outcomes for the checked cases.

    Raises
    ------
    AssertionError
        If a compatibility result differs from the reference data.
    """
    spec = ROOT / 'spec'
    summary: dict[str, int | dict[str, int]] = {
        'productions': grammar((spec / 'model.ebnf').read_text(encoding='utf8')),
    }
    for suite in ('conformance', 'sdk-v1-cases'):
        cases = json.loads((spec / (suite + '.json')).read_text(encoding='utf8'))
        for case in cases:
            run_case(case)
        summary[suite] = len(cases)
    baseline = json.loads(
        (spec / 'compatibility-baseline.json').read_text(encoding='utf8'),
    )
    verdicts: Counter[str] = Counter()
    for file, expected in baseline.items():
        if v1.check(file=ROOT / file) != expected['check']:
            raise AssertionError('changed validation summary for ' + file)
        output = io.StringIO()
        diagnostics = io.StringIO()
        with (
            contextlib.redirect_stdout(output),
            contextlib.redirect_stderr(diagnostics),
        ):
            status = main(['prove', str(ROOT / file)])
        observed = Counter(
            re.findall(
                r'^(PROVED|DISPROVED|REFUTED|UNKNOWN|INCONCLUSIVE|VERIFIED)\b',
                output.getvalue(),
                re.M,
            ),
        )
        if status != expected['exit'] or observed != expected['verdicts']:
            raise AssertionError(
                f'{file}: {status}, {observed}, {diagnostics.getvalue()}',
            )
        verdicts.update(observed)
    summary['verdicts'] = dict(verdicts)
    summary['compatibility'] = len(baseline)
    return summary


# !SECTION


# SECTION: MAIN ENTRY POINT


if __name__ == '__main__':
    print(json.dumps(run(), sort_keys=True))


# !SECTION
