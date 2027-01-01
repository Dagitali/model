"""
:mod:`tools.core_boundaries` module.

Print a comparable import and export inventory for the core package.

Notes
-----
Run with `python -m tools.core_boundaries` in the development environment.
The scan reuses the architecture suite's import resolution rules.
Add --behavior to capture the client and proof comparison separately.
"""

import argparse
import ast
import json
import os
import subprocess
import sys
from collections import defaultdict
from types import ModuleType
from typing import Any

import modellang_core
from modellang_core import v1
from tests.meta.repository import ROOT
from tests.meta.repository.test_m_architecture import (
    Graph,
    dependency_paths,
    imports,
    loaders,
    resolve_loader,
    suite_path,
    targets,
    typing_sites,
)

# SECTION: FUNCTIONS


def behavior() -> None:
    """Print portable observations from the public execution entry points."""
    cases = json.loads((ROOT / 'spec/sdk-v1-cases.json').read_bytes())
    requests = [
        dict(version=1, id=str(index), method=case['method'], params=case['params'])
        for index, case in enumerate(cases, 1)
    ]
    source = ''.join(json.dumps(request) + '\n' for request in requests)
    transport = capture(['sdk'], source)
    replies = [json.loads(line) for line in transport.pop('stdout').splitlines()]
    profiles = 'examples/logic/profiles.model'
    rows = [
        capture(['prove', 'examples/negation.model']),
        capture(['prove', 'examples/logic/propositions.model']),
        capture(['explain', 'examples/logic/modus-tollens.model']),
        capture(['run', 'examples/legacy/unknown.model']),
        capture(['infer', 'prove', 'examples/negation.model', 'Tile is_a Circle']),
        capture(
            ['infer', 'select', 'examples/negation.model', '?x where ?x is_a Square'],
        ),
        capture(['infer', 'prove', '-', 'P', '--json'], 'broken\n'),
        capture(['check', '-'], 'ontology: Tiny\nversion: 1\nfacts:\n  - bad fact\n'),
    ]
    for goal in (
        'Sunny',
        'necessarily Sunny',
        'probability(Sunny) = 1',
        'degree(Sunny, 20) = 1',
        'probability(Sunny) = 1 → Sunny',
    ):
        rows.append(capture(['infer', 'prove', profiles, goal, '--json']))
    proofs = []
    for name in ('squares', 'deductions'):
        stem = f'examples/proofs/{name}'
        path = stem + '.modelproof'
        record = json.loads((ROOT / path).read_bytes())
        proofs.append(
            {
                'format': record['format'],
                'sha256': record['sha256'],
                'standalone': capture(
                    ['-IS', 'modellang_core/kernel.py', path],
                    standalone=True,
                ),
                'source': capture(['verify', path, '--against', stem + '.model']),
            },
        )
    snapshot = {
        'sdk': {**transport, 'requests': requests, 'responses': replies},
        'cli': rows,
        'proofs': proofs,
    }
    print(json.dumps(snapshot, indent=2, ensure_ascii=False, sort_keys=True))


def capture(
    args: list[str],
    source: str = '',
    *,
    standalone: bool = False,
) -> dict[str, Any]:
    """
    Run an isolated command and retain both streams, including failures.

    Parameters
    ----------
    args : list of str
        CLI arguments or interpreter arguments for standalone replay.
    source : str, optional
        Standard input in UTF-8.
    standalone : bool, optional
        Invoke the kernel without importing the installed package.

    Returns
    -------
    dict
        Arguments, exit status, and output with checkout paths removed.
    """
    prefix = [] if standalone else ['-m', 'modellang_core']
    result = subprocess.run(
        [sys.executable, *prefix, *args],
        cwd=ROOT,
        input=source,
        capture_output=True,
        encoding='utf8',
        env={**os.environ, 'PYTHONIOENCODING': 'utf-8'},
    )
    # JSON Lines escapes backslashes and non-ASCII characters in paths.
    root = str(ROOT)
    encoded = json.dumps(root)[1:-1]
    output = result.stdout.replace(encoded, '<ROOT>').replace(root, '<ROOT>')
    return {
        'args': args,
        'exit': result.returncode,
        'stdout': output,
        'stderr': result.stderr.replace(root, '<ROOT>'),
        **({'stdin': source} if source and args != ['sdk'] else {}),
    }


def components(
    graph: Graph,
) -> list[list[str]]:
    """
    Find mutually reachable groups, including explicit self-imports.

    Parameters
    ----------
    graph : Graph
        Internal dependencies keyed by importing module.

    Returns
    -------
    list of lists
        Sorted cyclic components in lexical order.
    """
    reachable = {
        name: {path[-1] for path in dependency_paths(graph, [name])} for name in graph
    }
    groups = []
    remaining = set(graph)
    while remaining:
        name = min(remaining)
        group = {target for target in reachable[name] if name in reachable[target]}
        remaining -= group
        if len(group) > 1 or name in graph[name]:
            groups.append(sorted(group))
    return groups


def inventory() -> None:
    """Print internal dependencies, cycle groups, and public bindings."""
    files = {}
    for path in sorted((ROOT / 'modellang_core').rglob('*.py')):
        relative = path.relative_to(ROOT)
        module = (
            relative.parent if path.name == '__init__.py' else relative.with_suffix('')
        )
        files['.'.join(module.parts)] = path
    names = set(files)
    packages = {name for name, path in files.items() if path.name == '__init__.py'}
    eager: Graph = {name: set() for name in files}
    runtime: Graph = {name: set() for name in files}
    dynamic: dict[str, str] = {}
    print('## Import Inventory\n')
    print(
        '| Module | Eager | Deferred | Dynamic | Type checking | Unit | Integration |',
    )
    print('| --- | --- | --- | --- | --- | --- | --- |')
    for name, path in sorted(files.items()):
        package = name if name in packages else name.rpartition('.')[0]
        tree = ast.parse(path.read_bytes())
        typing = typing_sites(tree)
        edges: Graph = defaultdict(set)
        for site, immediate in imports(tree, loaders(tree)):
            kind = 'typing' if site in typing else 'eager' if immediate else 'deferred'
            found = targets(site, package, names)
            if isinstance(site, ast.Call):
                if '<dynamic import>' in found:
                    resolved = resolve_loader(site, tree, package)
                    dynamic.update(resolved)
                    found = set(resolved.values())
                if kind != 'typing':
                    kind = 'dynamic'
            edges[kind].update(found & names)
            if kind == 'typing':
                continue
            for target in found & names:
                dependencies = {target} | {
                    parent
                    for parent in packages
                    if target.startswith(parent + '.')
                    and name != parent
                    and not name.startswith(parent + '.')
                }
                runtime[name].update(dependencies)
                if immediate:
                    eager[name].update(dependencies)
        columns = [labels(edges[k]) for k in ('eager', 'deferred', 'dynamic', 'typing')]
        relative = path.relative_to(ROOT / 'modellang_core')
        for folder, prefix in [('unit', 'u'), ('integration', 'i')]:
            suite = suite_path(relative, prefix)
            exists = (ROOT / 'tests' / folder / suite).is_file()
            columns.append(f'`{suite.as_posix()}`' if exists else '—')
        print('|', labels([name]), '|', ' | '.join(columns), '|')
    print('\n## Dynamic Targets\n')
    print('| Selector | Resolved module |')
    print('| --- | --- |')
    for selector, target in sorted(dynamic.items()):
        print(f'| `{selector}` | `{target}` |')
    print('\n## Cycle Inventory')
    for label, graph in [('Initialization', eager), ('Runtime', runtime)]:
        groups = components(graph)
        pairs = {(a, b) for a in graph for b in graph[a] if a < b and a in graph[b]}
        print(
            f'\n**{label}** has {len(groups)} cyclic components and {len(pairs)} reciprocal pairs.',
        )
        for group in groups:
            print(f'\n- {len(group)} modules — {labels(group)}')
        if pairs:
            print()
            for a, b in sorted(pairs):
                print(f'- {labels([a])} ↔ {labels([b])}')
    print('\n## Public Bindings')
    for interface in (modellang_core, v1):
        print_exports(interface)


def labels(
    names: list[str] | set[str],
) -> str:
    """
    Format package-relative module names.

    Parameters
    ----------
    names : list or set
        Fully qualified import names.

    Returns
    -------
    str
        Markdown cell with sorted names.
    """
    return (
        ', '.join(f'`{n.removeprefix('modellang_core.')}`' for n in sorted(names))
        or '—'
    )


def print_exports(
    module: ModuleType,
) -> None:
    """
    Inspect public objects including lazy exports.

    Parameters
    ----------
    module : ModuleType
        Public Python interface to inspect.
    """
    print(f'\n**`{module.__name__}`** exports {len(module.__all__)} names.\n')
    print('| Export | Defining object or value |')
    print('| --- | --- |')
    for name in sorted(module.__all__):
        obj = getattr(module, name)
        origin = f'{obj.__module__}.{obj.__qualname__}' if callable(obj) else repr(obj)
        print(f'| `{name}` | `{origin}` |')


# !SECTION


# SECTION: MAIN ENTRY POINT


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        '--behavior',
        action='store_true',
        help='Capture SDK, CLI, and proof results as JSON.',
    )
    if parser.parse_args().behavior:
        behavior()
    else:
        inventory()


# !SECTION
