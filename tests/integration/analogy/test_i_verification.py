"""
:mod:`tests.integration.analogy.test_i_verification` module.

Check analogy verification behavior across theories.
"""

from typing import Self

import pytest

from modellang_core.analogy import verify_analogy
from modellang_core.analogy.verification import read_plan
from modellang_core.language.syntax import parse
from modellang_core.storage.database import Database
from tests.support import checked_field
from tests.support.analogy import (
    ANALOGY_DIR,
    ECOLOGY,
    EDUCATION,
    IDENTITY,
    INCLUSION,
    MAPPING,
    PLAN,
    PLAN_TEXT,
    TARGET,
    AnalogySuite,
)
from tests.support.cli import cli_output, invoke_json
from tests.support.headers import compatibility_header

# SECTION: TESTS


class TestVerification(AnalogySuite):
    """Exercise structural mappings between theories."""

    def test_bad_plan(self: Self) -> None:
        """Reject an ordinary ontology where a comparison plan is required."""
        with pytest.raises(ValueError, match='expected a standalone analogy plan'):
            read_plan(ECOLOGY)

    def test_bad_selection(self: Self) -> None:
        """Reject an invalid claim selection."""
        for names in [['missing'], ['rooted', 'rooted']]:
            with pytest.raises(ValueError, match='unknown or duplicate source theorem'):
                verify_analogy(ECOLOGY, EDUCATION, MAPPING, theorems=names)

    def test_baseless_plan(self: Self) -> None:
        """Require a location for resolving relative plan endpoints."""
        with pytest.raises(ValueError, match='require an input file path'):
            parse(PLAN_TEXT)

    def test_definition(self: Self) -> None:
        """Check mapped definitions."""
        definition = 'definitions:\n  Both(?x): A(?x) ∧ B(?x)\n'
        a, b = self.pair(definition, definition.replace('∧', '∨'))
        report = verify_analogy(a, b, IDENTITY | {'Both': 'Both'})
        assert report['status'] == 'BLOCKED'

    def test_direction(self: Self) -> None:
        """Preserve transfer direction."""
        swapped = MAPPING | dict(Oak='Academy', Meadow='Ada')
        assert verify_analogy(ECOLOGY, EDUCATION, swapped)['status'] == 'BLOCKED'

    def test_equality(self: Self) -> None:
        """Check equality and inequality without assuming an implication."""
        claims = 'theorems:\n  equal: ∀ ?x. ?x = ?x\n  unequal: ∀ ?x. ?x ≠ ?x\n'
        report = verify_analogy(*self.pair(claims), IDENTITY)
        transfers = checked_field(report, 'transfers', list)
        by_name = {item['name']: item for item in transfers}
        assert by_name['equal']['status'] == 'TRANSFERRED'
        assert by_name['equal']['target_check']['antecedent'] == 'not applicable'
        assert by_name['unequal']['status'] == 'BLOCKED'
        assert by_name['unequal']['target_check']['status'] == 'REFUTED'

    def test_gate(self: Self) -> None:
        """Enforce analogy prerequisites."""
        legacy = PLAN_TEXT.replace('version: 1', compatibility_header(26))
        self.path.write_text(legacy, encoding='utf-8')
        with pytest.raises(ValueError, match='unknown section analogy'):
            read_plan(self.path)

    def test_history(self: Self) -> None:
        """Check mappings across stored revisions."""
        with Database(':memory:') as db:
            for p in [ANALOGY_DIR / 'partial.model', PLAN]:
                db.load(p.read_text(encoding='utf-8'), p)
            assert db.analogy('EcologyEducation', at=1)['status'] == 'BLOCKED'
            assert db.analogy('EcologyEducation')['status'] == 'VERIFIED'

    def test_indirect(self: Self) -> None:
        """Check indirect consequences of a mapping."""
        chain = TARGET.replace(
            '    Student:\n      Graduate',
            '    Trainee:\n      Student:\n        Graduate',
        )
        assert chain != TARGET
        self.path.write_text(chain, encoding='utf-8')
        assert verify_analogy(ECOLOGY, self.path, MAPPING)['status'] == 'VERIFIED'

    def test_no_leakage(self: Self) -> None:
        """Keep source premises out of the target proof."""
        axiom = 'axioms:\n  inclusion: ∀ ?x. A(?x) ⇒ B(?x)\n'
        source = axiom + INCLUSION
        report = verify_analogy(*self.pair(source, INCLUSION), IDENTITY)
        (transfer,) = checked_field(report, 'transfers', list)
        assert transfer['target_check']['status'] == 'UNKNOWN'
        assert report['mapping_status'] == 'UNVERIFIED'

        report = verify_analogy(*self.pair(INCLUSION, axiom), IDENTITY)
        assert report['mapping_status'] == 'VERIFIED'
        assert report['status'] == 'BLOCKED'

    def test_rule(self: Self) -> None:
        """Translate a rule through the mapping."""
        rule = 'rules:\n  inclusion: ?x is_a A ⇒ ?x is_a B\n'
        pair = self.pair(rule, rule.replace('?x', '?y'))
        assert verify_analogy(*pair, IDENTITY)['status'] == 'VERIFIED'
        assert verify_analogy(*self.pair(rule), IDENTITY)['status'] == 'BLOCKED'

    def test_signature(self: Self) -> None:
        """Check signature compatibility."""
        broader = TARGET.replace('domain: Student', 'domain: Person')
        self.path.write_text(broader, encoding='utf-8')
        r = verify_analogy(ECOLOGY, self.path, MAPPING, theorems=['living_tree'])
        (transfer,) = checked_field(r, 'transfers', list)
        assert transfer['target_check']['status'] == 'PROVED'
        assert r['status'] == 'BLOCKED'

    def test_subset(self: Self) -> None:
        """Check a selected subset of claims."""
        r = verify_analogy(ECOLOGY, EDUCATION, MAPPING, theorems=['rooted'])
        assert [t['name'] for t in checked_field(r, 'transfers', list)] == ['rooted']

    def test_vacuity(self: Self) -> None:
        """Identify vacuous implications."""
        empty = 'axioms:\n  empty: ∀ ?x. ¬A(?x)\n'
        report = verify_analogy(*self.pair(empty + INCLUSION, empty), IDENTITY)
        (transfer,) = checked_field(report, 'transfers', list)
        assert transfer['target_check']['antecedent'] == 'impossible'
        assert report['status'] == 'BLOCKED'

    def test_verify(self: Self) -> None:
        """Verify a proposed mapping."""
        r, _ = read_plan(PLAN)
        assert invoke_json(dict, 'analogy', 'verify', PLAN, '--json') == r
        assert 'VERIFIED mapping' in cli_output('analogy', 'verify', PLAN)
        assert r['status'] == 'VERIFIED'
        transfers = checked_field(r, 'transfers', list)
        assert [t['status'] for t in transfers] == ['TRANSFERRED'] * 2


# !SECTION
