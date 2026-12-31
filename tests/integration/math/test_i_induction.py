"""
:mod:`tests.integration.math.test_i_induction` module.

Test induction over recurrences and constructor trees.

Notes
-----
Include claims that match the samples but fail beyond them.
"""

import json
import subprocess
import sys
from typing import Any, Self

import pytest

from modellang_core import Database, discover, parse
from tests import EXAMPLES
from tests.support import InvalidInputSuite, checked_field
from tests.support.cli import execute
from tests.support.editor import proof_document
from tests.support.examples import InvalidParseSuite, certificate
from tests.support.headers import compatibility_header

# SECTION: CONSTANTS


INDUCTION_DIR = EXAMPLES / 'induction'
TRIANGULAR = (INDUCTION_DIR / 'triangular.model').read_text(encoding='utf-8')
SQUARES = (INDUCTION_DIR / 'squares.model').read_text(encoding='utf-8')
TREES = (INDUCTION_DIR / 'trees.model').read_text(encoding='utf-8')
LATE_FAILURE = (INDUCTION_DIR / 'divergent.model').read_text(encoding='utf-8')
LIST_SOURCE = """ontology: Lists
version: 1
structures:
  List:
    constructors:
      Nil: []
      Cons: [tail]
    measures:
      length:
        Nil: 0
        Cons: tail.length + 1
      doubled:
        Nil: 0
        Cons: tail.doubled + 2
induction:
  twice:
    structure: List
    claim: doubled = 2 * length
"""


# !SECTION


# SECTION: FUNCTIONS


def induction_report(source: str) -> dict[str, Any]:
    """
    Extract induction proofs from the compiled schema.

    Parameters
    ----------
    source : str
        Source text to interpret.

    Returns
    -------
    dict
        Structure declarations and proof records for the active namespace.
    """
    _, facts, _, _ = parse(source)
    assert hasattr(facts, 'schema')
    schema = facts.schema
    record = schema['induction'][schema['namespace']]
    assert isinstance(record, dict)
    return record


def proof(source: str) -> dict[str, Any]:
    """
    Read the first proof from the active namespace.

    Parameters
    ----------
    source : str
        Source text to interpret.

    Returns
    -------
    dict
        First proof record.
    """
    return checked_field(induction_report(source), 'proofs', list)[0]


# !SECTION


# SECTION: TESTS


class TestInduction:
    """Exercise induction over recurrences and constructor trees."""

    def test_base(self: Self) -> None:
        """Verify the base case."""
        record = proof(SQUARES.replace('base: 0', 'base: 1'))
        assert record['status'] == 'REFUTED'
        assert record['counterexample']['n'] == 0

    def test_base_conflicts_with_sample(self: Self) -> None:
        """Locate a mismatch between the base and first observation."""
        with pytest.raises(
            ValueError,
            match='line 8: recurrence conflicts with triangular at index 1',
        ):
            parse(TRIANGULAR.replace('base: 1', 'base: 2'))

    def test_closed_form(self: Self) -> None:
        """Check a proposed closed form."""
        assert proof(SQUARES)['status'] == 'PROVED'
        assert proof(SQUARES.replace(' / 6', ' / 3'))['counterexample']['n'] == 1

    def test_data_alone(self: Self) -> None:
        """Keep observations separate from proof."""
        rows = discover(TRIANGULAR.partition('induction:')[0], prove=True)
        assert {row['status'] for row in rows} == {'SUPPORTED'}

    def test_editor(self: Self) -> None:
        """Expose induction results in the editor."""
        doc = proof_document(INDUCTION_DIR / 'trees.model', TREES)
        assert doc.proofs()[0]['status'] == 'PROVED'

    def test_fractional_start_value(self: Self) -> None:
        """Handle a fractional initial term."""
        src = (
            SQUARES.partition('    start:')[0]
            + '    start: 4\n    base: 2/3\n    step: previous + 1/6\n    formula: n/6\n'
        )
        assert proof(src)['status'] == 'PROVED'

    def test_from_discovery(self: Self) -> None:
        """Test a recurrence proposed by discovery."""
        assert {r['status'] for r in discover(TRIANGULAR)} == {'SUPPORTED'}
        rows = discover(TRIANGULAR, prove=True)
        assert [r['kind'] for r in rows if r['status'] == 'PROVED'] == ['polynomial']
        expected = proof(TRIANGULAR)
        assert rows[-1]['proof'] == expected
        assert len(expected['cases']) == 2

    def test_history(self: Self) -> None:
        """Preserve induction results across revisions."""
        with Database(':memory:') as db:
            db.load(LATE_FAILURE)
            db.load(TRIANGULAR)
            first = db.induction('Triangular', at=1)
            latest = db.induction('Triangular')
            assert checked_field(first, 'proofs', list)[0]['status'] == 'REFUTED'
            assert checked_field(latest, 'proofs', list)[0]['status'] == 'PROVED'
            rows = checked_field(db.query('DISCOVER ALL FROM Triangular'), 'rows', list)
            assert rows[-1]['proof'] == proof(TRIANGULAR)

    def test_incomplete_invariant(self: Self) -> None:
        # The two measures remain zero but the claim alone is too weak.
        """Detect incomplete invariants."""
        incomplete = LIST_SOURCE.replace('tail.length + 1', 'tail.length').replace(
            'tail.doubled + 2',
            'tail.doubled + tail.length',
        )
        assert proof(incomplete)['status'] == 'UNKNOWN'

    def test_list(self: Self) -> None:
        """Prove a list invariant."""
        assert proof(LIST_SOURCE)['status'] == 'PROVED'
        invalid = LIST_SOURCE.replace('tail.doubled + 2', 'tail.doubled + 1')
        assert proof(invalid)['counterexample']['children'] == ['Nil']

    def test_mismatch_after_last_sample(self: Self) -> None:
        """Detect failure beyond the sampled terms."""
        assert proof(LATE_FAILURE)['counterexample'] == dict(
            n=8,
            actual='756',
            claimed='36',
        )
        assert discover(LATE_FAILURE, prove=True)[-1]['status'] == 'REFUTED'

    def test_no_horn_certificate(self: Self) -> None:
        """Prevent Horn export for induction evidence."""
        with pytest.raises(ValueError, match='signed Horn goals only'):
            certificate(parse(TRIANGULAR))

    def test_prove_exit(self: Self) -> None:
        """Check the proof command exit status."""
        assert execute(TRIANGULAR, prove_only=True)[0]
        success, output = execute(LATE_FAILURE, prove_only=True)
        assert not success
        assert 'Counterexample' in output

    def test_sampled_cubes(self: Self) -> None:
        """Prove a cubic candidate with an independently supplied step."""
        cubes = TRIANGULAR.replace('[1, 3, 6, 10, 15, 21, 28]', '[1, 8, 27, 64, 125]')
        cubes = cubes.replace('previous + n + 1', 'previous + 3*n^2 + 3*n + 1')
        record = proof(cubes.replace('triangular', 'cubes'))
        assert record['status'] == 'PROVED'
        assert record['statement'] == 'a(n) = n**3 for n >= 1'

    def test_shared_structure(self: Self) -> None:
        """Keep proof outcomes independent when claims share equations."""
        source = LIST_SOURCE + (
            '  wrong:\n    structure: List\n    claim: doubled = length\n'
        )
        result = induction_report(source)
        first, second = result['proofs']
        assert first == proof(LIST_SOURCE)
        assert second['status'] == 'REFUTED'
        assert second['counterexample'] == {
            'constructor': 'Cons',
            'children': ['Nil'],
            'actual': '2',
            'claimed': '1',
        }
        assert json.loads(json.dumps(result)) == result

    def test_standalone_imports(self: Self) -> None:
        """Prove recurrences and trees before loading database clients."""
        subprocess.run(
            [
                sys.executable,
                '-c',
                """
import sys
import modellang_core as model

for source in sys.argv[1:]:
    _, facts, _, _ = model.parse(source)
    record = facts.schema['induction'][facts.schema['namespace']]
    assert record['proofs'][0]['status'] == 'PROVED'
    assert 'modellang_core.storage.database' not in sys.modules
    assert 'modellang_core.storage.query' not in sys.modules
    if 'sequences:' not in source:
        assert 'modellang_core.discovery' not in sys.modules

from modellang_core.storage.database import Database
from modellang_core.discovery.analysis import analyze

assert model.Database is Database
assert model.discover is analyze
""",
                SQUARES,
                TREES,
                TRIANGULAR,
            ],
            check=True,
        )

    def test_standalone_structure(self: Self) -> None:
        """Validate measure equations even without an induction claim."""
        source = LIST_SOURCE.partition('induction:')[0]
        result = induction_report(source)
        assert result['proofs'] == []
        measures = result['structures']['List']['measures']
        assert measures['length']['Cons'] == 'tail.length + 1'
        with pytest.raises(ValueError, match='unknown induction variable'):
            parse(source.replace('tail.length', 'tail.unknown'))

    def test_structure_base(self: Self) -> None:
        """Check the initial constructor case."""
        invalid = TREES.replace('leaves = branches + 1', 'leaves = branches + 2')
        assert proof(invalid)['counterexample']['constructor'] == 'Leaf'

    def test_structure_invalid_leaf(self: Self) -> None:
        """Refute an invalid leaf even when the branch step holds."""
        record = proof(TREES.replace('Leaf: 1', 'Leaf: 2'))
        assert record['status'] == 'REFUTED'
        assert record['counterexample'] == {
            'constructor': 'Leaf',
            'actual': '2',
            'claimed': '1',
        }
        assert [case['status'] for case in record['cases']] == ['OPEN', 'PROVED']

    def test_tree(self: Self) -> None:
        """Prove a tree invariant."""
        record = proof(TREES)
        assert record['status'] == 'PROVED'
        assert [r['case'] for r in record['cases']] == ['Leaf', 'Branch']
        for child in ('left', 'right'):
            assert child + '.leaves' in record['cases'][1]['detail']


@InvalidParseSuite.cases(
    [
        ('        Leaf: 1\n', '', 'one equation per constructor'),
        (
            '    constructors:\n      Leaf: []\n      Branch: [left, right]',
            '    constructors: Leaf',
            'expected an indented block',
        ),
        ('      Leaf: []\n', '', 'needs a base constructor'),
        ('right.leaves', 'other.leaves', 'unknown induction variable other.leaves'),
        ('[left, right]', '[left, left]', 'invalid or repeated child'),
        ('structure: Tree', 'structure: Bad', 'expected a known structure'),
        ('left.leaves', 'leaves', 'unknown induction variable leaves'),
        ('Leaf: 1', 'Leaf: right.leaves', 'unknown induction variable right.leaves'),
    ],
)
class TestInvalidTrees(InvalidParseSuite):
    """Reject malformed inductive structures in the tree example."""

    example = TREES, None


@InvalidParseSuite.cases(
    [
        ('previous + n + 1', 'previous + n', 'conflicts'),
        (
            '[1, 3, 6, 10, 15, 21, 28]',
            '[1, 3]',
            'no supported polynomial for triangular',
        ),
        ('version: 1', compatibility_header(22), 'line 7: unknown section induction'),
        ('start: 1', 'start: 0', 'selected sequence starting at 1'),
        (
            'sequence: triangular',
            'sequence: missing',
            'selected sequence starting at 1',
        ),
    ],
)
class TestInvalidSequences(InvalidParseSuite):
    """Reject missing or conflicting sequence claims."""

    example = TRIANGULAR, None


@InvalidParseSuite.cases(
    [
        ('    base: 0\n', '', 'expected start, base, step'),
        ('base: 0', 'base:\n      value: 0', 'expected an inline expression'),
        ('previous', 'previous^2', 'step must be affine in previous'),
        ('start: 0', 'start: -1', 'start must be a natural number'),
    ],
)
class TestInvalidRecurrences(InvalidParseSuite):
    """Reject invalid recurrence inputs in the sum of squares."""

    example = SQUARES, None


@InvalidInputSuite.cases(
    [
        ('n/(n-1)', 'division requires a nonzero constant'),
        ('0/0', 'division requires a nonzero constant'),
        ('n**-1', 'expected integer exponent from 0 to 12'),
        ('n^13', 'expected integer exponent from 0 to 12'),
        ('n +', 'invalid polynomial n'),
        ('n()', 'expected polynomial arithmetic'),
        ('n.__class__', 'unknown induction variable n.__class__'),
        ('1.5', 'expected polynomial arithmetic'),
        ('previous', 'unknown induction variable previous'),
        ('unknown', 'unknown induction variable unknown'),
        ('1 // 2', 'unsupported polynomial operator'),
    ],
)
class TestInvalidExpressions(InvalidInputSuite):
    """Require validation of all expressions in the closed form."""

    prefix = SQUARES.partition('formula:')[0] + 'formula: '


# !SECTION
