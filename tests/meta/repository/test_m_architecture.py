"""
:mod:`tests.meta.repository.test_m_architecture` module.

Enforce MODEL import boundaries without executing package code.
"""

import ast
import sys
from collections import deque
from collections.abc import Iterator
from graphlib import CycleError, TopologicalSorter
from importlib.util import resolve_name
from pathlib import Path
from typing import Self

import pytest

from . import ROOT

# SECTION: CONSTANTS

CLIENTS = {'cli', '__main__', 'dbcli', 'editor', 'server', 'repl', 'workbench'}
ENGINES = {
    'reasoning',
    'routing',
    'evidence',
    'inference',
    'logic',
    'prover',
    'search',
    'strategies',
    'fuzzy',
    'modal',
    'probability',
    'execution',
}
type ImportSite = ast.Import | ast.ImportFrom | ast.Call
type Graph = dict[str, set[str]]

# !SECTION


# SECTION: FUNCTIONS


def loaders(tree: ast.Module) -> set[str]:
    """
    Collect names bound to standard import functions, including aliases.

    Parameters
    ----------
    tree : ast.Module
        Source module to scan without executing its imports.

    Returns
    -------
    set of str
        Qualified and directly imported loader names.
    """
    names = {'__import__'}
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                if alias.name == 'importlib':
                    names.add(f'{alias.asname or alias.name}.import_module')
        elif isinstance(node, ast.ImportFrom) and node.module == 'importlib':
            for alias in node.names:
                if alias.name == 'import_module':
                    names.add(alias.asname or alias.name)
    return names


def imports(
    node: ast.AST,
    names: set[str],
    eager: bool = True,
) -> Iterator[tuple[ImportSite, bool]]:
    """
    Distinguish module initialization from deferred and type-only imports.

    Parameters
    ----------
    node : ast.AST
        Syntax subtree to inspect.
    names : set of str
        Import functions bound in this module.
    eager : bool
        Whether this scope executes during import.

    Yields
    ------
    tuple
        Import statement or loader call and its initialization flag.
    """
    if isinstance(node, (ast.Import, ast.ImportFrom)):
        yield node, eager
        return
    if isinstance(node, ast.Call) and isinstance(node.func, (ast.Name, ast.Attribute)):
        if ast.unparse(node.func) in names:
            yield node, eager
    if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
        eager = False
    if isinstance(node, ast.If) and ast.unparse(node.test) in {
        'TYPE_CHECKING',
        'typing.TYPE_CHECKING',
    }:
        for child in node.body:
            yield from imports(child, names, False)
        for child in node.orelse:
            yield from imports(child, names, eager)
        return
    for descendant in ast.iter_child_nodes(node):
        yield from imports(descendant, names, eager)


def targets(
    node: ImportSite,
    package: str,
    modules: set[str],
) -> set[str]:
    """
    Resolve relative and absolute imports before applying local aliases.

    Parameters
    ----------
    node : ImportSite
        Import statement or standard import function call.
    package : str
        Containing package for relative names.
    modules : set of str
        Qualified names discovered in the source tree.

    Returns
    -------
    set of str
        Imported modules, distinguishing submodules from attributes.
    """
    if isinstance(node, ast.Call):
        keywords = {arg.arg: arg.value for arg in node.keywords}
        name_expr = node.args[0] if node.args else keywords.get('name')
        if not isinstance(name_expr, ast.Constant) or not isinstance(
            name_expr.value,
            str,
        ):
            return {'<dynamic import>'}
        base_expr = node.args[1] if len(node.args) > 1 else keywords.get('package')
        if isinstance(base_expr, ast.Constant) and isinstance(base_expr.value, str):
            package = base_expr.value
        return {resolve_name(name_expr.value, package)}
    if isinstance(node, ast.Import):
        return {alias.name for alias in node.names}
    base = resolve_name('.' * node.level + (node.module or ''), package)
    return {
        name if (name := f'{base}.{alias.name}') in modules else base
        for alias in node.names
    }


def check_boundaries(root: Path) -> None:
    """
    Check initialization cycles, client dependencies and kernel isolation.

    Parameters
    ----------
    root : Path
        Package directory to inspect.

    Raises
    ------
    AssertionError
        A forbidden dependency path or a cycle in importer-first order.
    """
    files = {
        '.'.join(path.relative_to(root.parent).with_suffix('').parts).removesuffix(
            '.__init__',
        ): path
        for path in sorted(root.rglob('*.py'))
    }
    modules = set(files)
    graph: Graph = {name: set() for name in files}
    eager: Graph = {name: set() for name in files}
    for name, path in files.items():
        package = name if path.name == '__init__.py' else name.rpartition('.')[0]
        tree = ast.parse(path.read_bytes(), filename=str(path))
        for node, immediate in imports(tree, loaders(tree)):
            for target in targets(node, package, modules):
                if name == f'{root.name}.kernel':
                    assert target.partition('.')[0] in sys.stdlib_module_names, (
                        f'Kernel isolation: {name} -> {target}'
                    )
                if target in modules:
                    graph[name].add(target)
                    if immediate:
                        eager[name].add(target)

    queue: deque[tuple[str, ...]] = deque(
        [(f'{root.name}.{engine}',) for engine in sorted(ENGINES)],
    )
    seen: set[str] = set()
    while queue:
        route = queue.popleft()
        current = route[-1]
        if current in seen:
            continue
        seen.add(current)
        if current.removeprefix(root.name + '.').partition('.')[0] in CLIENTS:
            raise AssertionError('Reasoning imports client: ' + ' -> '.join(route))
        queue.extend((*route, dep) for dep in sorted(graph.get(current, ())))

    try:
        TopologicalSorter(
            {name: sorted(deps) for name, deps in eager.items()},
        ).prepare()
    except CycleError as exc:
        cycle = ' -> '.join(reversed(exc.args[1]))
        raise AssertionError(f'Import cycle: {cycle}') from exc


# !SECTION


# SECTION: TEST CLASSES


class TestArchitecture:
    """Exercise the production graph and deliberately broken packages."""

    def test_core(self: Self) -> None:
        """Enforce the boundaries on the actual package."""
        root = ROOT / 'modellang_core'
        for module in ENGINES | CLIENTS | {'kernel'}:
            assert (root / f'{module}.py').is_file(), module
        check_boundaries(root)

    @pytest.mark.parametrize(
        ('sources', 'expected'),
        [
            (
                {'a': 'from .b import run', 'b': 'import modellang_core.a as a'},
                'Import cycle: modellang_core.a -> modellang_core.b -> modellang_core.a',
            ),
            (
                {
                    'logic': 'from . import helper',
                    'helper': 'def run():\n    from modellang_core import editor as ed',
                    'editor': '',
                },
                'Reasoning imports client: modellang_core.logic -> '
                'modellang_core.helper -> modellang_core.editor',
            ),
            (
                {'prover': 'from .cli import main', 'cli': ''},
                'Reasoning imports client: modellang_core.prover -> modellang_core.cli',
            ),
            (
                {'kernel': 'from . import logic', 'logic': ''},
                'Kernel isolation: modellang_core.kernel -> modellang_core.logic',
            ),
            (
                {'kernel': 'def replay():\n    import rdflib'},
                'Kernel isolation: modellang_core.kernel -> rdflib',
            ),
            (
                {
                    'a': 'import importlib as lib\nlib.import_module(".b", __package__)',
                    'b': 'from . import a',
                },
                'Import cycle: modellang_core.a -> modellang_core.b -> modellang_core.a',
            ),
            (
                {
                    'logic': 'from importlib import import_module as load\n'
                    'def run():\n    load(name=".editor", package="modellang_core")',
                    'editor': '',
                },
                'Reasoning imports client: modellang_core.logic -> modellang_core.editor',
            ),
            (
                {'kernel': 'def replay():\n    __import__("rdflib")'},
                'Kernel isolation: modellang_core.kernel -> rdflib',
            ),
            (
                {'kernel': 'def replay(name):\n    __import__(name)'},
                'Kernel isolation: modellang_core.kernel -> <dynamic import>',
            ),
        ],
        ids=[
            'cycle',
            'indirect-editor',
            'cli',
            'kernel-core',
            'kernel-third-party',
            'dynamic-cycle',
            'dynamic-editor',
            'dynamic-kernel',
            'unknown-kernel',
        ],
    )
    def test_forbidden_import(
        self: Self,
        tmp_path: Path,
        sources: dict[str, str],
        expected: str,
    ) -> None:
        """
        Require a diagnostic that traces each forbidden import.

        Parameters
        ----------
        tmp_path : Path
            Isolated fixture directory.
        sources : dict
            Module names and Python sources.
        expected : str
            Violation and complete dependency path.
        """
        root = tmp_path / 'modellang_core'
        root.mkdir()
        for name, source in sources.items():
            (root / f'{name}.py').write_text(source, encoding='utf-8')
        with pytest.raises(AssertionError) as caught:
            check_boundaries(root)
        assert expected in str(caught.value)


# !SECTION
