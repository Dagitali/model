"""
:mod:`modellang_core.analogy.transfer` module.

Generate theorem overlays and recheck them using only the target theory.
"""

from __future__ import annotations

from pathlib import Path

from ..kernel import require
from .mapping import relative
from .verification import read_plan

# SECTION: FUNCTIONS


def transfer_analogy(
    plan: str | Path,
    output: str | Path | None = None,
) -> str:
    """
    Generate rechecked target theorems from a verified plan.

    Parameters
    ----------
    plan : str or Path
        Analogy plan file.
    output : str or Path, optional
        Intended destination used to compute relative imports.

    Returns
    -------
    str
        Generated source, ready for the caller to save.

    Raises
    ------
    ValueError
        If verification fails or the plan transfers no goals.
    """
    from ..language.validation import checked
    from ..logic.proofs.search import run_search

    report, target = read_plan(plan)
    require(
        report['status'] == 'VERIFIED',
        'transfer blocked. Inspect model analogy verify for details',
    )
    require(report['transfers'], 'no source theorems to transfer')
    name = (
        'Transferred'
        if report['target']['namespace'] != 'Transferred'
        else 'Translated'
    )
    base = Path(output or plan).resolve()
    lines = [
        f'ontology: {name}',
        'version: 1',
        '',
        'imports:',
        '  domain: ' + relative(target, base),
        'theorems:',
    ]
    lines.extend(f'  {r['name']}: {r['target_formula']}' for r in report['transfers'])
    text = '\n'.join(lines) + '\n'
    program = checked(text, base)
    expected = {f'{name}.{item['name']}' for item in report['transfers']}
    results = run_search(program)
    require(
        {row['name'] for row in results} == expected
        and all(row['status'] == 'PROVED' for row in results),
        'target-only recheck failed',
    )
    return text


# !SECTION
