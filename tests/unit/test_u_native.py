"""
:mod:`tests.unit.test_u_native` module.

Test native block and table syntax.

Notes
-----
Compare parsed programs across layouts and serialization round trips.
"""

import io
from contextlib import redirect_stdout
from pathlib import Path
from typing import Self

import pytest

import modellang_core as model
from modellang_core.syntax import dump_ir, parse, serialize

# SECTION: FIXTURES


def read(name: str) -> str:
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
    return Path('examples', name + '.model').read_text()


# !SECTION


# SECTION: FUNCTIONS


def run(
    source: str,
    path: Path | None = None,
) -> tuple[bool, str]:
    """
    Run a native ontology and capture the result.

    Parameters
    ----------
    source : str
        Source text to interpret.
    path : Path, optional
        Location of the source or artifact.

    Returns
    -------
    tuple
        Success flag and printed output.
    """
    buf = io.StringIO()
    with redirect_stdout(buf):
        ok = model.run(source, path)
    return ok, buf.getvalue()


# !SECTION


# SECTION: TESTS


class TestNative:
    """Exercise native block and table syntax."""

    def test_equivalence(self: Self) -> None:
        """Compare block and table semantics."""
        assert dump_ir(parse(read('shapes'))) == dump_ir(parse(read('shapes_table')))
        for name in ('shapes', 'shapes_table'):
            ok, out = run(read(name))
            assert ok
            assert 'R | 4\nS | 4' in out
            assert 'is_a(Square,Rhombus)' in out
            assert 'is_a(Square,Rectangle)' in out

    def test_formats(
        self: Self,
        subtests: pytest.Subtests,
    ) -> None:
        """
        Round-trip supported source layouts.

        Parameters
        ----------
        subtests : pytest.Subtests
            Report each case independently.
        """
        for path in Path('examples').rglob('*.model'):
            before = parse(path.read_text(), path)
            for table in (True, False):
                with subtests.test(path=path, table=table):
                    src = serialize(before, table)
                    after = parse(src, path)
                    assert run(src, path)[0] == run(path.read_text(), path)[0]
                    assert set(model.close(*before[1:3])[0]) == set(
                        model.close(*after[1:3])[0],
                    )
                    assert serialize(after, table) == src
                    if path.parent.name != 'legacy':
                        assert dump_ir(before) == dump_ir(after)

    def test_english(self: Self) -> None:
        """Translate English to native syntax."""
        src = Path('examples/geometry.txt').read_text()
        for table in (False, True):
            native = serialize(parse(model.encode(src, 'Geometry')), table)
            assert model.decode(native) == model.decode(read('geometry'))
            assert run(native)[0]

    def test_grouped_instances(self: Self) -> None:
        """Expand grouped instance declarations."""
        ok, out = run(read('numbers'))
        assert ok
        assert 'even_primes\n?n\n2\n(1 rows)' in out
        assert ('isa', '2', 'Integer') in model.close(*parse(read('numbers'))[1:3])[0]

    def test_no_existence(self: Self) -> None:
        """Avoid asserting existence from a class declaration."""
        src = 'ontology: Test\nclasses:\n  A:\n    B:\nproofs:\n  - B is_a A'
        assert not run(src)[0]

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
        assert run(src)[0]
        assert run(serialize(parse(src), True))[0]

    def test_symbolic(self: Self) -> None:
        """Check symbolic spelling of logical operators."""
        ok, out = run(read('sets'))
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
        assert run(src)[1].count('UNKNOWN') == 2

    @pytest.mark.parametrize(
        'bad',
        [
            'version: 1.0',
            'ontology: Other',
            'unrecognized: text',
            'rules:',
            'is_a:\n    T: X',
            'is_a:\n T: X',
            'is_a:\n\tT: X',
            'is_a:\n  T: [X,]',
            'instances:\n  a: A\n  a: B',
            'facts:\n  - ?x is_a A',
            'rules:\n  test: ?x is_a A ⇒ ?y is_a B',
            'instances[2]{entity,class}:\n  a,A',
            'instances{entity,class}:\n  a,A,B',
            'properties{a,b,b}:\n  a,b,c',
            'queries:\n  q:\n    select: ?y\n    where: ?x is_a A',
            'has_a:\n  T:\n    count: ?x',
            'proofs:\n  - ?x is_a A',
        ],
    )
    def test_malformed(
        self: Self,
        bad: str,
    ) -> None:
        """
        Reject malformed native input.

        Parameters
        ----------
        bad : str
            Input for this case.
        """
        with pytest.raises(ValueError, match='line '):
            parse('ontology: Test\n' + bad)


# !SECTION
