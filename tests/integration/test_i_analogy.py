"""
:mod:`tests.integration.test_i_analogy` module.

Test structural mappings between theories.

Notes
-----
Check tied suggestions, pinned mappings and the generated transfer overlay.
"""

import io
from contextlib import redirect_stderr
from pathlib import Path
from typing import Self

import pytest

from modellang_core.analogy import (
    command,
    read_plan,
    suggest_analogies,
    transfer_analogy,
    verify_analogy,
)
from modellang_core.database import Database
from tests.support.headers import compatibility_header

# SECTION: CONSTANTS


D = Path(__file__).resolve().parents[2] / 'examples/analogy'
A, B, P = D / 'ecology.model', D / 'education.model', D / 'transfer.model'
M = dict(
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


class TestAnalogy:
    """Exercise structural mappings between theories."""

    @pytest.fixture(autouse=True)
    def prepare_workspace(
        self: Self,
        tmp_path: Path,
    ) -> None:
        """
        Prepare an isolated directory for the two theories.

        Parameters
        ----------
        tmp_path : Path
            Isolated workspace for this test.
        """
        self.root = tmp_path

    def write(
        self: Self,
        name: str,
        text: str,
    ) -> Path:
        """
        Write a theory to the temporary project.

        Parameters
        ----------
        name : str
            Identifier to look up or declare.
        text : str
            Source text to interpret.

        Returns
        -------
        Path
            Written file path.
        """
        path = self.root / (name + '.model')
        path.write_text(text)
        return path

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
        return self.write('left', header + src), self.write('right', header + dst)

    def test_best(self: Self) -> None:
        """Rank structural matches."""
        result = suggest_analogies(A, B)
        assert result['best_ties'] == 1
        best = result['candidates'][0]
        assert best['map'] == M
        assert (best['matched'], best['features']) == (6, 6)

    def test_pin(self: Self) -> None:
        """Respect pinned symbol pairs."""
        for item in suggest_analogies(A, B, pins={'Plant': 'Person'})['candidates']:
            assert item['map']['Plant'] == 'Person'

    def test_bad_mapping(self: Self) -> None:
        """Reject incompatible mappings."""
        for changes in (
            {'Tree': 'School'},
            {'Tree': 'Ada'},
            {'Tree': 'Missing'},
            {'X': 'School'},
        ):
            with pytest.raises(ValueError):
                verify_analogy(A, B, M | changes)
        with pytest.raises(ValueError):
            verify_analogy(A, B, {})

    def test_same_file(self: Self) -> None:
        """Check mappings within one file."""
        with pytest.raises(ValueError):
            suggest_analogies(A, A)

    def test_ties(self: Self) -> None:
        """Resolve equal scores deterministically."""
        a, b = self.pair()
        assert suggest_analogies(a, b, limit=1)['best_ties'] == 2
        out = self.root / 'plan.model'
        args = ['suggest', str(a), str(b), '-o', str(out)]
        with redirect_stderr(io.StringIO()):
            assert command(args) == 2
            assert not out.exists()
            assert command(args + ['--rank', '2']) == 0
            assert command(args + ['--rank', '1']) == 2
        assert read_plan(out)[0]['status'] == 'VERIFIED'
        with pytest.raises(ValueError):
            transfer_analogy(out)

    def test_verify(self: Self) -> None:
        """Verify a proposed mapping."""
        r, _ = read_plan(P)
        assert r['status'] == 'VERIFIED'
        assert [t['status'] for t in r['transfers']] == ['TRANSFERRED'] * 2

    def test_subset(self: Self) -> None:
        """Check a selected subset of claims."""
        r = verify_analogy(A, B, M, theorems=['rooted'])
        assert [t['name'] for t in r['transfers']] == ['rooted']

    def test_bad_selection(self: Self) -> None:
        """Reject an invalid claim selection."""
        for names in [['missing'], ['rooted', 'rooted']]:
            with pytest.raises(ValueError):
                verify_analogy(A, B, M, theorems=names)

    def test_overlay(self: Self) -> None:
        """Compare the transfer overlay with the example."""
        assert transfer_analogy(P) == (D / 'translated.model').read_text()

    def test_missing(self: Self) -> None:
        """Handle missing mapping entries."""
        r, _ = read_plan(D / 'partial.model')
        assert r['mapping_status'] == 'UNVERIFIED'
        assert [t['target_check']['status'] for t in r['transfers']] == ['UNKNOWN'] * 2
        with pytest.raises(ValueError):
            transfer_analogy(D / 'partial.model')

    def test_signature(self: Self) -> None:
        """Check signature compatibility."""
        b = self.write(
            'broader',
            B.read_text().replace('domain: Student', 'domain: Person'),
        )
        r = verify_analogy(A, b, M, theorems=['living_tree'])
        assert r['transfers'][0]['target_check']['status'] == 'PROVED'
        assert r['status'] == 'BLOCKED'

    def test_indirect(self: Self) -> None:
        """Check indirect consequences of a mapping."""
        b = self.write(
            'chain',
            B.read_text().replace(
                '    Student:\n      Graduate',
                '    Trainee:\n      Student:\n        Graduate',
            ),
        )
        assert verify_analogy(A, b, M)['status'] == 'VERIFIED'

    def test_direction(self: Self) -> None:
        """Preserve transfer direction."""
        assert (
            verify_analogy(A, B, M | dict(Oak='Academy', Meadow='Ada'))['status']
            == 'BLOCKED'
        )

    def test_no_leakage(self: Self) -> None:
        """Keep source premises out of the target proof."""
        goal = 'theorems:\n  claim: ∀ ?x. A(?x) ⇒ B(?x)\n'
        ax = 'axioms:\n  inclusion: ∀ ?x. A(?x) ⇒ B(?x)\n'
        a, b = self.pair(ax + goal, goal)
        r = verify_analogy(a, b, dict(A='A', B='B'))
        assert r['transfers'][0]['target_check']['status'] == 'UNKNOWN'
        assert r['mapping_status'] == 'UNVERIFIED'
        a, b = self.pair(goal, ax)
        r = verify_analogy(a, b, dict(A='A', B='B'))
        assert r['mapping_status'] == 'VERIFIED'
        assert r['status'] == 'BLOCKED'

    def test_vacuity(self: Self) -> None:
        """Identify vacuous implications."""
        ax = 'axioms:\n  empty: ∀ ?x. ¬A(?x)\n'
        a, b = self.pair(ax + 'theorems:\n  claim: ∀ ?x. A(?x) ⇒ B(?x)\n', ax)
        r = verify_analogy(a, b, dict(A='A', B='B'))
        assert r['transfers'][0]['target_check']['antecedent'] == 'impossible'
        assert r['status'] == 'BLOCKED'

    def test_contradiction(self: Self) -> None:
        """Detect contradictory assumptions."""
        b = self.write('bad', B.read_text() + 'axioms:\n  deny: ¬Student(Ada)\n')
        with pytest.raises(ValueError):
            verify_analogy(A, b, M)

    def test_escape(self: Self) -> None:
        """Check path and identifier boundaries."""
        (self.root / A.name).symlink_to(A)
        with pytest.raises(ValueError):
            read_plan(self.write('plan', P.read_text()))

    def test_gate(self: Self) -> None:
        """Enforce analogy prerequisites."""
        with pytest.raises(ValueError):
            read_plan(
                self.write(
                    'plan',
                    P.read_text().replace('version: 1', compatibility_header(26)),
                ),
            )

    def test_history(self: Self) -> None:
        """Check mappings across stored revisions."""
        with Database(':memory:') as db:
            for p in [D / 'partial.model', P]:
                db.load(p.read_text(), p)
            assert db.analogy('EcologyEducation', at=1)['status'] == 'BLOCKED'
            assert db.analogy('EcologyEducation')['status'] == 'VERIFIED'

    def test_attribute(self: Self) -> None:
        """Map attributes between theories."""
        sig = 'attributes:\n  size:\n    domain: A\n    range: PositiveInteger\n'
        a, b = self.pair(sig, sig.replace('PositiveInteger', 'Boolean'))
        with pytest.raises(ValueError, match='incompatible attribute types'):
            verify_analogy(a, b, dict(A='A', B='B', size='size'))

    def test_rule(self: Self) -> None:
        """Translate a rule through the mapping."""
        rule = 'rules:\n  inclusion: ?x is_a A ⇒ ?x is_a B\n'
        a, b = self.pair(rule, rule.replace('?x', '?y'))
        assert verify_analogy(a, b, dict(A='A', B='B'))['status'] == 'VERIFIED'
        a, b = self.pair(rule)
        assert verify_analogy(a, b, dict(A='A', B='B'))['status'] == 'BLOCKED'

    def test_definition(self: Self) -> None:
        """Check mapped definitions."""
        definition = 'definitions:\n  Both(?x): A(?x) ∧ B(?x)\n'
        a, b = self.pair(definition, definition.replace('∧', '∨'))
        assert (
            verify_analogy(a, b, dict(A='A', B='B', Both='Both'))['status'] == 'BLOCKED'
        )


# !SECTION
