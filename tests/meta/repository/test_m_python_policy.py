"""
:mod:`tests.meta.repository.test_m_python_policy` module.

Check Python documentation and repository tooling.

Notes
-----
Keep the source policy and strict type checking scopes aligned.
"""

import ast
import re
import tomllib
from collections import Counter
from pathlib import Path
from typing import Self

import pytest

from tests.support.subtests import SubtestSuite

from . import ROOT

# SECTION: CONSTANTS


PROJECT = tomllib.loads((ROOT / 'pyproject.toml').read_text(encoding='utf-8'))
FUNCTIONS = (ast.FunctionDef, ast.AsyncFunctionDef)
type PythonSource = tuple[Path, list[str], ast.Module]


# !SECTION


# SECTION: FUNCTIONS


def check_unit_inventory(root: Path) -> None:
    """
    Require distinct mirrored suites for modules and package initializers.

    Parameters
    ----------
    root : Path
        Project containing the package and unit suite trees.

    Raises
    ------
    AssertionError
        A package initializer or mirrored suite is missing or ambiguous.
    """
    core = root / 'modellang_core'
    unit = root / 'tests/unit'
    suites: dict[Path, Path] = {}
    for source in sorted(core.rglob('*.py')):
        relative = source.relative_to(core)
        for parent in relative.parents:
            if parent == Path('.'):
                continue
            for tree in (core, unit):
                init = tree / parent / '__init__.py'
                assert init.is_file(), (
                    f'Missing initializer: {init.relative_to(root).as_posix()}'
                )
        stem = source.stem.removeprefix('__').removesuffix('__')
        filename = re.sub(r'_{2,}', '_', f'test_u_{stem}.py')
        suite = unit / relative.with_name(filename)
        assert suite not in suites, f'{relative} shares {suite} with {suites[suite]}'
        suites[suite] = relative
    missing = [p.relative_to(root).as_posix() for p in suites if not p.is_file()]
    assert not missing, f'Missing unit suites: {missing}'


def python_sources() -> list[Path]:
    """
    Locate maintained Python files outside hidden workspaces.

    Returns
    -------
    list of Path
        Launchers, examples, package modules, tools and tests.
    """
    paths = list(ROOT.glob('*.py'))
    for area in ('examples', 'modellang_core', 'tests', 'tools'):
        paths.extend((ROOT / area).rglob('*.py'))
    return [
        path
        for path in paths
        if not any(part.startswith('.') for part in path.relative_to(ROOT).parts)
    ]


def required_sections(
    function: ast.FunctionDef | ast.AsyncFunctionDef,
) -> set[str]:
    """
    Identify NumPy sections required by a single function's contract.

    Parameters
    ----------
    function : ast.FunctionDef or ast.AsyncFunctionDef
        Declaration whose parameters and body determine the required sections.

    Returns
    -------
    set of str
        Section names, excluding obligations of nested declarations.
    """
    sections = set()
    args = function.args
    positional = [*args.posonlyargs, *args.args]
    if positional and positional[0].arg in ('self', 'cls'):
        positional = positional[1:]
    if positional or args.kwonlyargs or args.vararg or args.kwarg:
        sections.add('Parameters')
    pending: list[ast.AST] = list(function.body)
    while pending:
        node = pending.pop()
        if isinstance(node, (*FUNCTIONS, ast.ClassDef, ast.Lambda)):
            continue
        if isinstance(node, (ast.Yield, ast.YieldFrom)):
            sections.add('Yields')
        elif isinstance(node, ast.Return) and node.value is not None:
            sections.add('Returns')
        elif isinstance(node, ast.Raise):
            sections.add('Raises')
        pending.extend(ast.iter_child_nodes(node))
    return sections


# !SECTION


# SECTION: FIXTURES


@pytest.fixture(
    name='python_source',
    scope='module',
    params=sorted(python_sources()),
    ids=lambda path: path.relative_to(ROOT).as_posix(),
)
def python_source_fixture(request: pytest.FixtureRequest) -> PythonSource:
    """
    Read and parse each maintained Python module once without importing it.

    Parameters
    ----------
    request : pytest.FixtureRequest
        Path selected for the current pair of policy checks.

    Returns
    -------
    tuple
        Absolute path, original source lines and parsed syntax tree.
    """
    path: Path = request.param
    source = path.read_text(encoding='utf-8')
    return path, source.splitlines(), ast.parse(source, filename=str(path))


# !SECTION


# SECTION: TESTS


class TestPythonPolicy(SubtestSuite):
    """Check Python documentation and repository tooling."""

    def test_formatter_line_length(self: Self) -> None:
        """Keep autopep8 from splitting lines that Ruff would join again."""
        tools = PROJECT['tool']
        assert tools['autopep8']['max_line_length'] == tools['ruff']['line-length']

    def test_headers(
        self: Self,
        python_source: PythonSource,
    ) -> None:
        """
        Check module names and summaries without importing project code.

        Parameters
        ----------
        python_source : tuple
            Module path and source parsed for this case.
        """
        path, _, tree = python_source
        relative = path.relative_to(ROOT)
        doc = ast.get_docstring(tree) or ''
        package = path.name == '__init__.py'
        target = relative.parent if package else relative.with_suffix('')
        name = '.'.join(target.parts)
        kind = 'package' if package else 'module'
        heading, _, overview = doc.partition('\n\n')
        assert heading == f':mod:`{name}` {kind}.'
        assert overview.strip()
        for line in doc.splitlines():
            assert len(line) <= 79, line

    @pytest.mark.parametrize(
        'missing',
        [
            'tests/unit/domain/test_u_physics.py',
            'tests/unit/domain/test_u_init.py',
            'tests/unit/domain/__init__.py',
            'modellang_core/domain/__init__.py',
        ],
    )
    def test_nested_inventory(
        self: Self,
        tmp_path: Path,
        missing: str,
    ) -> None:
        """
        Keep flat compatibility suites distinct from nested behavior tests.

        Parameters
        ----------
        tmp_path : Path
            Isolated repository root.
        missing : str
            Expected path in the inventory diagnostic.
        """
        for name in (
            'modellang_core/physics.py',
            'modellang_core/domain/__init__.py',
            'modellang_core/domain/physics.py',
            'tests/unit/test_u_physics.py',
            'tests/unit/domain/__init__.py',
            'tests/unit/domain/test_u_init.py',
            'tests/unit/domain/test_u_physics.py',
        ):
            path = tmp_path / name
            path.parent.mkdir(parents=True, exist_ok=True)
            if name != missing:
                path.touch()
        with pytest.raises(AssertionError) as caught:
            check_unit_inventory(tmp_path)
        assert missing in str(caught.value)
        (tmp_path / missing).touch()
        check_unit_inventory(tmp_path)

    def test_runtime_and_tool_dependencies_are_separate(self: Self) -> None:
        """Keep development tools out of runtime dependencies."""
        runtime = PROJECT['project']['dependencies']
        groups = PROJECT['dependency-groups']
        assert {'include-group': 'test'} in groups['quality']
        names = {
            re.split(r'[^\w.-]', dep, maxsplit=1)[0].lower()
            for dep in [*groups['quality'], *groups['test']]
            if isinstance(dep, str)
        }
        assert {'popo', 'pytest', 'pytest-cov'} <= names
        assert any(dep.startswith('pytest>=') for dep in groups['test'])
        for dep in runtime:
            assert not re.search(
                r'^(popo|pytest|ruff|mypy|coverage|pre-commit)\b',
                dep.lower(),
            )

    def test_source_layout(
        self: Self,
        python_source: PythonSource,
    ) -> None:
        """
        Check declaration docs, NumPy sections and source layout.

        Parameters
        ----------
        python_source : tuple
            Module path, source lines and syntax tree for this case.
        """
        path, lines, tree = python_source
        for node in ast.walk(tree):
            if not isinstance(node, (ast.Module, ast.ClassDef, *FUNCTIONS)):
                continue
            lineno = getattr(node, 'lineno', 1)
            location = f'{path.relative_to(ROOT)}:{lineno}'
            doc = ast.get_docstring(node)
            assert doc, location
            literal = node.body[0]
            assert literal.end_lineno is not None, location
            for line in range(literal.lineno, literal.end_lineno + 1):
                assert len(lines[line - 1]) <= 79, f'{path}:{line}'
            if not isinstance(node, FUNCTIONS):
                continue
            for title in required_sections(node):
                assert re.search(rf'(?m)^{title}\n-{{{len(title)}}}\n\S', doc), (
                    f'{location} missing {title} for {node.name}'
                )
            args = node.args
            params = [*args.posonlyargs, *args.args, *args.kwonlyargs]
            params.extend(p for p in (args.vararg, args.kwarg) if p)
            names = [param.arg for param in params]
            if names and names[0] in ('self', 'cls'):
                names.pop(0)
            section = doc.partition('\nParameters\n----------\n')[2]
            entries = re.findall(
                r'(?m)^([*\w]+(?:,\s*[*\w]+)*)\s*:',
                section.partition('\n\n')[0],
            )
            documented = [
                name.strip().lstrip('*')
                for entry in entries
                for name in entry.split(',')
            ]
            assert Counter(documented) == Counter(names), location
            assert node.returns is not None, location
            for param in params:
                assert param.annotation is not None, (location, param.arg)
            if path.is_relative_to(ROOT / 'tests'):
                if len(params) <= 1:
                    continue
            elif (
                not path.is_relative_to(ROOT / 'modellang_core')
                and path.parent != ROOT / 'tools'
            ):
                continue
            if not params or (len(params) == 1 and params[0].arg == 'self'):
                continue
            with self.subtests.test(module=path.name, function=node.name):
                parameter_lines = {param.lineno for param in params}
                assert node.lineno not in parameter_lines
                assert len(parameter_lines) == len(params)

    def test_strict_scope(self: Self) -> None:
        """Keep Popo and mypy focused on the same Python sources."""
        tools = PROJECT['tool']
        assert tools['mypy']['strict']
        selection = tools['popo']['python-source']
        assert set(tools['mypy']['files']) == set(selection['include'])
        for key in ('annotations', 'parameter-docs', 'return-docs', 'raises-docs'):
            assert selection[key], key
        # A selected compatibility file must not hide an unchecked implementation.
        selected = set(selection['include'])
        for nested in (ROOT / 'modellang_core').glob('*/**/*.py'):
            if f'modellang_core/{nested.name}' in selected:
                assert nested.relative_to(ROOT).as_posix() in selected, nested
        for path in selection['include']:
            source = ROOT / path
            assert source.is_file(), path
            width = tools['ruff']['line-length']
            for line, text in enumerate(
                source.read_text(encoding='utf8').splitlines(),
                1,
            ):
                assert len(text) <= width, f'{path}:{line}'

    def test_unit_suite_inventory(self: Self) -> None:
        """Require a matching unit test suite for every core module."""
        check_unit_inventory(ROOT)


# !SECTION
