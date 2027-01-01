"""
:mod:`modellang_core.presentation.analogy` module.

Display analogy mappings, obligations, and transfer decisions.
"""

from __future__ import annotations

from typing import Any

# SECTION: FUNCTIONS


def display_analogy(
    report: dict[str, Any],
) -> None:
    """
    Print the mapping and its verification results.

    Parameters
    ----------
    report : dict
        Verification or analysis results.
    """
    print(
        f'{report['mapping_status']} mapping '
        f'{report['source']['namespace']} → {report['target']['namespace']}',
    )
    for item in report['obligations']:
        print(f'  {item['status']} {item['kind']} {item['translated']}')
    for row in report['transfers']:
        print(f'{row['status']} {row['name']} {row['translated']}')
        if row['reasons']:
            print('  ' + ', '.join(row['reasons']))


# !SECTION
