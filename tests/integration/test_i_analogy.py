"""
:mod:`tests.integration.test_i_analogy` module.

Test structural mappings between theories.

Notes
-----
Check tied suggestions, pinned mappings, and the generated transfer overlay.
"""

from collections.abc import Callable
from pathlib import Path
from typing import Self

import pytest

from modellang_core import analogy
from modellang_core.analogy import (
    suggest_analogies,
    transfer_analogy,
    verify_analogy,
)
from modellang_core.storage.database import Database
from modellang_core.syntax import parse
from tests import EXAMPLES
from tests.support import checked_field
from tests.support.cli import cli_error, cli_output, invoke_json
from tests.support.headers import compatibility_header
from tests.support.subtests import SubtestSuite
from tests.support.workspace import FileSuite

# SECTION: CONSTANTS


read_plan: Callable[[Path], tuple[dict[str, object], Path]] = analogy.read_plan
ANALOGY_DIR = EXAMPLES / 'analogy'
ECOLOGY = ANALOGY_DIR / 'ecology.model'
EDUCATION = ANALOGY_DIR / 'education.model'
PLAN = ANALOGY_DIR / 'transfer.model'
TARGET = EDUCATION.read_text(encoding='utf-8')
PLAN_TEXT = PLAN.read_text(encoding='utf-8')
IDENTITY = {'A': 'A', 'B': 'B'}
INCLUSION = 'theorems:\n  claim: ∀ ?x. A(?x) ⇒ B(?x)\n'
MAPPING = dict(
    Habitat='School',
    Meadow='Academy',
    Oak='Ada',
    Organism='Person',
    Plant='Student',
    Tree='Graduate',
    grows_in='studies_at',
)


# !SECTION


# SECTION: TESTS


class TestAnalogy(FileSuite, SubtestSuite):
    """Exercise structural mappings between theories."""

    filename = 'example.model'

    def pair(
        self: Self,
        src: str = '',
        dst: str = '',
    ) -> tuple[Path, Path]:
        """
        Create source and target files with the same language header.

        Parameters
        ----------
        src : str, optional
            Source text to interpret.
        dst : str, optional
            Declarations for the target theory.

        Returns
        -------
        tuple
            Source and target paths in that order.
        """
        header = 'ontology: Shared\nversion: 1\nclasses:\n  A\n  B\n'
        left, right = self.root / 'left.model', self.root / 'right.model'
        left.write_text(header + src, encoding='utf-8')
        right.write_text(header + dst, encoding='utf-8')
        return left, right

    def test_attribute(self: Self) -> None:
        """Map attributes between theories."""
        sig = 'attributes:\n  size:\n    domain: A\n    range: PositiveInteger\n'
        a, b = self.pair(sig, sig.replace('PositiveInteger', 'Boolean'))
        with pytest.raises(ValueError, match='incompatible attribute types'):
            verify_analogy(a, b, IDENTITY | {'size': 'size'})

    def test_attribute_transfer(self: Self) -> None:
        """Match typed attributes and preserve Boolean property values."""
        source = (
            'attributes:\n  active:\n    domain: A\n    range: Boolean\n'
            'instances:\n  Ada: A\nproperties:\n  Ada:\n    active: true\n'
        )
        a, b = self.pair(source, source.replace('active', 'enrolled'))
        result = suggest_analogies(a, b, pins=IDENTITY)
        mapping = checked_field(result, 'candidates', list)[0]['map']
        assert mapping['active'] == 'enrolled'
        assert verify_analogy(a, b, mapping)['status'] == 'VERIFIED'

    def test_bad_mapping(self: Self) -> None:
        """Reject incompatible mappings."""
        for mapping, reason in [
            (MAPPING | {'Tree': 'School'}, 'injective'),
            (MAPPING | {'Tree': 'Ada'}, 'injective'),
            (MAPPING | {'Tree': 'Ada', 'Oak': 'Graduate'}, 'incompatible symbol kinds'),
            (MAPPING | {'Tree': 'Missing'}, 'unknown symbol Education.Missing'),
            (MAPPING | {'X': 'School'}, 'unknown symbol Ecology.X'),
            ({}, 'unmapped symbols'),
        ]:
            with self.subtests.test(mapping=mapping):
                with pytest.raises(ValueError) as error:
                    verify_analogy(ECOLOGY, EDUCATION, mapping)
                assert reason in str(error.value)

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

    def test_best(self: Self) -> None:
        """Rank structural matches."""
        result = suggest_analogies(ECOLOGY, EDUCATION)
        assert result['best_ties'] == 1
        best = checked_field(result, 'candidates', list)[0]
        assert best['map'] == MAPPING
        assert (best['matched'], best['features']) == (6, 6)

    def test_boolean_transfer(self: Self) -> None:
        """Recheck XOR and Boolean literals after exporting a renamed claim."""
        a, b = self.pair('theorems:\n  flip: ∀ ?x. (A(?x) ⊕ true) ⇔ (¬A(?x) ∨ false)\n')
        mapping = {'A': 'B', 'B': 'A'}
        plan = analogy.plan_text(a, b, mapping, self.path)
        self.path.write_text(plan, encoding='utf-8')
        text = transfer_analogy(self.path)
        assert 'domain.B(?x) ⊕ true' in text
        assert '¬domain.B(?x) ∨ false' in text

    def test_boolean_transfer_blocked(self: Self) -> None:
        """Keep a refuted exclusive disjunction out of the export."""
        pair = self.pair('theorems:\n  wrong: ∀ ?x. A(?x) ⊕ A(?x)\n')
        report = verify_analogy(*pair, IDENTITY)
        assert report['status'] == 'BLOCKED'
        (claim,) = checked_field(report, 'transfers', list)
        assert claim['target_check']['status'] == 'REFUTED'

    def test_contradiction(self: Self) -> None:
        """Detect contradictory assumptions."""
        source = TARGET + 'axioms:\n  deny: ¬Student(Ada)\n'
        self.path.write_text(source, encoding='utf-8')
        with pytest.raises(ValueError, match='inconsistent premises'):
            verify_analogy(ECOLOGY, self.path, MAPPING)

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

    def test_escape(self: Self) -> None:
        """Check path and identifier boundaries."""
        (self.root / ECOLOGY.name).symlink_to(ECOLOGY)
        self.path.write_text(PLAN_TEXT, encoding='utf-8')
        with pytest.raises(ValueError, match='inside the plan directory'):
            read_plan(self.path)

    def test_first_order_requirement(self: Self) -> None:
        """Reject an endpoint without first-order formula support."""
        self.path.write_text(
            f'ontology: Simple\n{compatibility_header(3)}\nclasses:\n  - A\n',
            encoding='utf-8',
        )
        with pytest.raises(ValueError, match='requires a first-order ontology'):
            suggest_analogies(self.path, EDUCATION)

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

    def test_limit(self: Self) -> None:
        """Reject invalid limits before slicing the search results."""
        for limit in (True, 0, 21):
            with pytest.raises(ValueError, match='limit must be 1 through 20'):
                suggest_analogies(ECOLOGY, EDUCATION, limit=limit)

    def test_missing(self: Self) -> None:
        """Handle missing mapping entries."""
        partial = ANALOGY_DIR / 'partial.model'
        r, _ = read_plan(partial)
        args = ('analogy', 'verify', partial, '--json')
        assert invoke_json(dict, *args, expected=1) == r
        assert r['mapping_status'] == 'UNVERIFIED'
        assert [
            t['target_check']['status'] for t in checked_field(r, 'transfers', list)
        ] == ['UNKNOWN'] * 2
        with pytest.raises(ValueError, match='transfer blocked'):
            transfer_analogy(partial)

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

    def test_overlay(self: Self) -> None:
        """Compare the transfer overlay with the example."""
        assert (
            cli_output('analogy', 'transfer', PLAN)
            == transfer_analogy(PLAN)
            == (ANALOGY_DIR / 'translated.model').read_text(encoding='utf-8')
        )

    def test_pin(self: Self) -> None:
        """Respect pinned symbol pairs."""
        args = ('analogy', 'suggest', ECOLOGY, EDUCATION, '--pin', 'Plant=Person')
        result = suggest_analogies(ECOLOGY, EDUCATION, pins={'Plant': 'Person'})
        assert invoke_json(dict, *args) == result
        candidates = checked_field(result, 'candidates', list)
        assert candidates and all(c['map']['Plant'] == 'Person' for c in candidates)
        assert 'unique --pin' in cli_error(*args, '--pin', 'Plant=Student')
        assert '--rank requires' in cli_error(*args, '--rank', '1')

    def test_rule(self: Self) -> None:
        """Translate a rule through the mapping."""
        rule = 'rules:\n  inclusion: ?x is_a A ⇒ ?x is_a B\n'
        pair = self.pair(rule, rule.replace('?x', '?y'))
        assert verify_analogy(*pair, IDENTITY)['status'] == 'VERIFIED'
        assert verify_analogy(*self.pair(rule), IDENTITY)['status'] == 'BLOCKED'

    def test_same_file(self: Self) -> None:
        """Check mappings within one file."""
        with pytest.raises(ValueError, match='independent ontology files'):
            suggest_analogies(ECOLOGY, ECOLOGY)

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

    def test_ties(self: Self) -> None:
        """Resolve equal scores deterministically."""
        a, b = self.pair()
        assert suggest_analogies(a, b, limit=1)['best_ties'] == 2
        out = self.root / 'plan.model'
        args = ('analogy', 'suggest', a, b, '-o', out)
        assert 'multiple best candidates' in cli_error(*args)
        assert 'rank outside' in cli_error(*args, '--rank', '0')
        assert not out.exists()
        assert cli_output(*args, '--rank', '2') == ''
        saved = out.read_bytes()
        cli_error(*args, '--rank', '1')
        assert out.read_bytes() == saved
        assert read_plan(out)[0]['status'] == 'VERIFIED'
        with pytest.raises(ValueError, match='no source theorems'):
            transfer_analogy(out)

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
