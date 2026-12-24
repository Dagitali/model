"""
:mod:`tests.unit.test_u_formulas` module.

Test first-order entailment and counterexamples.

Notes
-----
Include unnamed witnesses and cases where a lemma fails.
"""

from pathlib import Path
from typing import Self

import pytest

from modellang_core.syntax import dump_ir, parse, serialize
from tests.support.cli import execute
from tests.support.headers import compatibility_header

# SECTION: CONSTANTS


BASE = """ontology: Logic
version: 1
classes:
  - A
  - B
individuals:
  - a
  - b
"""


# !SECTION


# SECTION: TESTS


class TestFirstOrderLogic:
    """Exercise first-order entailment and counterexamples."""

    def test_unnamed_witness(self: Self) -> None:
        """Allow an unnamed existential witness."""
        path = Path('examples/logic/mentors.model')
        ok, out = execute(path.read_text(encoding='utf-8'))
        assert ok
        assert 'PROVED theorem Mentors.two_people' in out
        assert '?s\nMentors.Ada' in out

    def test_no_domain_closure(self: Self) -> None:
        """Avoid closing the domain over named individuals."""
        ok, out = execute(
            BASE
            + 'axioms:\n  all_named: A(a) ∧ A(b)\ntheorems:\n  everyone: ∀ ?x. A(?x)',
        )
        assert not ok
        assert 'UNKNOWN theorem' in out

    def test_outcomes_and_failed_lemma(self: Self) -> None:
        """Preserve verdicts when a lemma fails."""
        ok, out = execute(
            BASE
            + """axioms:
  no: ¬A(a)
lemmas:
  unsupported: B(a)
theorems:
  no_leak: B(a)
  bad: A(a)
  good: ¬A(a)
""",
        )
        assert not ok
        assert 'UNKNOWN theorem Logic.no_leak' in out
        assert 'REFUTED theorem Logic.bad' in out
        assert 'PROVED theorem Logic.good' in out

    def test_contradiction(self: Self) -> None:
        """Reject contradictory premises."""
        for check in (True, False):
            with pytest.raises(ValueError, match='inconsistent premises'):
                execute(BASE + 'axioms:\n  pos: A(a)\n  neg: not A(a)', check=check)

    def test_equality_substitution(self: Self) -> None:
        """Substitute equals in formulas."""
        ok, _ = execute(
            BASE + 'axioms:\n  same: a = b\n  info: A(a)\ntheorems:\n  replace: A(b)',
        )
        assert ok
        ok, out = execute(BASE + 'theorems:\n  distinct: a != b')
        assert not ok
        assert 'UNKNOWN' in out

    def test_precedence_and_aliases(self: Self) -> None:
        """Check operator precedence and aliases."""
        ok, _ = execute(
            BASE
            + """theorems:
  scope: forall ?x. (A(?x) implies B(?x)) iff (not A(?x) or B(?x))
  precedence: (A(a) or B(a) and A(a)) <=> A(a)
  right_assoc: A(a) -> B(a) -> A(a)
  duality: (¬∃ ?x. A(?x)) ↔ (∀ ?x. ¬A(?x))
  neq: (a ≠ b) ⇔ ¬(a = b)
""",
        )
        assert ok

    @pytest.mark.parametrize(
        'expr',
        [
            'A(?x)',
            'A(z)',
            '∀ ?x. ∃ ?x. A(?x)',
            'a = true',
            'B(a))',
            'A(a) and',
            'A(a) $ B(a)',
            'exists x. A(x)',
            'A(a,b)',
        ],
    )
    def test_malformed(
        self: Self,
        expr: str,
    ) -> None:
        """
        Reject incomplete formulas.

        Parameters
        ----------
        expr : str
            Input for this case.
        """
        with pytest.raises(ValueError, match='line'):
            parse(BASE + 'theorems:\n  bad: ' + expr)

    def test_fresh_definitions(self: Self) -> None:
        """Check fresh definition names."""
        for expr in ['A(?x): B(?x)', 'D(?x): D(?x)', 'D(?x): A(?y)']:
            with pytest.raises(ValueError):
                parse(BASE + 'definitions:\n  ' + expr)

    def test_defined_query(self: Self) -> None:
        """Query a defined predicate."""
        ok, out = execute(
            BASE
            + """definitions:
  D(?x): A(?x) ∨ B(?x)
  E(?x): D(?x) ∧ ¬B(?x)
axioms:
  premise: A(a) ∧ ¬B(a)
queries:
  named:
    select: ?x
    where: ?x is_a E
""",
        )
        assert ok
        assert 'Logic.a\n(1 rows)' in out

    def test_imports(
        self: Self,
        module_path: Path,
    ) -> None:
        """
        Resolve imported formula symbols.

        Parameters
        ----------
        module_path : Path
            Root file used to resolve sibling imports.
        """
        (module_path.parent / 'lib.model').write_text(
            BASE
            + """definitions:
  D(?x): A(?x) ∨ B(?x)
axioms:
  one: A(a)
lemmas:
  unproved: A(b)
""",
            encoding='utf-8',
        )
        ok, out = execute(
            """ontology: Root
version: 1
imports:
  lib: lib.model
theorems:
  imported: lib.D(lib.a)
  unsupported: lib.A(lib.b)
""",
            module_path,
        )
        assert not ok
        assert 'PROVED theorem Root.imported' in out
        assert 'UNKNOWN theorem Root.unsupported' in out

    def test_old_style(
        self: Self,
        table_layout: bool,
    ) -> None:
        """
        Read earlier formula syntax.

        Parameters
        ----------
        table_layout : bool
            Serialize tables when true and blocks otherwise.
        """
        src = (
            BASE
            + """is_a:
  A: B
theorems:
  old:
    given: ?x is_a A
    prove: ?x is_a B
"""
        )
        original = parse(src)
        formatted = serialize(original, table_layout)
        assert dump_ir(original) == dump_ir(parse(formatted))
        assert execute(formatted)[0]

    def test_validation_mode(self: Self) -> None:
        """Separate validation from proving."""
        ok, out = execute(BASE + 'theorems:\n  missing: A(a)', check=True)
        assert ok
        assert 'PROVED' not in out

    def test_ground_proof_and_attributes(self: Self) -> None:
        """Check ground proofs with attributes."""
        source = (
            BASE
            + """attributes:
  size:
    domain: A
    range: PositiveInteger
axioms:
  value: size(a, 7)
proofs:
  - a is_a A
  - a has_a size 7
theorems:
  membership: a is_a A
  measurement: a has_a size 7
"""
        )
        ok, out = execute(source)
        assert ok
        assert out.count('PROVED') == 4
        legacy = source.replace('version: 1', compatibility_header(4))
        with pytest.raises(ValueError, match='expected PositiveInteger, found 0'):
            parse(
                legacy.replace(
                    'measurement: a has_a size 7',
                    'measurement: a has_a size 0',
                ),
            )


# !SECTION
