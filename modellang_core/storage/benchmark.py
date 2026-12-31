"""
:mod:`modellang_core.storage.benchmark` module.

Repeatable file-backed benchmark with closure and query cross-checks.
"""

from __future__ import annotations

import platform
import sqlite3
from collections.abc import Callable
from pathlib import Path
from statistics import median
from tempfile import TemporaryDirectory
from time import perf_counter_ns
from typing import Any

from ..kernel import require
from .database import Database

# SECTION: FUNCTIONS


def chain(
    n: int,
) -> str:
    """
    Build a chain ontology for transitive closure timing.

    Parameters
    ----------
    n : int
        Number of items to process.

    Returns
    -------
    str
        Source containing the generated edge facts and rules.
    """
    edges = '\n'.join(f'  - N{i} edge N{i + 1}' for i in range(n - 1))
    return f"""ontology: Chain
version: 1
declarations: implicit
facts:
{edges}
rules:
  first: ?x edge ?y ⇒ ?x path ?y
  next: ?x path ?y ∧ ?y edge ?z ⇒ ?x path ?z
"""


def measure(
    nodes: int = 64,
    repeat: int = 5,
) -> dict[str, Any]:
    """
    Measure storage, inference, and query times across repeated runs.

    Parameters
    ----------
    nodes : int, optional
        Number of vertices in the generated chain.
    repeat : int, optional
        Number of benchmark repetitions.

    Returns
    -------
    dict
        Run settings, timing measurements, and validation counts.
    """
    require(
        3 <= nodes <= 300 and 1 <= repeat <= 30,
        'choose 3..300 nodes and 1..30 repetitions',
    )
    times: dict[str, list[float]] = {}

    def timed[T](
        label: str,
        fn: Callable[[], T],
    ) -> T:
        """
        Record elapsed time and pass through the operation's result.

        Parameters
        ----------
        label : str
            Name used to identify the statement in reports.
        fn : callable
            Operation to time without arguments.

        Returns
        -------
        object
            Value returned by the timed operation.
        """
        start = perf_counter_ns()
        value = fn()
        times.setdefault(label, []).append((perf_counter_ns() - start) / 1e6)
        return value

    small, large = chain(nodes - 1), chain(nodes)
    query = 'SELECT ?end FROM Chain WHERE N0 '
    with TemporaryDirectory() as tmp:
        for run in range(repeat):
            path = Path(tmp) / f'{run}.modeldb'
            with Database(path, create=True) as db:
                timed('initial_load', lambda: db.load(small))
                cold = path.with_suffix('.copy')
                db.backup(cold)
                delta = timed('append_one_edge', lambda: db.load(large))
                storage = db.storage('Chain')
                with Database(cold) as reopened:
                    fresh = timed('reopened_append', lambda: reopened.load(large))
                    require(
                        reopened.proof(fresh['id']) == db.proof(delta['id']),
                        'cache disagreement',
                    )
                rebuild = timed('forced_rebuild', lambda: db.load(large, rebuild=True))
                require(
                    set(db.proof(delta['id'])) == set(db.proof(rebuild['id'])),
                    'rebuild disagrees',
                )
                require(
                    delta['derived'] == nodes * (nodes - 1) // 2,
                    'incorrect closure size',
                )
                for _ in range(10):
                    stored = timed(
                        'indexed_lookup',
                        lambda: db.query(query + 'path ?end'),
                    )
                    recursive = timed(
                        'recursive_lookup',
                        lambda: db.query(query + 'edge+ ?end'),
                    )
                    require(
                        stored == recursive
                        and isinstance(stored['rows'], list)
                        and len(stored['rows']) == nodes - 1,
                        'reachability mismatch',
                    )
    return dict(
        python=platform.python_version(),
        sqlite=sqlite3.sqlite_version,
        system=platform.system(),
        nodes=nodes,
        repetitions=repeat,
        queries_per_run=10,
        storage=storage,
        derived=delta['derived'],
        incremental_processed=delta['processed'],
        rebuild_processed=rebuild['processed'],
        median_ms={k: round(median(v), 3) for k, v in times.items()},
    )


# !SECTION
