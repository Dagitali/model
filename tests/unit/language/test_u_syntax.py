"""
:mod:`tests.unit.language.test_u_syntax` module.

Test native block and table syntax.

Notes
-----
Compare parsed programs across layouts and serialization round trips.
"""

from functools import partial
from pathlib import Path
from typing import Self

import pytest

import modellang_core as model
from modellang_core.language import syntax
from modellang_core.language.syntax import dump_ir, parse, serialize
from tests import EXAMPLES
from tests.support import InvalidInputSuite
from tests.support.cli import execute
from tests.support.subtests import SubtestSuite
from tests.unit import serialization_layouts

# SECTION: TESTS


class TestNativeSyntax(SubtestSuite):
    """Exercise native block and table syntax."""

    @serialization_layouts
    def test_english(
        self: Self,
        table_layout: bool,
    ) -> None:
        """
        Translate English to native syntax.

        Parameters
        ----------
        table_layout : bool
            Serialize tables when true and blocks otherwise.
        """
        src = (EXAMPLES / 'geometry.txt').read_text(encoding='utf-8')
        native = serialize(parse(model.encode(src, 'Geometry')), table_layout)
        geometry = (EXAMPLES / 'geometry.model').read_text(encoding='utf-8')
        assert model.decode(native) == model.decode(geometry)
        assert execute(native)[0]

    def test_equivalence(self: Self) -> None:
        """Compare block and table semantics."""
        blocks = (EXAMPLES / 'shapes.model').read_text(encoding='utf-8')
        tables = (EXAMPLES / 'shapes_table.model').read_text(encoding='utf-8')
        assert dump_ir(parse(blocks)) == dump_ir(parse(tables))
        for source in (blocks, tables):
            ok, out = execute(source)
            assert ok
            assert 'R | 4\nS | 4' in out
            assert 'is_a(Square,Rhombus)' in out
            assert 'is_a(Square,Rectangle)' in out

    @pytest.mark.parametrize(
        'path',
        sorted(EXAMPLES.rglob('*.model')),
        ids=lambda path: path.relative_to(EXAMPLES).as_posix(),
    )
    def test_formats(
        self: Self,
        path: Path,
    ) -> None:
        """
        Round-trip supported source layouts.

        Parameters
        ----------
        path : Path
            Example shared by both layout checks.
        """
        source = path.read_text(encoding='utf-8')
        before = parse(source, path)
        success, _ = execute(source, path)
        facts = model.close(*before[1:3])[0].keys()
        for table in (True, False):
            with self.subtests.test(table=table):
                formatted = serialize(before, table)
                after = parse(formatted, path)
                assert execute(formatted, path)[0] == success
                assert model.close(*after[1:3])[0].keys() == facts
                assert serialize(after, table) == formatted
                if path.parent.name != 'legacy':
                    assert dump_ir(before) == dump_ir(after)

    def test_generated_rule_names(self: Self) -> None:
        """Keep both values when a generated rule label is already in use."""
        source = """ontology: Palette
has_a{class,property,value}:
  Tile,color,Red
  Tile,color,Blue
rules:
  generated_0: ?x is_a Tile ⇒ ?x is_a Shape"""
        blocks = serialize(parse(source))
        assert 'color: Red' in blocks
        assert 'generated_0_: ?x is_a Tile ⇒ ?x has_a color Blue' in blocks
        assert serialize(parse(blocks)) == blocks

    def test_grouped_instances(self: Self) -> None:
        """Expand grouped instance declarations."""
        source = (EXAMPLES / 'numbers.model').read_text(encoding='utf-8')
        ok, out = execute(source)
        assert ok
        assert 'even_primes\n?n\n2\n(1 rows)' in out
        assert ('isa', '2', 'Integer') in model.close(*parse(source)[1:3])[0]

    def test_multiple_heads(self: Self) -> None:
        """Expand rules with multiple conclusions."""
        src = """ontology: T
instances:
  a: A
rules:
  derive:
    given: ?x is_a A
    infer:
      - ?x is_a B
      - ?x is_a C
proofs:
  - a is_a B
  - a is_a C"""
        assert execute(src)[0]
        assert execute(serialize(parse(src), True))[0]

    def test_no_existence(self: Self) -> None:
        """Avoid asserting existence from a class declaration."""
        src = 'ontology: Test\nclasses:\n  A:\n    B:\nproofs:\n  - B is_a A'
        assert not execute(src)[0]

    def test_script_layout(self: Self) -> None:
        """Keep proof steps in blocks even when rules use tables."""
        compile_script = partial(syntax.compile_native, scripts=True)
        source = (EXAMPLES / 'proofs/squares.model').read_text(encoding='utf-8')
        text = serialize(compile_script(source), table=True)
        assert text.endswith(source[source.index('    proof:') :].rstrip())
        assert serialize(compile_script(text), table=True) == text

    def test_symbolic(self: Self) -> None:
        """Check symbolic spelling of logical operators."""
        ok, out = execute((EXAMPLES / 'sets.model').read_text(encoding='utf-8'))
        assert ok
        assert 'PROVED nested' in out

    def test_theorems_are_not_rules(self: Self) -> None:
        """Keep theorem goals separate from inference rules."""
        src = """ontology: Test
instances:
  a: A
theorems:
  converse:
    if: ?x is_a A
    then: ?x is_a B
proofs:
  - a is_a B"""
        structured = serialize(parse(src), structured=True)
        assert '    given: ?x is_a A' in structured
        for source in (src, structured):
            assert execute(source)[1].count('UNKNOWN') == 2


@InvalidInputSuite.cases(
    [
        ('version: 1.0', 'line 2: unsupported language version'),
        ('ontology: Other', 'line 2: duplicate key ontology'),
        ('unrecognized: text', 'line 2: expected indented block'),
        ('unrecognized:\n  - X', 'line 2: unknown section unrecognized'),
        ('rules:', 'line 2: expected key'),
        ('is_a:\n    T: X', 'line 3: use two spaces'),
        ('is_a:\n T: X', 'line 3: use two spaces'),
        ('is_a:\n\tT: X', 'line 3: use two spaces'),
        ('is_a:\n  T: [X,]', 'line 2: invalid class'),
        ('instances:\n  a: A\n  a: B', 'line 4: duplicate key'),
        ('facts:\n  - ?x is_a A', 'line 3: ground atom required'),
        ('rules:\n  test: ?x is_a A ⇒ ?y is_a B', 'line 3: unbound conclusion'),
        ('instances[2]{entity,class}:\n  a,A', 'line 2: incorrect row count'),
        ('instances{entity,class}:\n  a,A,B', 'line 3: invalid table row'),
        ('properties{a,b,b}:\n  a,b,c', 'line 2: invalid property columns'),
        (
            'queries:\n  q:\n    select: ?y\n    where: ?x is_a A',
            'line 3: expected distinct bound variables',
        ),
        ('has_a:\n  T:\n    count: ?x', 'line 2: expected class and fixed value'),
        ('proofs:\n  - ?x is_a A', 'line 3: ground atom required'),
    ],
)
class TestInvalidNativeSyntax(InvalidInputSuite):
    """Reject malformed native input."""

    prefix = 'ontology: Test\n'


# !SECTION
