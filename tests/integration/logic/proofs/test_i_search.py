"""
:mod:`tests.integration.logic.proofs.test_i_search` module.

Test bounded proof search.

Notes
-----
Check theorem selection and compare generated strategies with local steps.
"""

import json
import subprocess
import sys
from typing import Self, cast

import pytest

from modellang_core import Database, parse, search_proofs
from modellang_core.logic.proofs import search
from tests import EXAMPLES, ROOT
from tests.support import checked_field
from tests.support.cli import cli_error, cli_output, execute, invoke_json
from tests.support.editor import proof_document
from tests.support.headers import compatibility_header

# SECTION: CONSTANTS


SEARCH_DIR = EXAMPLES / 'search'
GEOMETRY = (SEARCH_DIR / 'geometry.model').read_text(encoding='utf-8')
LOGIC = (SEARCH_DIR / 'logic.model').read_text(encoding='utf-8')
OPEN_GOAL = (SEARCH_DIR / 'open.model').read_text(encoding='utf-8')
ARITHMETIC = (SEARCH_DIR / 'arithmetic.model').read_text(encoding='utf-8')
HEADER = """ontology: Example
version: 1
classes:
  - A
  - B
  - C
instances:
  Item: A
"""


# !SECTION


# SECTION: TESTS


class TestSearch:
    """Exercise bounded proof search."""

    @pytest.mark.parametrize('budget', [True, 7.5, '8', None])
    def test_budget_type(
        self: Self,
        budget: object,
    ) -> None:
        """
        Reject noninteger limits before charging a solver call.

        Parameters
        ----------
        budget : object
            Invalid value received from an untyped Python caller.
        """
        with pytest.raises(ValueError, match='budget must be'):
            search_proofs(GEOMETRY, budget=cast(int, budget))

    def test_circular_rules(self: Self) -> None:
        """Avoid circular rule justifications."""
        src = (
            HEADER
            + 'axioms:\n  bc: ∀ ?x. B(?x) ⇒ C(?x)\n  cb: ∀ ?x. C(?x) ⇒ B(?x)\ntheorems:\n  wish: C(Item)\n'
        )
        assert search_proofs(src)[0]['status'] == 'UNKNOWN'

    def test_cli(self: Self) -> None:
        """Run bounded search from the CLI."""
        for file, status, exitcode in [('logic', 'PROVED', 0), ('open', 'UNKNOWN', 1)]:
            path = SEARCH_DIR / f'{file}.model'
            args = ('search', path, '--goal', 'bird_animal', '--json')
            rows = invoke_json(list, *args, expected=exitcode)
            assert rows[0]['status'] == status
            command = (sys.executable, ROOT / 'model.py', *args)
            proc = subprocess.run(command, capture_output=True, timeout=30)
            assert (proc.returncode, proc.stderr) == (exitcode, b'')
            assert json.loads(proc.stdout) == rows

    def test_cli_prerequisites(self: Self) -> None:
        """Print prerequisite proofs before the requested theorem."""
        args = ('search', SEARCH_DIR / 'geometry.model', '--goal', 'tile_shape')
        output = cli_output(*args)
        assert output.index('PROVED theorem Geometry.square_polygon') < output.index(
            'PROVED theorem Geometry.tile_shape',
        )
        assert 'budget must be' in cli_error(*args, '--budget', '0')

    def test_cli_standard_input(self: Self) -> None:
        """Keep an open goal inconclusive when searching piped source."""
        rows = invoke_json(
            list,
            'search',
            '-',
            '--goal',
            'bird_animal',
            '--json',
            source=OPEN_GOAL,
            expected=1,
        )
        assert rows[0]['status'] == 'UNKNOWN'
        assert rows[0]['prerequisites'] == []

    def test_database(self: Self) -> None:
        """Store search evidence in the database."""
        with Database(':memory:') as db:
            db.load(OPEN_GOAL)
            db.load(LOGIC)
            original = checked_field(db.search('Logic', at=1), 'reports', list)
            current = checked_field(db.search('Logic'), 'reports', list)
            assert original[0]['status'] == 'UNKNOWN'
            assert current[0]['status'] == 'PROVED'
            exported = db.export('Logic', fmt='json')
            assert isinstance(exported, dict)
            assert exported['searches'] == current
            db.revert('Logic', 1)
            assert (
                db.search('Logic')['reports']
                == original
                == db.search('Logic', at=1)['reports']
            )

    def test_equivalence(self: Self) -> None:
        """Prove equivalent statements."""
        src = (
            HEADER
            + 'axioms:\n  ab: ∀ ?x. A(?x) ⇒ B(?x)\n  ba: ∀ ?x. B(?x) ⇒ A(?x)\ntheorems:\n  same: ∀ ?x. A(?x) ⇔ B(?x)\n'
        )
        r = search_proofs(src)[0]
        assert r['method'] == 'equivalence'
        assert len(checked_field(r, 'steps', list)) == 2
        assert (
            search_proofs(src.replace('  ba: ∀ ?x. B(?x) ⇒ A(?x)\n', ''))[0]['status']
            == 'UNKNOWN'
        )

    def test_ground_goal_selection(self: Self) -> None:
        """Require the whole rendered label for an unnamed ground request."""
        path = EXAMPLES / 'modules/reading.model'
        label = 'Reading.Alice is a Reading.Person'
        args = ('search', path, '--goal')
        assert 'expected one goal' in cli_error(*args, 'Person')
        (row,) = invoke_json(list, *args, label, '--json')
        assert (row['name'], row['status']) == (label, 'PROVED')

    def test_ground_goal_with_named_theorem(self: Self) -> None:
        """Keep a predicate suffix from shadowing a theorem's short name."""
        source = HEADER + 'theorems:\n  A: A(Item)\nproofs:\n  - Item is_a A\n'
        (row,) = search_proofs(source, goal='A')
        assert (row['kind'], row['name']) == ('theorem', 'Example.A')
        assert search_proofs(source, goal='Example.A') == [row]
        repeated = source + '  - Item is_a A\n'
        with pytest.raises(ValueError, match='expected one goal'):
            search_proofs(repeated, goal='Example.Item is a Example.A')

    def test_inconsistent_input(self: Self) -> None:
        """Detect inconsistent search premises."""
        with pytest.raises(ValueError, match='inconsistent'):
            search_proofs(
                HEADER
                + 'axioms:\n  contradiction: ¬A(Item)\ntheorems:\n  arbitrary: C(Item)\n',
            )

    def test_local_steps(self: Self) -> None:
        """Replay locally generated steps."""
        row = search_proofs(GEOMETRY, goal='square_polygon')[0]
        assert row['status'] == 'PROVED'
        assert row['method'] == 'backward chaining'
        assert [s['role'] for s in checked_field(row, 'steps', list)] == [
            'local lemma',
        ] * 3 + ['conclusion']
        selected = checked_field(row, 'selected', list)
        assert len(selected) == 4
        assert not any('Otter' in p or 'Tile' in p for p in selected)
        assert row['checks'] == 8

    def test_logic_strategies(self: Self) -> None:
        """Search for logical proof strategies."""
        rows = search_proofs(LOGIC)
        assert rows[1]['method'] == 'contraposition'
        assert rows[2]['method'] == 'conjunction'
        assert len(checked_field(rows[2], 'steps', list)) == 2

    def test_missing_premise(self: Self) -> None:
        """Handle a missing premise."""
        assert search_proofs(OPEN_GOAL)[0]['status'] == 'UNKNOWN'

    def test_multiple_inputs(self: Self) -> None:
        """Check multiple input obligations."""
        src = (
            HEADER
            + 'axioms:\n  ab: ∀ ?x. A(?x) ⇒ B(?x)\n  abc: ∀ ?x. A(?x) ∧ B(?x) ⇒ C(?x)\ntheorems:\n  item_c: C(Item)\n'
        )
        r = search_proofs(src)[0]
        assert r['method'] == 'backward chaining'
        assert 'step 1' in checked_field(r, 'steps', list)[-1]['using']

    def test_no_leak(self: Self) -> None:
        """Prevent temporary assumptions from escaping."""
        src = (
            HEADER
            + 'axioms:\n  bc: ∀ ?x. B(?x) ⇒ C(?x)\ntheorems:\n  ok: B(Item) ⇒ C(Item)\n  impossible: C(Item)\n'
        )
        assert [r['status'] for r in search_proofs(src)] == ['PROVED', 'UNKNOWN']

    def test_no_plan_required(self: Self) -> None:
        """Search without a supplied strategy."""
        rows = search_proofs(GEOMETRY.partition('strategies:')[0])
        assert [r['status'] for r in rows] == ['PROVED', 'PROVED']

    def test_normal_prove_and_editor(self: Self) -> None:
        """Compare proof results with editor output."""
        proved, transcript = execute(GEOMETRY, prove_only=True)
        assert proved
        assert 'local lemma' in transcript
        assert not execute(OPEN_GOAL, prove_only=True)[0]
        doc = proof_document(SEARCH_DIR / 'geometry.model', GEOMETRY)
        assert [r['status'] for r in doc.proofs()] == ['PROVED', 'PROVED']

    def test_numerical_strategies(self: Self) -> None:
        """Search for numerical proof strategies."""
        rows = search_proofs(ARITHMETIC)
        assert [r['method'] for r in rows] == ['induction', 'cases', 'contradiction']
        assert [s['role'] for s in checked_field(rows[0], 'steps', list)] == [
            'base',
            'successor',
        ]
        assert all(r['status'] == 'PROVED' for r in rows)

    def test_refutation_requires_replay(self: Self) -> None:
        """Withhold the refutation until its core passes a fresh check."""
        source = HEADER + 'theorems:\n  false_claim: ¬A(Item)\n'
        (short,) = search_proofs(source, budget=3)
        assert short['status'] == 'UNKNOWN'
        assert short['reason'] == 'solver budget exhausted'
        assert short['steps'] == short['selected'] == []
        (complete,) = search_proofs(source, budget=4)
        assert complete['status'] == 'REFUTED'
        assert complete['checks'] == 4
        assert complete['selected']

    def test_refute(self: Self) -> None:
        """Return evidence against a false goal."""
        r = search_proofs(HEADER + 'theorems:\n  false_claim: ¬A(Item)\n')[0]
        assert r['status'] == 'REFUTED'
        assert checked_field(r, 'steps', list)[0]['role'] == 'refutation'

    @pytest.mark.parametrize('budget', [7, 8])
    def test_search_output(
        self: Self,
        capsys: pytest.CaptureFixture[str],
        budget: int,
    ) -> None:
        """
        Keep the public engine silent and compare its evidence with CLI JSON.

        Parameters
        ----------
        capsys : pytest.CaptureFixture
            Output captured around the direct API call.
        budget : int
            Solver calls available just before or after the last replay.
        """
        assert search_proofs is search.search_proofs
        rows = search_proofs(GEOMETRY, goal='square_polygon', budget=budget)
        captured = capsys.readouterr()
        assert not captured.out and not captured.err
        assert rows[0]['status'] == ('PROVED' if budget == 8 else 'UNKNOWN')
        assert (
            invoke_json(
                list,
                'search',
                SEARCH_DIR / 'geometry.model',
                '--goal',
                'square_polygon',
                '--budget',
                str(budget),
                '--json',
                expected=int(budget < 8),
            )
            == rows
        )

    def test_short_budget_cannot_skip_replay(self: Self) -> None:
        """Require replay even on a short budget."""
        for b in (1, 3, 7):
            row = search_proofs(GEOMETRY, goal='square_polygon', budget=b)[0]
            assert (
                row['status'],
                row['checks'],
                checked_field(row, 'steps', list),
            ) == ('UNKNOWN', b, [])
            assert row['selected'] == []
            assert 'budget' in checked_field(row, 'reason', str)

    def test_theorem_selection(self: Self) -> None:
        """Select a theorem by name."""
        r = search_proofs(GEOMETRY, goal='Geometry.tile_shape')[0]
        assert 'theorem Geometry.square_polygon' in checked_field(r, 'selected', list)
        assert checked_field(r, 'prerequisites', list)[0]['status'] == 'PROVED'
        assert len(checked_field(r, 'steps', list)) == 1

    def test_unproved_helper_not_used(self: Self) -> None:
        """Exclude unproved helpers from later proofs."""
        src = HEADER + 'lemmas:\n  assume_b: B(Item)\ntheorems:\n  again: B(Item)\n'
        rows = search_proofs(src)
        assert [r['status'] for r in rows] == ['UNKNOWN', 'UNKNOWN']
        assert not rows[-1]['selected']

    def test_validation(self: Self) -> None:
        """Validate search arguments."""
        for name in ('', ' ', 1):
            with pytest.raises(ValueError, match='nonempty goal name'):
                search_proofs(GEOMETRY, goal=cast(str, name))
        for b in (0, 513):
            with pytest.raises(ValueError, match='budget must be from 1 through 512'):
                search_proofs(GEOMETRY, budget=b)
        with pytest.raises(ValueError, match='expected one goal matching absent'):
            search_proofs(GEOMETRY, goal='absent')
        with pytest.raises(ValueError, match='unknown proof strategy'):
            parse(GEOMETRY.replace('version: 1', compatibility_header(23)))
        with pytest.raises(ValueError, match='no first-order proof goals'):
            search_proofs(HEADER)

    def test_wrong_natural_base(self: Self) -> None:
        """Reject an incorrect induction base."""
        r = search_proofs(HEADER + 'theorems:\n  false_claim: ∀ ?n: Natural. ?n > 0\n')[
            0
        ]
        assert r['status'] == 'REFUTED'
        assert checked_field(r, 'attempts', list)[0] == 'induction'


# !SECTION
