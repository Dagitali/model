"""
:mod:`tests.unit.test_u_model` module.

Test MODEL execution and line-oriented syntax.

Notes
-----
Cover rule scope, cyclic inference and forged proof steps.
"""

import io
from contextlib import redirect_stdout
from pathlib import Path
from typing import Self

import pytest

import modellang_core as model

# SECTION: FUNCTIONS


def evaluate(s: str) -> tuple[bool, str]:
    """
    Run period-terminated statements and capture the result.

    Parameters
    ----------
    s : str
        Source text to interpret.

    Returns
    -------
    tuple
        Success flag and printed output.
    """
    buf = io.StringIO()
    with redirect_stdout(buf):
        ok = model.run('ontology Test.\n' + s)
    return ok, buf.getvalue()


# !SECTION


# SECTION: TESTS


class TestModel:
    """Exercise MODEL execution and line-oriented syntax."""

    def test_examples(
        self: Self,
        subtests: pytest.Subtests,
    ) -> None:
        """
        Run period-terminated examples.

        Parameters
        ----------
        subtests : pytest.Subtests
            Report each case independently.
        """
        for path in Path('examples/legacy').glob('*.model'):
            with subtests.test(path=path), redirect_stdout(io.StringIO()):
                assert model.run(path.read_text()) == (path.stem != 'unknown')

    def test_roundtrip(self: Self) -> None:
        """Preserve facts and rules through an English round trip."""
        src = Path('examples/geometry.txt').read_text()
        a = model.encode(src, 'Geometry')
        assert a == Path('examples/legacy/geometry.model').read_text().strip()
        b = model.encode(model.decode(a), 'Geometry')
        assert model.parse(a)[1].keys() == model.parse(b)[1].keys()
        assert [r.body for r in model.parse(a)[2]] == [
            r.body for r in model.parse(b)[2]
        ]
        assert [r.head for r in model.parse(a)[2]] == [
            r.head for r in model.parse(b)[2]
        ]
        assert model.parse(a)[3] == model.parse(b)[3]

    def test_fresh(self: Self) -> None:
        """Keep separate inference runs independent."""
        assert not evaluate(
            'S is a Square.\nS is a Blue.\ntheorem t: if ?x is a Square then ?x is a Blue.',
        )[0]

    def test_scope(self: Self) -> None:
        """Check variable scope in rules."""
        ok, out = evaluate(
            'theorem t: if ?x is a A then ?x is a A.\nselect ?x where ?x is a A.',
        )
        assert ok
        assert '(0 rows)' in out

    def test_cycle(self: Self) -> None:
        """Terminate inference over cycles."""
        ok, out = evaluate(
            'x is a A.\nrule a: if ?x is a A then ?x is a B.\nrule b: if ?x is a B then ?x is a A.\nprove x is a B.',
        )
        assert ok
        assert '1 inferred' in out

    def test_join(self: Self) -> None:
        """Join premises with shared bindings."""
        _, out = evaluate(
            'a has edge b.\nb has edge c.\na has edge a.\nselect ?x where ?x has edge ?x.',
        )
        assert '?x\na\n(1 rows)' in out

    @pytest.mark.parametrize(
        'line',
        [
            '?x is a X.',
            'a has isa B.',
            'select ?y where ?x is a A.',
            'rule r: if ?x is a A then ?y is a B.',
            'a is a A',
            'rule t: if a is a A then a is a B.\ntheorem t: if a is a A then a is a B.',
        ],
    )
    def test_bad_source(
        self: Self,
        line: str,
    ) -> None:
        """
        Reject malformed statements.

        Parameters
        ----------
        line : str
            Input for this case.
        """
        with pytest.raises(ValueError, match='line '):
            evaluate(line)

    def test_reject_english(self: Self) -> None:
        """Reject unsupported English input."""
        for s in ['It might be blue.', 'Every Dog has owner ?x.']:
            with pytest.raises(ValueError):
                model.encode(s, 'Demo')

    def test_forged_step(self: Self) -> None:
        """Reject a forged proof step."""
        _, facts, rules, _ = model.parse(
            'ontology T.\na is a A.\nrule r: if ?x is a A then ?x is a B.',
        )
        proof, _ = model.close(facts, rules)
        proof['isa', 'b', 'B'] = ('r', (('isa', 'a', 'A'),))
        with pytest.raises(ValueError):
            model.verify(proof, facts, rules)

    def test_open_world(self: Self) -> None:
        """Preserve uncertainty for unrecorded facts."""
        assert not evaluate('a has part b.\nprove b has part a.')[0]


# !SECTION
