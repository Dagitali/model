"""
:mod:`tests.unit.test_u_syntax` module.

Test native block and table syntax.

Notes
-----
Compare parsed programs across layouts and serialization round trips.
"""

from pathlib import Path
from typing import Self

import pytest

import modellang_core as model
from modellang_core.syntax import dump_ir, parse, serialize
from tests.support import InvalidInputSuite
from tests.support.cli import execute
from tests.support.subtests import SubtestSuite

# SECTION: FUNCTIONS


def read_example(name: str) -> str:
    """
    Read a native example by its base name.

    Parameters
    ----------
    name : str
        Identifier to look up or declare.

    Returns
    -------
    str
        Example source text.
    """
    return Path('examples', name + '.model').read_text(encoding='utf-8')


# !SECTION


# SECTION: TESTS


class TestNativeSyntax(SubtestSuite):
    """Exercise native block and table syntax."""

    def test_equivalence(self: Self) -> None:
        """Compare block and table semantics."""
        blocks, tables = read_example('shapes'), read_example('shapes_table')
        assert dump_ir(parse(blocks)) == dump_ir(parse(tables))
        for source in (blocks, tables):
            ok, out = execute(source)
            assert ok
            assert 'R | 4\nS | 4' in out
            assert 'is_a(Square,Rhombus)' in out
            assert 'is_a(Square,Rectangle)' in out

    @pytest.mark.parametrize('path', sorted(Path('examples').rglob('*.model')), ids=str)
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
        src = Path('examples/geometry.txt').read_text(encoding='utf-8')
        native = serialize(parse(model.encode(src, 'Geometry')), table_layout)
        assert model.decode(native) == model.decode(read_example('geometry'))
        assert execute(native)[0]

    def test_grouped_instances(self: Self) -> None:
        """Expand grouped instance declarations."""
        source = read_example('numbers')
        ok, out = execute(source)
        assert ok
        assert 'even_primes\n?n\n2\n(1 rows)' in out
        assert ('isa', '2', 'Integer') in model.close(*parse(source)[1:3])[0]

    def test_no_existence(self: Self) -> None:
        """Avoid asserting existence from a class declaration."""
        src = 'ontology: Test\nclasses:\n  A:\n    B:\nproofs:\n  - B is_a A'
        assert not execute(src)[0]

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

    def test_symbolic(self: Self) -> None:
        """Check symbolic spelling of logical operators."""
        ok, out = execute(read_example('sets'))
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
        assert execute(src)[1].count('UNKNOWN') == 2


@pytest.mark.parametrize(
    ('text', 'diagnostic'),
    [
        ('version: 1.0', 'line 2: unsupported language version'),
        ('ontology: Other', 'line 2: duplicate key ontology'),
        ('unrecognized: text', 'line 2: expected indented block'),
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
    parse_input = staticmethod(parse)


# !SECTION
