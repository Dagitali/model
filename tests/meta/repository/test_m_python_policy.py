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
from pathlib import Path
from unittest import TestCase

from . import ROOT

# SECTION: CONSTANTS


FUNCTIONS = (ast.FunctionDef, ast.AsyncFunctionDef)


# !SECTION


# SECTION: FUNCTIONS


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
    pending = list(function.body)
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


# SECTION: TESTS


class PythonPolicyTests(TestCase):
    """Check Python documentation and repository tooling."""

    def test_headers(self) -> None:
        """Check module names and summaries without importing project code."""
        for path in python_sources():
            relative = path.relative_to(ROOT)
            with self.subTest(module=str(relative)):
                tree = ast.parse(path.read_bytes(), filename=str(path))
                doc = ast.get_docstring(tree) or ''
                package = path.name == '__init__.py'
                target = relative.parent if package else relative.with_suffix('')
                name = '.'.join(target.parts)
                kind = 'package' if package else 'module'
                heading, _, overview = doc.partition('\n\n')
                self.assertEqual(heading, f':mod:`{name}` {kind}.')
                self.assertTrue(overview.strip())
                for line in doc.splitlines():
                    self.assertLessEqual(len(line), 79, line)

    def test_source_layout(self) -> None:
        """Check declaration docs, NumPy sections and source layout."""
        for path in python_sources():
            lines = path.read_text(encoding='utf8').splitlines()
            tree = ast.parse(path.read_bytes(), filename=str(path))
            for node in ast.walk(tree):
                if not isinstance(node, (ast.Module, ast.ClassDef, *FUNCTIONS)):
                    continue
                lineno = getattr(node, 'lineno', 1)
                location = f'{path.relative_to(ROOT)}:{lineno}'
                doc = ast.get_docstring(node)
                self.assertTrue(doc, location)
                literal = node.body[0]
                for line in range(literal.lineno, literal.end_lineno + 1):
                    self.assertLessEqual(len(lines[line - 1]), 79, f'{path}:{line}')
                if not isinstance(node, FUNCTIONS):
                    continue
                for title in required_sections(node):
                    self.assertRegex(
                        doc,
                        rf'(?m)^{title}\n-{{{len(title)}}}\n\S',
                        f'{location} missing {title} for {node.name}',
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
                self.assertCountEqual(documented, names, location)
                if path.parent.name not in ('modellang_core', 'tools'):
                    continue
                if not params or (len(params) == 1 and params[0].arg == 'self'):
                    continue
                with self.subTest(module=path.name, function=node.name):
                    self.assertNotIn(
                        node.lineno,
                        {p.lineno for p in params},
                    )
                    self.assertEqual(
                        len({p.lineno for p in params}),
                        len(params),
                    )

    def test_formatter_line_length(self) -> None:
        """Keep autopep8 from splitting lines that Ruff would join again."""
        config = tomllib.loads(
            (ROOT / 'pyproject.toml').read_text(encoding='utf8'),
        )
        tools = config['tool']
        self.assertEqual(
            tools['autopep8']['max_line_length'],
            tools['ruff']['line-length'],
        )

    def test_strict_scope(self) -> None:
        """Keep Popo and mypy focused on the same Python sources."""
        config = tomllib.loads(
            (ROOT / 'pyproject.toml').read_text(encoding='utf8'),
        )
        tools = config['tool']
        self.assertTrue(tools['mypy']['strict'])
        selection = tools['popo']['python-source']
        self.assertEqual(
            set(tools['mypy']['files']),
            set(selection['include']),
        )
        for key in ('annotations', 'parameter-docs', 'return-docs', 'raises-docs'):
            self.assertTrue(selection[key], key)
        for path in selection['include']:
            source = ROOT / path
            self.assertTrue(source.is_file(), path)
            width = tools['ruff']['line-length']
            for line, text in enumerate(
                source.read_text(encoding='utf8').splitlines(),
                1,
            ):
                self.assertLessEqual(len(text), width, f'{path}:{line}')

    def test_runtime_and_tool_dependencies_are_separate(self) -> None:
        """Keep development tools out of runtime dependencies."""
        config = tomllib.loads(
            (ROOT / 'pyproject.toml').read_text(encoding='utf8'),
        )
        runtime = config['project']['dependencies']
        quality = config['dependency-groups']['quality']
        names = {re.split(r'[^\w.-]', dep, maxsplit=1)[0].lower() for dep in quality}
        self.assertLessEqual({'popo', 'pytest', 'pytest-cov'}, names)
        for dep in runtime:
            self.assertNotRegex(
                dep.lower(),
                r'^(popo|pytest|ruff|mypy|coverage|pre-commit)\b',
            )


# !SECTION
