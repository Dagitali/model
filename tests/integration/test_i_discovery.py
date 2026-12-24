"""
:mod:`tests.integration.test_i_discovery` module.

Test conjecture generation and refutation.

Notes
-----
Check that confidence alone cannot establish a proof.
"""

from collections.abc import Iterable
from typing import Any, ClassVar, Self

import pytest

from modellang_core import Database, close, discover, parse
from tests import EXAMPLES
from tests.support import InvalidInputSuite
from tests.support.cli import cli_output, invoke, invoke_json
from tests.support.headers import compatibility_header
from tests.support.workspace import FileSuite

# SECTION: CONSTANTS


D = EXAMPLES / 'discovery'
G = (D / 'geometry.model').read_text(encoding='utf8')
S = (D / 'sequences.model').read_text(encoding='utf8')
R = (D / 'relations.model').read_text(encoding='utf8')
Q = 'What relationships can you discover between squares, rectangles, rhombuses and parallelograms?'
OPEN = """ontology: Sample
version: 1
classes:
  - A
  - B
instances:
  Item: A
discover:
  relationships:
    - implication
"""


# !SECTION


# SECTION: FUNCTIONS


def find(
    rows: Iterable[dict[str, Any]],
    *classes: str,
) -> dict[str, Any]:
    """
    Locate the discovery result for the requested classes.

    Parameters
    ----------
    rows : sequence
        Records in the order in which they are processed.
    *classes : str
        Classes characterizing the requested conjecture.

    Returns
    -------
    dict
        First record matching the requested class list.
    """
    return next(r for r in rows if r.get('classes') == list(classes))


# !SECTION


# SECTION: TESTS


@InvalidInputSuite.cases(
    [
        (
            S.replace('version: 1', compatibility_header(21)),
            'line 4: unknown section sequences',
        ),
        (S.replace('1, 3', 'x, 3'), 'line 5: expected named integer sequence'),
        (S.replace('differences', 'random'), 'line 10: expected distinct choices'),
        (
            S.replace('triangular:', 'missing:', 1),
            'line 9: unknown sequence triangular',
        ),
        (G.replace('automatic', 'assume'), 'automatic strategy'),
        (
            G.replace('scope: Quadrilateral', 'scope: Unknown'),
            'unknown local discovery scope',
        ),
        (
            G.replace('Square(?x)\n    strategy', 'Bogus(?x)\n    strategy'),
            'Bogus: expected class',
        ),
    ],
)
class TestInvalidDiscovery(InvalidInputSuite):
    """Reject malformed discovery inputs."""

    parse_input = staticmethod(parse)


class TestDiscovery:
    """Exercise conjecture generation and refutation."""

    rows: ClassVar[list[dict[str, Any]]]

    @pytest.fixture(scope='class', autouse=True)
    @classmethod
    def prepare_examples(cls: type[Self]) -> None:
        """Load the shared discovery fixture."""
        cls.rows = discover(G, prove=True)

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

    def test_intersection(self: Self) -> None:
        """Find overlapping class memberships."""
        r = find(self.rows, 'Square', 'Rectangle', 'Rhombus')
        assert r['status'] == 'PROVED'
        assert 'intersection' in r['dependencies']
        no_axiom = G[: G.index('axioms:')] + G[G.index('rules:') :]
        assert (
            find(discover(no_axiom, prove=True), 'Square', 'Rectangle', 'Rhombus')[
                'status'
            ]
            == 'UNKNOWN'
        )

    def test_redundancy_and_inheritance(self: Self) -> None:
        """Separate redundant proposals from inheritance."""
        assert find(self.rows, 'Square', 'Rectangle')['status'] == 'REDUNDANT'
        assert find(self.rows, 'Square', 'Quadrilateral')['status'] == 'PROVED'
        rows = discover(G.replace('    - implication\n', '').split('conjectures:')[0])
        assert find(rows, 'Square', 'Quadrilateral')['kind'] == 'inheritance'

    def test_confidence_is_not_proof(self: Self) -> None:
        """Keep confidence scores distinct from proof verdicts."""
        r = find(self.rows, 'Parallelogram', 'Rectangle')
        assert (r['confidence'], r['status']) == ('1', 'UNKNOWN')
        assert find(discover(G), 'Parallelogram', 'Rectangle')['status'] == 'SUPPORTED'

    def test_open_world(self: Self) -> None:
        """Preserve uncertainty for incomplete observations."""
        rows = discover(OPEN)
        assert find(rows, 'A', 'B')['status'] == 'PROPOSED'
        assert find(rows, 'B', 'A')['confidence'] is None
        assert {r['status'] for r in discover(OPEN, prove=True)} == {'UNKNOWN'}

    def test_no_assumption(self: Self) -> None:
        """Keep proposed conclusions out of the premises."""
        src = (
            OPEN.split('discover:')[0]
            + 'conjectures:\n  wish:\n    statement: B(Item)\n'
        )
        assert discover(src, prove=True)[0]['status'] == 'UNKNOWN'
        _, facts, rules, _ = parse(src)
        assert ('isa', 'Sample.Item', 'Sample.B') not in close(facts, rules)[0]

    def test_inconsistent(self: Self) -> None:
        """Detect an inconsistent discovery theory."""
        with pytest.raises(ValueError, match='inconsistent'):
            discover(OPEN + 'axioms:\n  impossible: ¬A(Item)\n', prove=True)

    def test_relation(self: Self) -> None:
        """Generate relationship candidates."""
        rows = discover(R, prove=True)
        assert {r['kind'] for r in rows} == {'symmetry', 'transitivity'}
        assert all(r['status'] == 'PROVED' and r['confidence'] == '1' for r in rows)
        assert rows[1]['support'] == 27

    def test_question(self: Self) -> None:
        """Ask about a particular candidate."""
        rows = discover(G, question=Q)
        assert rows
        assert not any('Quadrilateral' in r['classes'] for r in rows)
        assert find(rows, 'Rectangle', 'Square')['status'] == 'REFUTED'
        for q in (Q.replace('squares', 'circles'), 'Find all the shapes'):
            with pytest.raises(ValueError):
                discover(G, question=q)

    def test_triangular(self: Self) -> None:
        """Identify the triangular sequence."""
        rows = discover(S, prove=True)
        assert [r['kind'] for r in rows] == ['differences', 'recurrence', 'polynomial']
        assert all(r['prediction'] == '36' and r['status'] == 'SUPPORTED' for r in rows)
        assert 'n*(n + 1)/2' in rows[-1]['statement']

    def test_patterns(self: Self) -> None:
        """Compare candidate sequence patterns."""
        for terms, next_value in [
            ([0, 1, 1, 2, 3, 5], '8'),
            ([8, 4, 2, 1], '1/2'),
            ([-3, -1, 1, 3], '5'),
            ([2, 2, 2], '2'),
        ]:
            rows = discover(S.replace('[1, 3, 6, 10, 15, 21, 28]', str(terms)))
            assert rows
            assert {r['prediction'] for r in rows} == {next_value}

    def test_no_interpolation_from_single_difference(self: Self) -> None:
        """Require enough differences to justify interpolation."""
        assert discover(S.replace('[1, 3, 6, 10, 15, 21, 28]', '[1,3,8]')) == []


class TestDiscoveryStorage(FileSuite):
    """Compare discovery queries across database revisions."""

    filename = 'example.modeldb'

    def test_persistence(self: Self) -> None:
        """Store and retrieve discovery results."""
        panel = '  Panel:\n    width: 4\n    height: 3\n'
        initial = G.replace('  Panel: Rectangle\n', '').replace(panel, '')
        with Database(self.path, create=True) as db:
            db.load(initial)
            db.load(G)
        with Database(self.path) as db:
            q = 'DISCOVER CONJECTURES FROM Geometry'
            assert db.query(q + ' AS OF 1')['rows'][0]['status'] == 'UNKNOWN'
            assert db.query(q)['rows'][0]['status'] == 'REFUTED'
            db.revert('Geometry', 1)
            assert db.query(q)['rows'] == db.query(q, at=1)['rows']

    def test_query(self: Self) -> None:
        """Query stored conjectures."""
        with Database(':memory:') as db:
            db.load(G)
            q = 'DISCOVER IMPLICATIONS FROM Geometry WHERE confidence >= 0.95 ORDER BY support DESC'
            rows = db.query(q)['rows']
            assert rows
            assert all(r['confidence'] == '1' for r in rows)
            assert db.query(q + ' LIMIT 2')['rows'] == rows[:2]
            assert 'plan' in db.query(q, plan=True)
            assert db.query('DISCOVER INHERITANCE FROM Geometry')['rows']
            with pytest.raises(ValueError):
                db.query(q.replace('0.95', '1.01'))
            with pytest.raises(ValueError):
                db.query('DISCOVER ALL FROM Geometry AS OF 1', at=1)


class TestDiscoveryCLI:
    """Check discovery reports and command failures."""

    def test_cli(self: Self) -> None:
        """Run discovery commands."""
        for action, file, status in [
            ('conjecture', 'sequences', 'SUPPORTED'),
            ('refute', 'geometry', 'REFUTED'),
        ]:
            rows = invoke_json(list, action, D / f'{file}.model', '--json')
            assert {row['status'] for row in rows} == {status}

    def test_explanations(self: Self) -> None:
        """Distinguish predicted terms from observed counterexamples."""
        sequences = D / 'sequences.model'
        assert 'Predicted next term 36' in cli_output(
            'discover',
            sequences,
            '--explain',
        )
        assert cli_output('refute', sequences).strip() == 'No matching discoveries.'
        report = cli_output('refute', D / 'geometry.model', '--explain')
        assert 'Observed support 1/2, confidence 1/2' in report
        assert 'Counterexample — Geometry.Panel' in report
        assert 'Geometry.width = 4' in report
        assert 'is a Geometry.Rectangle' in report

    def test_missing_file(self: Self) -> None:
        """Report a missing source on stderr without emitting JSON."""
        code, output, error = invoke('discover', D / 'missing.model', '--json')
        assert (code, output) == (1, '')
        assert 'missing.model' in error


# !SECTION
