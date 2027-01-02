"""
:mod:`examples.enterprise.orders` module.

Check a fictional order policy using the local Python SDK.
"""

import json
from pathlib import Path

from modellang_core import v1

# SECTION: MAIN ENTRY POINT


if __name__ == '__main__':
    source = Path(__file__).with_suffix('.model').read_text(encoding='utf8')
    # The explanations repeat input facts. Only print these synthetic cases.
    results = [
        v1.infer(
            'prove',
            f'{order} is_a ReleaseCandidate',
            source=source,
            engine='logic',
        )
        for order in ('Alpha', 'Beta', 'Gamma')
    ]
    print(json.dumps(results, indent=2))


# !SECTION
