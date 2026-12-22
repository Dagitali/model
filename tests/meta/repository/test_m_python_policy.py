"""Check source headers and the agreement between validation scopes."""

import ast
import re
import tomllib
from unittest import TestCase

from . import ROOT


class PythonPolicyTests(TestCase):
    def test_headers(self) -> None:
        for area in ('modellang_core', 'tools'):
            for path in (ROOT / area).glob('*.py'):
                with self.subTest(module=path.name):
                    tree = ast.parse(path.read_bytes(), filename=str(path))
                    self.assertTrue(ast.get_docstring(tree))

    def test_source_layout(self) -> None:
        for area in ('modellang_core', 'tools'):
            for path in (ROOT / area).glob('*.py'):
                lines = path.read_text(encoding='utf8').splitlines()
                tree = ast.parse(path.read_bytes(), filename=str(path))
                for node in ast.walk(tree):
                    if not isinstance(
                        node,
                        (
                            ast.Module,
                            ast.ClassDef,
                            ast.FunctionDef,
                            ast.AsyncFunctionDef,
                        ),
                    ):
                        continue
                    if ast.get_docstring(node):
                        doc = node.body[0]
                        for line in range(doc.lineno, doc.end_lineno + 1):
                            self.assertLessEqual(
                                len(lines[line - 1]),
                                79,
                                f'{path}:{line}',
                            )
                    if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                        continue
                    args = node.args
                    params = [*args.posonlyargs, *args.args, *args.kwonlyargs]
                    params.extend(p for p in (args.vararg, args.kwarg) if p)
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
