"""
:mod:`tests.unit.test_u_formulas` module.

Test first-order entailment and counterexamples.

Notes
-----
Include unnamed witnesses and cases where a lemma fails.
"""

from functools import partial
from typing import Self

import pytest

from modellang_core.syntax import dump_ir, parse, serialize
from tests import EXAMPLES
from tests.support import InvalidInputSuite
from tests.support.cli import execute
from tests.support.headers import compatibility_header
from tests.support.workspace import ModuleSuite
from tests.unit import serialization_layouts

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


run_logic = partial(execute, header=BASE)


# !SECTION


# SECTION: TESTS


class TestFirstOrderLogic:
    """Exercise first-order entailment and counterexamples."""

    def test_unnamed_witness(self: Self) -> None:
        """Allow an unnamed existential witness."""
        path = EXAMPLES / 'logic/mentors.model'
        ok, out = execute(path.read_text(encoding='utf-8'))
        assert ok
        assert 'PROVED theorem Mentors.two_people' in out
        assert '?s\nMentors.Ada' in out

    def test_no_domain_closure(self: Self) -> None:
        """Avoid closing the domain over named individuals."""
        ok, out = run_logic(
            'axioms:\n  all_named: A(a) ∧ A(b)\ntheorems:\n  everyone: ∀ ?x. A(?x)',
        )
        assert not ok
        assert 'UNKNOWN theorem' in out

    def test_outcomes_and_failed_lemma(self: Self) -> None:
        """Preserve verdicts when a lemma fails."""
        ok, out = run_logic("""axioms:
  no: ¬A(a)
lemmas:
  unsupported: B(a)
theorems:
  no_leak: B(a)
  bad: A(a)
  good: ¬A(a)
""")
        assert not ok
        assert 'UNKNOWN theorem Logic.no_leak' in out
        assert 'REFUTED theorem Logic.bad' in out
        assert 'PROVED theorem Logic.good' in out

    def test_contradiction(self: Self) -> None:
        """Reject contradictory premises."""
        for check in (True, False):
            with pytest.raises(ValueError, match='inconsistent premises'):
                run_logic('axioms:\n  pos: A(a)\n  neg: not A(a)', check=check)

    def test_equality_substitution(self: Self) -> None:
        """Substitute equals in formulas."""
        ok, _ = run_logic(
            'axioms:\n  same: a = b\n  info: A(a)\ntheorems:\n  replace: A(b)',
        )
        assert ok
        ok, out = run_logic('theorems:\n  distinct: a != b')
        assert not ok
        assert 'UNKNOWN' in out

    def test_precedence_and_aliases(self: Self) -> None:
        """Check operator precedence and aliases."""
        ok, _ = run_logic("""theorems:
  scope: forall ?x. (A(?x) implies B(?x)) iff (not A(?x) or B(?x))
  precedence: (A(a) or B(a) and A(a)) <=> A(a)
  right_assoc: A(a) -> B(a) -> A(a)
  duality: (¬∃ ?x. A(?x)) ↔ (∀ ?x. ¬A(?x))
  neq: (a ≠ b) ⇔ ¬(a = b)
""")
        assert ok

    def test_fresh_definitions(self: Self) -> None:
        """Check fresh definition names."""
        for expr, reason in [
            ('A(?x): B(?x)', 'fresh class'),
            ('D(?x): D(?x)', 'undeclared name'),
            ('D(?x): A(?y)', 'free variable'),
        ]:
            with pytest.raises(ValueError, match=reason):
                parse(BASE + 'definitions:\n  ' + expr)

    def test_defined_query(self: Self) -> None:
        """Query a defined predicate."""
        ok, out = run_logic("""definitions:
  D(?x): A(?x) ∨ B(?x)
  E(?x): D(?x) ∧ ¬B(?x)
axioms:
  premise: A(a) ∧ ¬B(a)
queries:
  named:
    select: ?x
    where: ?x is_a E
""")
        assert ok
        assert 'Logic.a\n(1 rows)' in out

    @serialization_layouts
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
        src = f"""{BASE}is_a:
  A: B
theorems:
  old:
    given: ?x is_a A
    prove: ?x is_a B
"""
        original = parse(src)
        formatted = serialize(original, table_layout)
        assert dump_ir(original) == dump_ir(parse(formatted))
        assert execute(formatted)[0]

    def test_validation_mode(self: Self) -> None:
        """Separate validation from proving."""
        ok, out = run_logic('theorems:\n  missing: A(a)', check=True)
        assert ok
        assert 'PROVED' not in out

    def test_ground_proof_and_attributes(self: Self) -> None:
        """Check ground proofs with attributes."""
        source = f"""{BASE}attributes:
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
        ok, out = execute(source)
        assert ok
        assert out.count('PROVED') == 4
        legacy = source.replace('version: 1', compatibility_header(4))
        invalid = legacy.replace(
            'measurement: a has_a size 7',
            'measurement: a has_a size 0',
        )
        with pytest.raises(ValueError, match='expected PositiveInteger, found 0'):
            parse(invalid)


class TestFormulaImports(ModuleSuite):
    """Resolve first-order formulas across module boundaries."""

    def test_imports(self: Self) -> None:
        """Resolve imported formula symbols."""
        (self.root / 'lib.model').write_text(
            f"""{BASE}definitions:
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
            self.path,
        )
        assert not ok
        assert 'PROVED theorem Root.imported' in out
        assert 'UNKNOWN theorem Root.unsupported' in out


@InvalidInputSuite.cases(
    [
        ('A(?x)', 'line 10: free variable'),
        ('A(z)', 'line 10: z: expected math'),
        ('∀ ?x. ∃ ?x. A(?x)', 'line 10: specify a numeric type'),
        ('a = true', 'line 10: a: expected math'),
        ('B(a))', 'line 10: a: expected math'),
        ('A(a) and', 'line 10: a: expected math'),
        ('A(a) $ B(a)', 'line 10: invalid mathematical expression'),
        ('exists x. A(x)', 'line 10: expected a fresh quantified variable'),
        ('A(a,b)', 'line 10: a: expected math'),
    ],
)
class TestInvalidFormulas(InvalidInputSuite):
    """Reject incomplete formulas."""

    prefix = BASE + 'theorems:\n  bad: '
    parse_input = staticmethod(parse)


# !SECTION
