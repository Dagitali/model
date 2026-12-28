"""
:mod:`tests.unit.test_u_init` module.

Test MODEL execution and line-oriented syntax.

Notes
-----
Cover rule scope, cyclic inference, and forged proof steps.
"""

from functools import partial
from pathlib import Path
from typing import Self

import pytest

import modellang_core as model
from tests import EXAMPLES
from tests.support import InvalidInputSuite
from tests.support.cli import execute

# SECTION: CONSTANTS

LEGACY = EXAMPLES / 'legacy'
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

    def test_decode_limits(self: Self) -> None:
        """Reject declarations outside the controlled English subset."""
        for source, reason in [
            ('ontology: Demo\nversion: 1\nclasses:\n  - A', 'typed schemas'),
            ('ontology T.\nrule r: if a is a A then a is a B.', 'r exceeds'),
            ('ontology T.\nselect ?x where ?x is a A.', 'only ground questions'),
        ]:
            with pytest.raises(ValueError, match=reason):
                model.decode(source)

    def test_forged_step(self: Self) -> None:
        """Reject a forged proof step."""
        _, facts, rules, _ = model.parse(
            'ontology T.\na is a A.\nrule r: if ?x is a A then ?x is a B.',
        )
        proof, _ = model.close(facts, rules)
        proof['isa', 'b', 'B'] = ('r', (('isa', 'a', 'A'),))
        with pytest.raises(ValueError, match='invalid rule instance'):
            model.verify(proof, facts, rules)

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

    def test_open_world(self: Self) -> None:
        """Preserve uncertainty for unrecorded facts."""
        assert not evaluate('a has part b.\nprove b has part a.')[0]

    def test_public_exports(self: Self) -> None:
        """Expose each public name exactly once at the package root."""
        assert len(model.__all__) == len(set(model.__all__))
        assert set(model.__all__) <= set(dir(model))
        for name in model.__all__:
            assert getattr(model, name) is vars(model)[name]
        assert not hasattr(model, 'missing_export')

    def test_reject_english(self: Self) -> None:
        """Reject unsupported English input."""
        with pytest.raises(ValueError, match='unsupported English sentence'):
            model.encode('It might be blue.', 'Demo')
        with pytest.raises(ValueError, match='variables are not English names'):
            model.encode('Every Dog has owner ?x.', 'Demo')
        with pytest.raises(ValueError, match='invalid ontology name'):
            model.encode('', 'Bad name')

    def test_roundtrip(self: Self) -> None:
        """Preserve facts and rules through an English round trip."""
        source = (EXAMPLES / 'geometry.txt').read_text(encoding='utf-8')
        original = model.encode(source, 'Geometry')
        assert model.encode(source + '\n\n', 'Geometry') == original
        expected = (LEGACY / 'geometry.model').read_text(encoding='utf-8')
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

    @pytest.mark.parametrize(
        'path',
        sorted(LEGACY.glob('*.model')),
        ids=lambda p: p.stem,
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


@InvalidInputSuite.cases(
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
