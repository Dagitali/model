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


class TestPropositions:
    """Exercise Boolean entailment without introducing any individuals."""

    header = 'ontology: Logic\nversion: 1\npropositions:\n  - P\n  - Q\n'

    @pytest.mark.parametrize('p', [False, True])
    @pytest.mark.parametrize('q', [False, True])
    def test_connectives(
        self: Self,
        p: bool,
        q: bool,
    ) -> None:
        """
        Compare each connective with its Python truth function.

        Parameters
        ----------
        p, q : bool
            Values fixed by the two independent premises.
        """
        premises = (
            f'axioms:\n  left: P iff {str(p).lower()}\n  right: Q iff {str(q).lower()}'
        )
        expected = {
            'not P': not p,
            'P and Q': p and q,
            'P or Q': p or q,
            'P XOR Q': p != q,
            'P ⊕ Q': p != q,
            'P implies Q': not p or q,
            'P equivalent Q': p == q,
        }
        goals = '\n'.join(
            f'  case_{i}: ({expr}) ⇔ {str(value).lower()}'
            for i, (expr, value) in enumerate(expected.items())
        )
        ok, out = execute(f'{self.header}{premises}\ntheorems:\n{goals}')
        assert ok, out
        assert out.count('PROVED theorem') == len(expected)

    def test_converse(self: Self) -> None:
        """Leave P open when Q and the implication alone are known."""
        ok, out = execute(
            self.header
            + 'axioms:\n  given: Q ∧ (P → Q)\ntheorems:\n  converse: P\n  opposite: ¬Q',
        )
        assert not ok
        assert 'UNKNOWN theorem Logic.converse' in out
        assert 'REFUTED theorem Logic.opposite' in out

    @pytest.mark.parametrize('premise', ['false', '¬Q', 'P xor Q'])
    def test_inconsistent(
        self: Self,
        premise: str,
    ) -> None:
        """
        Reject contradictions even before executing proof requests.

        Parameters
        ----------
        premise : str
            Assertion inconsistent with modus ponens.
        """
        with pytest.raises(ValueError, match='inconsistent premises'):
            execute(
                self.header + f'axioms:\n  p: P\n  rule: P -> Q\n  conflict: {premise}',
                check=True,
            )

    @pytest.mark.parametrize(
        ('body', 'error'),
        [
            ('  - P', 'duplicate declaration P'),
            ('  - true', 'reserved proposition name true'),
            ('  - xor', 'reserved proposition name xor'),
            ('  R', 'use - Name'),
            (
                'axioms:\n  bad: P → R',
                'line 7: R: expected proposition, found undeclared',
            ),
            (
                'lemmas:\n  bad: not R',
                'line 7: R: expected proposition, found undeclared',
            ),
            ('theorems:\n  bad: P xor', 'line 7: expected expression'),
        ],
    )
    def test_invalid(
        self: Self,
        body: str,
        error: str,
    ) -> None:
        """
        Diagnose bad declarations and operands at their source.

        Parameters
        ----------
        body : str
            Additional declaration or invalid formula.
        error : str
            Expected diagnostic fragment.
        """
        with pytest.raises(ValueError, match=error):
            parse(self.header + body)

    def test_mixed(self: Self) -> None:
        """Combine a proposition with a quantified first-order axiom."""
        ok, out = run_logic("""propositions:
  - P
axioms:
  condition: P
  rule: P implies (forall ?x. A(?x))
theorems:
  result: A(a)
""")
        assert ok, out
        assert 'PROVED theorem Logic.result' in out

    @serialization_layouts
    def test_modus_ponens(
        self: Self,
        table_layout: bool,
    ) -> None:
        """
        Preserve named premises and prove Q after serialization.

        Parameters
        ----------
        table_layout : bool
            Serialize tables when true and blocks otherwise.
        """
        src = (EXAMPLES / 'logic/propositions.model').read_text(encoding='utf8')
        original = parse(src)
        formatted = serialize(original, table_layout)
        assert dump_ir(parse(formatted)) == dump_ir(original)
        ok, out = execute(formatted)
        assert ok, out
        assert 'PROVED theorem ModusPonens.conclusion' in out
        assert 'axiom ModusPonens.premise' in out
        assert 'axiom ModusPonens.implication' in out

    def test_precedence(self: Self) -> None:
        """Bind conjunction before XOR and XOR before inclusive OR."""
        ok, out = execute(
            self.header
            + """theorems:
  grouped: P or Q xor P and not Q iff (P ∨ (Q ⊕ (P ∧ ¬Q)))
  conditional: P -> Q -> P
""",
        )
        assert ok, out


class TestFirstOrderLogic:
    """Exercise first-order entailment and counterexamples."""

    def test_contradiction(self: Self) -> None:
        """Reject contradictory premises."""
        for check in (True, False):
            with pytest.raises(ValueError, match='inconsistent premises'):
                run_logic('axioms:\n  pos: A(a)\n  neg: not A(a)', check=check)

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

    def test_equality_substitution(self: Self) -> None:
        """Substitute equals in formulas."""
        ok, _ = run_logic(
            'axioms:\n  same: a = b\n  info: A(a)\ntheorems:\n  replace: A(b)',
        )
        assert ok
        ok, out = run_logic('theorems:\n  distinct: a != b')
        assert not ok
        assert 'UNKNOWN' in out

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

    def test_unnamed_witness(self: Self) -> None:
        """Allow an unnamed existential witness."""
        path = EXAMPLES / 'logic/mentors.model'
        ok, out = execute(path.read_text(encoding='utf-8'))
        assert ok
        assert 'PROVED theorem Mentors.two_people' in out
        assert '?s\nMentors.Ada' in out

    def test_validation_mode(self: Self) -> None:
        """Separate validation from proving."""
        ok, out = run_logic('theorems:\n  missing: A(a)', check=True)
        assert ok
        assert 'PROVED' not in out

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

    def test_proposition_imports(self: Self) -> None:
        """Distinguish imported and local propositions with the same name."""
        (self.root / 'lib.model').write_text(
            'ontology: Lib\nversion: 1\npropositions:\n  - P\naxioms:\n  given: P\n',
            encoding='utf8',
        )
        ok, out = execute(
            """ontology: Root
version: 1
imports:
  lib: lib.model
propositions:
  - P
axioms:
  local: not P
theorems:
  distinct: lib.P xor P
""",
            self.path,
        )
        assert ok, out
        assert 'PROVED theorem Root.distinct' in out


@InvalidInputSuite.cases(
    [
        ('A(?x): B(?x)', 'fresh class'),
        ('D(?x): D(?x)', 'undeclared name'),
        ('D(?x): A(?y)', 'free variable'),
    ],
)
class TestInvalidDefinitions(InvalidInputSuite):
    """Require fresh predicates and bound variables in definitions."""

    prefix = BASE + 'definitions:\n  '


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


# !SECTION
