"""
:mod:`tests.integration.test_i_discovery` module.

Test conjecture generation and refutation.

Notes
-----
Check that confidence alone cannot establish a proof.
"""

import json
from collections.abc import Iterable
from typing import Any, ClassVar, Self

import pytest

from modellang_core import Database, close, discover, parse
from tests import EXAMPLES
from tests.support import InvalidInputSuite, checked_field
from tests.support.cli import cli_output, invoke, invoke_json
from tests.support.headers import compatibility_header
from tests.support.workspace import FileSuite

# SECTION: CONSTANTS


DISCOVERY_DIR = EXAMPLES / 'discovery'
GEOMETRY = (DISCOVERY_DIR / 'geometry.model').read_text(encoding='utf-8')
SEQUENCES = (DISCOVERY_DIR / 'sequences.model').read_text(encoding='utf-8')
RELATIONS = (DISCOVERY_DIR / 'relations.model').read_text(encoding='utf-8')
QUESTION = 'What relationships can you discover between squares, rectangles, rhombuses and parallelograms?'
SAMPLE = """ontology: Sample
version: 1
classes:
  - A
  - B
instances:
  Item: A
"""
OPEN_WORLD = SAMPLE + 'discover:\n  relationships:\n    - implication\n'
TRIANGULAR_TERMS = '[1, 3, 6, 10, 15, 21, 28]'


# !SECTION


# SECTION: FUNCTIONS


def find(
    rows: Iterable[dict[str, Any]],
    *classes: str,
    kind: str = 'implication',
) -> dict[str, Any]:
    """
    Locate the discovery result for the requested classes.

    Parameters
    ----------
    rows : iterable
        Records in the order in which they are processed.
    *classes : str
        Classes characterizing the requested conjecture.
    kind : str, optional
        Relationship to distinguish proposals about the same classes.

    Returns
    -------
    dict
        Unique record matching the relationship and class list.
    """
    names = list(classes)
    matches = [r for r in rows if r['kind'] == kind and r.get('classes') == names]
    assert len(matches) == 1, (kind, classes, matches)
    return matches[0]


# !SECTION


# SECTION: TESTS


@InvalidInputSuite.cases(
    [
        (
            SEQUENCES.replace('version: 1', compatibility_header(21)),
            'line 4: unknown section sequences',
        ),
        (SEQUENCES.replace('1, 3', 'x, 3'), 'line 5: expected named integer sequence'),
        (
            SEQUENCES.replace('differences', 'random'),
            'line 10: expected distinct choices',
        ),
        (
            SEQUENCES.replace('triangular:', 'missing:', 1),
            'line 9: unknown sequence triangular',
        ),
        (GEOMETRY.replace('automatic', 'assume'), 'automatic strategy'),
        (
            GEOMETRY
            + '  duplicate:\n    statement: ∀ ?x. Rectangle(?x) ⇒ Square(?x)\n',
            'duplicate conjecture',
        ),
        (
            OPEN_WORLD.replace('  - B', ''.join(f'  - C{i}\n' for i in range(23))),
            'discovery exceeds 500 goals',
        ),
        (
            GEOMETRY.replace('scope: Quadrilateral', 'scope: Unknown'),
            'unknown local discovery scope',
        ),
        (
            GEOMETRY.replace('Square(?x)\n    strategy', 'Bogus(?x)\n    strategy'),
            'Bogus: expected class',
        ),
    ],
    ids='header terms strategy sequence method duplicate limit scope class'.split(),
)
class TestInvalidDiscovery(InvalidInputSuite):
    """Reject malformed discovery inputs."""


@InvalidInputSuite.cases(
    [
        ('ontology: Sample', 'discovery requires a typed ontology'),
        (SAMPLE, 'expected discover, sequences or conjectures'),
    ],
)
class TestMissingDiscoveryPlan(InvalidInputSuite):
    """Require a typed source with a discovery plan."""

    parse_input = staticmethod(discover)


class TestDiscovery:
    """Exercise conjecture generation and refutation."""

    rows: ClassVar[list[dict[str, Any]]]

    @pytest.fixture(scope='class', autouse=True)
    @classmethod
    def prepare_examples(cls: type[Self]) -> None:
        """Load the shared discovery fixture."""
        cls.rows = discover(GEOMETRY, prove=True)

    def test_confidence_is_not_proof(self: Self) -> None:
        """Keep confidence scores distinct from proof verdicts."""
        r = find(self.rows, 'Parallelogram', 'Rectangle')
        assert (r['confidence'], r['status']) == ('1', 'UNKNOWN')
        rows = discover(GEOMETRY)
        assert find(rows, 'Parallelogram', 'Rectangle')['status'] == 'SUPPORTED'

    def test_default_relationships(self: Self) -> None:
        """Use default relationships when only the scope is specified."""
        rows = discover(GEOMETRY.partition('  relationships:')[0])
        assert {r['kind'] for r in rows} == {'implication', 'equivalence'}

    def test_inconsistent(self: Self) -> None:
        """Detect an inconsistent discovery theory."""
        with pytest.raises(ValueError, match='inconsistent'):
            discover(OPEN_WORLD + 'axioms:\n  impossible: ¬A(Item)\n', prove=True)

    def test_intersection(self: Self) -> None:
        """Find overlapping class memberships."""
        classes = ('Square', 'Rectangle', 'Rhombus')
        r = find(self.rows, *classes, kind='equivalence')
        assert r['status'] == 'PROVED'
        assert 'intersection' in r['dependencies']
        declarations, axioms = GEOMETRY.split('axioms:', 1)
        rows = discover(
            declarations + 'rules:' + axioms.split('rules:', 1)[1],
            prove=True,
        )
        assert find(rows, *classes, kind='equivalence')['status'] == 'UNKNOWN'

    def test_named_goal_at_limit(self: Self) -> None:
        """Merge the last implication before enforcing the goal cap."""
        # 22 × 21 implications and 38 separate claims fill the plan exactly.
        classes = ''.join(f'  - C{i:02}\n' for i in range(22))
        instances = ''.join(f'  Item{i}: C00\n' for i in range(38))
        claims = ''.join(
            f'  goal{i}:\n    statement: C00(Item{i})\n' for i in range(38)
        )
        source = (
            f'ontology: Sample\nversion: 1\nclasses:\n{classes}instances:\n{instances}'
            'discover:\n  relationships:\n    - implication\n'
            f'conjectures:\n{claims}  last:\n    statement: ∀ ?x. C21(?x) ⇒ C20(?x)\n'
        )
        rows = discover(source)
        assert len(rows) == 500
        assert find(rows, 'C21', 'C20')['name'] == 'last'
        with pytest.raises(ValueError, match='discovery exceeds 500 goals'):
            parse(source + '  extra:\n    statement: C01(Item0)\n')

    def test_no_assumption(self: Self) -> None:
        """Keep proposed conclusions out of the premises."""
        src = SAMPLE + 'conjectures:\n  wish:\n    statement: B(Item)\n'
        assert discover(src, prove=True)[0]['status'] == 'UNKNOWN'
        _, facts, rules, _ = parse(src)
        assert ('isa', 'Sample.Item', 'Sample.B') not in close(facts, rules)[0]

    def test_no_interpolation_from_single_difference(self: Self) -> None:
        """Require enough differences to justify interpolation."""
        assert discover(SEQUENCES.replace(TRIANGULAR_TERMS, '[1,3,8]')) == []

    def test_open_world(self: Self) -> None:
        """Preserve uncertainty for incomplete observations."""
        rows = discover(OPEN_WORLD)
        assert find(rows, 'A', 'B')['status'] == 'PROPOSED'
        assert find(rows, 'B', 'A')['confidence'] is None
        assert {r['status'] for r in discover(OPEN_WORLD, prove=True)} == {'UNKNOWN'}

    def test_patterns(self: Self) -> None:
        """Compare candidate sequence patterns."""
        for terms, next_value in [
            ([0, 1, 1, 2, 3, 5], '8'),
            ([8, 4, 2, 1], '1/2'),
            ([-3, -1, 1, 3], '5'),
            ([2, 2, 2], '2'),
        ]:
            rows = discover(SEQUENCES.replace(TRIANGULAR_TERMS, str(terms)))
            assert {r['prediction'] for r in rows} == {next_value}

    def test_question(self: Self) -> None:
        """Ask about a particular candidate."""
        rows = discover(GEOMETRY, question=QUESTION)
        for row in rows:
            assert 'Quadrilateral' not in checked_field(row, 'classes', list)
        assert find(rows, 'Rectangle', 'Square')['status'] == 'REFUTED'
        for question, reason in [
            (
                QUESTION.replace('squares', 'circles'),
                'unknown or ambiguous class circles',
            ),
            ('Find all the shapes', 'expected What relationships'),
            (
                'What relationships can you discover among squares and squares?',
                'name at least two classes',
            ),
        ]:
            with pytest.raises(ValueError, match=reason):
                discover(GEOMETRY, question=question)

    def test_redundancy_and_inheritance(self: Self) -> None:
        """Separate redundant proposals from inheritance."""
        assert find(self.rows, 'Square', 'Rectangle')['status'] == 'REDUNDANT'
        assert find(self.rows, 'Square', 'Quadrilateral')['status'] == 'PROVED'
        source = GEOMETRY.partition('conjectures:')[0]
        rows = discover(source.replace('    - implication\n', ''))
        inherited = find(rows, 'Square', 'Quadrilateral', kind='inheritance')
        assert inherited['status'] == 'SUPPORTED'

    def test_refutation(self: Self) -> None:
        """Refute a candidate conjecture."""
        r = find(self.rows, 'Rectangle', 'Square')
        assert (r['status'], r['name'], r['confidence']) == (
            'REFUTED',
            'rectangle_is_square',
            '1/2',
        )
        assert r['counterexample']['individual'] == 'Geometry.Panel'
        assert ['Geometry.width', 'Geometry.Panel', '4'] in r['counterexample']['facts']
        assert 'equal_sides' in r['dependencies']
        assert len({r['statement'] for r in self.rows}) == len(self.rows)

    def test_relation(self: Self) -> None:
        """Generate relationship candidates."""
        rows = discover(RELATIONS, prove=True)
        assert {r['kind'] for r in rows} == {'symmetry', 'transitivity'}
        assert all(r['status'] == 'PROVED' and r['confidence'] == '1' for r in rows)
        support = {r['kind']: r['support'] for r in rows}
        assert support['transitivity'] == 27

    def test_sequence_degree_limit(self: Self) -> None:
        """Extrapolate degree six and leave higher degrees undecided."""
        terms = [n**6 for n in range(1, 9)]
        rows = discover(SEQUENCES.replace(TRIANGULAR_TERMS, str(terms)))
        assert [row['prediction'] for row in rows] == [str(9**6)] * 3
        assert all(row['observations'] == terms for row in rows)
        higher = [n**7 for n in range(1, 10)]
        assert discover(SEQUENCES.replace(TRIANGULAR_TERMS, str(higher))) == []

    @pytest.mark.parametrize('method', ['differences', 'recurrence', 'polynomial'])
    def test_single_sequence_method(
        self: Self,
        method: str,
    ) -> None:
        """
        Emit only the requested method while preserving the prediction.

        Parameters
        ----------
        method : str
            Single method selected for triangular numbers.
        """
        source = SEQUENCES.partition('methods:')[0] + f'methods:\n        - {method}\n'
        (row,) = discover(source)
        assert (row['kind'], row['prediction']) == (method, '36')

    def test_sparse_transitivity(self: Self) -> None:
        """Count two-edge paths even when their conclusion is absent."""
        facts, _, options = RELATIONS.partition('rules:')
        source = (
            facts
            + '  - C connected A\n  - A connected C\ndiscover:'
            + options.split('discover:')[1]
        )
        rows = discover(source)
        row = next(r for r in rows if r['kind'] == 'transitivity')
        assert (row['trials'], row['support'], row['confidence']) == (5, 1, '1/5')
        assert row['observations'] == [
            ('Connections.A', 'Connections.B', 'Connections.C'),
        ]
        assert row['status'] == 'PROPOSED'

    def test_triangular(self: Self) -> None:
        """Identify the triangular sequence."""
        rows = discover(SEQUENCES, prove=True)
        assert [r['kind'] for r in rows] == ['differences', 'recurrence', 'polynomial']
        assert all(r['prediction'] == '36' and r['status'] == 'SUPPORTED' for r in rows)
        assert 'n*(n + 1)/2' in checked_field(rows[-1], 'statement', str)


class TestDiscoveryStorage(FileSuite):
    """Compare discovery queries across database revisions."""

    filename = 'example.modeldb'

    @pytest.mark.parametrize('limit', [0, 1_000_001])
    @pytest.mark.parametrize('plan', [True, False], ids=['plan', 'execute'])
    def test_invalid_limit(
        self: Self,
        limit: int,
        plan: bool,
    ) -> None:
        """
        Apply the SELECT row bounds to discovery queries.

        Parameters
        ----------
        limit : int
            Row count outside the supported interval.
        plan : bool
            Request a plan instead of the stored results.
        """
        with Database(':memory:') as db:
            db.load(GEOMETRY)
            with pytest.raises(ValueError, match='LIMIT must be 1..1000000'):
                db.query(f'DISCOVER ALL FROM Geometry LIMIT {limit}', plan=plan)

    def test_persistence(self: Self) -> None:
        """Store and retrieve discovery results."""
        panel = '  Panel:\n    width: 4\n    height: 3\n'
        initial = GEOMETRY.replace('  Panel: Rectangle\n', '').replace(panel, '')
        with Database(self.path, create=True) as db:
            db.load(initial)
            db.load(GEOMETRY)
        with Database(self.path) as db:
            q = 'DISCOVER CONJECTURES FROM Geometry'
            original = checked_field(db.query(q + ' AS OF 1'), 'rows', list)
            assert original[0]['status'] == 'UNKNOWN'
            assert checked_field(db.query(q), 'rows', list)[0]['status'] == 'REFUTED'
            db.revert('Geometry', 1)
            assert db.query(q)['rows'] == original == db.query(q, at=1)['rows']

    def test_query(self: Self) -> None:
        """Query stored conjectures."""
        with Database(':memory:') as db:
            db.load(GEOMETRY)
            q = 'DISCOVER IMPLICATIONS FROM Geometry WHERE confidence >= 0.95 ORDER BY support DESC'
            rows = checked_field(db.query(q), 'rows', list)
            assert {r['confidence'] for r in rows} == {'1'}
            assert db.query(q + ' LIMIT 2')['rows'] == rows[:2]
            assert 'plan' in db.query(q, plan=True)
            assert db.query('DISCOVER INHERITANCE FROM Geometry')['rows']
            with pytest.raises(ValueError, match='confidence must be'):
                db.query(q.replace('0.95', '1.01'))
            with pytest.raises(ValueError, match='choose --at or AS OF'):
                db.query('DISCOVER ALL FROM Geometry AS OF 1', at=1)


class TestDiscoveryCLI:
    """Check discovery reports and command failures."""

    def test_cli(self: Self) -> None:
        """Run discovery commands."""
        for action, file, status in [
            ('conjecture', 'sequences', 'SUPPORTED'),
            ('refute', 'geometry', 'REFUTED'),
        ]:
            rows = invoke_json(list, action, DISCOVERY_DIR / f'{file}.model', '--json')
            assert {row['status'] for row in rows} == {status}

    def test_compact_output(self: Self) -> None:
        """Keep default output to one line per candidate."""
        report = cli_output('discover', DISCOVERY_DIR / 'sequences.model')
        assert report.splitlines() == [
            'SUPPORTED triangular Δ^2 a(n) = 1',
            'SUPPORTED triangular a(n) = a(n-1) + (n)',
            'SUPPORTED triangular a(n) = n*(n + 1)/2',
        ]

    def test_counterexample(self: Self) -> None:
        """Explain why a recurrence fails beyond its observed samples."""
        path = EXAMPLES / 'induction/divergent.model'
        report = cli_output('refute', path, '--explain')
        assert 'Base n = 1 [PROVED]' in report
        assert 'Successor [OPEN]' in report
        witness = report.split('Counterexample ', 1)[1].splitlines()[0]
        assert json.loads(witness) == {'n': 8, 'actual': '756', 'claimed': '36'}
        assert 'Predicted next term' not in report

    def test_explanations(self: Self) -> None:
        """Distinguish predicted terms from observed counterexamples."""
        sequences = DISCOVERY_DIR / 'sequences.model'
        report = cli_output('discover', sequences, '--explain')
        assert 'Predicted next term 36' in report
        assert cli_output('refute', sequences).strip() == 'No matching discoveries.'
        report = cli_output('refute', DISCOVERY_DIR / 'geometry.model', '--explain')
        assert 'Observed support 1/2, confidence 1/2' in report
        assert 'Counterexample — Geometry.Panel' in report
        assert 'Geometry.width = 4' in report
        assert 'is a Geometry.Rectangle' in report

    def test_missing_file(self: Self) -> None:
        """Report a missing source on stderr without emitting JSON."""
        missing = DISCOVERY_DIR / 'missing.model'
        code, output, error = invoke('discover', missing, '--json')
        assert (code, output) == (1, '')
        assert 'missing.model' in error


# !SECTION
