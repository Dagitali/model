"""
:mod:`tests.unit.test_u_init` module.

Test MODEL execution and line-oriented syntax.

Notes
-----
Cover rule scope, cyclic inference and forged proof steps.
"""

from functools import partial
from pathlib import Path
from typing import Self

import pytest

import modellang_core as model
from tests.support import InvalidInputSuite
from tests.support.cli import execute

# SECTION: CONSTANTS

evaluate = partial(execute, header='ontology Test.\n')

# !SECTION

# SECTION: TESTS


class TestPackageAPI:
    """Exercise MODEL execution and line-oriented syntax."""

    def test_cycle(self: Self) -> None:
        """Terminate inference over cycles."""
        ok, out = evaluate(
            'x is a A.\nrule a: if ?x is a A then ?x is a B.\nrule b: if ?x is a B then ?x is a A.\nprove x is a B.',
        )
        assert ok
        assert '1 inferred' in out

    @pytest.mark.parametrize(
        'path',
        sorted(Path('examples/legacy').glob('*.model')),
        ids=str,
    )
    def test_examples(
        self: Self,
        path: Path,
    ) -> None:
        """
        Run each period-terminated example independently.

        Parameters
        ----------
        path : Path
            Example file. Only the unknown goal should fail.
        """
        success, _ = execute(path.read_text(encoding='utf-8'))
        assert success == (path.stem != 'unknown')

    def test_fresh(self: Self) -> None:
        """Keep separate inference runs independent."""
        assert not evaluate(
            'S is a Square.\nS is a Blue.\ntheorem t: if ?x is a Square then ?x is a Blue.',
        )[0]

    def test_join(self: Self) -> None:
        """Join premises with shared bindings."""
        ok, out = evaluate(
            'a has edge b.\nb has edge c.\na has edge a.\nselect ?x where ?x has edge ?x.',
        )
        assert ok
        assert '?x\na\n(1 rows)' in out

    def test_public_exports(self: Self) -> None:
        """Expose each public name exactly once at the package root."""
        assert len(model.__all__) == len(set(model.__all__))
        assert set(model.__all__) <= vars(model).keys()

    def test_roundtrip(self: Self) -> None:
        """Preserve facts and rules through an English round trip."""
        source = Path('examples/geometry.txt').read_text(encoding='utf-8')
        original = model.encode(source, 'Geometry')
        expected = Path('examples/legacy/geometry.model').read_text(encoding='utf-8')
        assert original == expected.strip()
        restored = model.encode(model.decode(original), 'Geometry')
        _, facts, rules, commands = model.parse(original)
        _, new_facts, new_rules, new_commands = model.parse(restored)
        assert facts.keys() == new_facts.keys()
        assert [(r.body, r.head) for r in rules] == [
            (r.body, r.head) for r in new_rules
        ]
        assert commands == new_commands

    def test_scope(self: Self) -> None:
        """Check variable scope in rules."""
        ok, out = evaluate(
            'theorem t: if ?x is a A then ?x is a A.\nselect ?x where ?x is a A.',
        )
        assert ok
        assert '(0 rows)' in out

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


@pytest.mark.parametrize(
    ('text', 'diagnostic'),
    [
        ('?x is a X.', 'line 2: facts and prove goals'),
        ('a has isa B.', 'line 2: invalid atom'),
        ('select ?y where ?x is a A.', 'line 2: expected distinct bound variables'),
        ('rule r: if ?x is a A then ?y is a B.', 'line 2: unbound conclusion variable'),
        ('a is a A', 'line 2: missing final period'),
        (
            'rule t: if a is a A then a is a B.\ntheorem t: if a is a A then a is a B.',
            'line 3: duplicate label',
        ),
    ],
)
class TestInvalidStatements(InvalidInputSuite):
    """Reject malformed statements."""

    parse_input = staticmethod(evaluate)


# !SECTION
