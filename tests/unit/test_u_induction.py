"""
:mod:`tests.unit.test_u_induction` module.

Test induction over recurrences and constructor trees.

Notes
-----
Include claims that match the samples but fail beyond them.
"""

import contextlib
import io
from pathlib import Path
from typing import Any, Self

import pytest

from modellang_core import Database, discover, parse, run
from modellang_core.certificates import certificate
from modellang_core.editor import Doc
from tests.support.headers import compatibility_header

# SECTION: CONSTANTS


D = Path(__file__).resolve().parents[2] / 'examples' / 'induction'
T = (D / 'triangular.model').read_text()
S = (D / 'squares.model').read_text()
B = (D / 'trees.model').read_text()
LATE = T.replace(
    'previous + n + 1',
    'previous + n + 1 + (n-1)*(n-2)*(n-3)*(n-4)*(n-5)*(n-6)',
)
LIST = """ontology: Lists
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


def proof(s: str) -> dict[str, Any]:
    """
    Extract induction proofs from the compiled schema.

    Parameters
    ----------
    s : str
        Source text to interpret.

    Returns
    -------
    dict
        First proof record from the active namespace.
    """
    facts = parse(s)[1]
    assert hasattr(facts, 'schema')
    schema = facts.schema
    record = schema['induction'][schema['namespace']]['proofs'][0]
    assert isinstance(record, dict)
    return record


# !SECTION


# SECTION: TESTS


class TestInduction:
    """Exercise induction over recurrences and constructor trees."""

    def test_from_discovery(self: Self) -> None:
        """Test a recurrence proposed by discovery."""
        assert {r['status'] for r in discover(T)} == {'SUPPORTED'}
        rows = discover(T, prove=True)
        assert [r['kind'] for r in rows if r['status'] == 'PROVED'] == ['polynomial']
        assert rows[-1]['proof'] == proof(T)
        assert len(proof(T)['cases']) == 2

    def test_data_alone(self: Self) -> None:
        """Keep observations separate from proof."""
        assert all(
            r['status'] == 'SUPPORTED'
            for r in discover(T.split('induction:')[0], prove=True)
        )

    def test_mismatch_after_last_sample(self: Self) -> None:
        """Detect failure beyond the sampled terms."""
        assert proof(LATE)['counterexample'] == dict(n=8, actual='756', claimed='36')
        assert discover(LATE, prove=True)[-1]['status'] == 'REFUTED'

    def test_conflict(self: Self) -> None:
        """Identify conflicting sequence claims."""
        with pytest.raises(ValueError, match='conflicts'):
            parse(T.replace('previous + n + 1', 'previous + n'))

    def test_base(self: Self) -> None:
        """Verify the base case."""
        p = proof(S.replace('base: 0', 'base: 1'))
        assert p['status'] == 'REFUTED'
        assert p['counterexample']['n'] == 0

    def test_closed_form(self: Self) -> None:
        """Check a proposed closed form."""
        assert proof(S)['status'] == 'PROVED'
        assert proof(S.replace(' / 6', ' / 3'))['counterexample']['n'] == 1

    def test_fractional_start_value(self: Self) -> None:
        """Handle a fractional initial term."""
        src = (
            S.split('    start:')[0]
            + '    start: 4\n    base: 2/3\n    step: previous + 1/6\n    formula: n/6\n'
        )
        assert proof(src)['status'] == 'PROVED'

    def test_tree(self: Self) -> None:
        """Prove a tree invariant."""
        p = proof(B)
        assert p['status'] == 'PROVED'
        assert [r['case'] for r in p['cases']] == ['Leaf', 'Branch']
        for child in ('left', 'right'):
            assert child + '.leaves' in p['cases'][1]['detail']

    def test_list(self: Self) -> None:
        """Prove a list invariant."""
        assert proof(LIST)['status'] == 'PROVED'
        assert proof(LIST.replace('tail.doubled + 2', 'tail.doubled + 1'))[
            'counterexample'
        ]['children'] == ['Nil']

    def test_structure_base(self: Self) -> None:
        """Check the initial constructor case."""
        assert (
            proof(
                B.replace('branches + 1\n', 'branches + 2\n').replace(
                    'right.branches + 2',
                    'right.branches + 1',
                ),
            )['counterexample']['constructor']
            == 'Leaf'
        )

    def test_incomplete_invariant(self: Self) -> None:
        # The two measures remain zero but the claim alone is too weak.
        """Detect incomplete invariants."""
        s = LIST.replace('tail.length + 1', 'tail.length').replace(
            'tail.doubled + 2',
            'tail.doubled + tail.length',
        )
        assert proof(s)['status'] == 'UNKNOWN'

    @pytest.mark.parametrize(
        's',
        (
            B.replace('        Leaf: 1\n', ''),
            B.replace('      Leaf: []\n', ''),
            B.replace('right.leaves', 'other.leaves'),
            B.replace('[left, right]', '[left, left]'),
            B.replace('structure: Tree', 'structure: Bad'),
            B.replace('left.leaves', 'leaves'),
            B.replace('        Leaf: 1', '        Leaf: right.leaves'),
        ),
    )
    def test_structure_errors(
        self: Self,
        s: str,
    ) -> None:
        """
        Reject malformed inductive structures.

        Parameters
        ----------
        s : str
            Input for this case.
        """
        with pytest.raises(ValueError):
            parse(s)

    @pytest.mark.parametrize(
        'formula',
        (
            'n/(n-1)',
            '0/0',
            'n**-1',
            'n^13',
            'n()',
            'n.__class__',
            '1.5',
            'previous',
            'unknown',
            '1 // 2',
        ),
    )
    def test_no_unchecked_expressions(
        self: Self,
        formula: str,
    ) -> None:
        """
        Require validation of all expressions.

        Parameters
        ----------
        formula : str
            Input for this case.
        """
        with pytest.raises(ValueError):
            parse(S.split('formula:')[0] + 'formula: ' + formula + '\n')

    @pytest.mark.parametrize(
        's',
        (
            T.replace('version: 1', compatibility_header(22)),
            T.replace('start: 1', 'start: 0'),
            T.replace('sequence: triangular', 'sequence: missing'),
            S.replace('    base: 0\n', ''),
            S.replace('previous', 'previous^2'),
            S.replace('start: 0', 'start: -1'),
        ),
    )
    def test_input_errors(
        self: Self,
        s: str,
    ) -> None:
        """
        Reject invalid induction inputs.

        Parameters
        ----------
        s : str
            Input for this case.
        """
        with pytest.raises(ValueError):
            parse(s)

    def test_no_horn_certificate(self: Self) -> None:
        """Prevent Horn export for induction evidence."""
        with pytest.raises(ValueError):
            certificate(parse(T))

    def test_prove_exit(self: Self) -> None:
        """Check the proof command exit status."""
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            assert run(T, prove_only=True)
            assert not run(LATE, prove_only=True)
        assert 'Counterexample' in buf.getvalue()

    def test_editor(self: Self) -> None:
        """Expose induction results in the editor."""
        assert Doc(D / 'trees.model', B).proofs()[0]['status'] == 'PROVED'

    def test_history(self: Self) -> None:
        """Preserve induction results across revisions."""
        with Database(':memory:') as db:
            db.load(LATE)
            db.load(T)
            assert db.induction('Triangular', at=1)['proofs'][0]['status'] == 'REFUTED'
            assert db.induction('Triangular')['proofs'][0]['status'] == 'PROVED'
            assert db.query('DISCOVER ALL FROM Triangular')['rows'][-1][
                'proof'
            ] == proof(T)


# !SECTION
