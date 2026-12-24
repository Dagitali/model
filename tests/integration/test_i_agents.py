"""
:mod:`tests.integration.test_i_agents` module.

Test knowledge and belief in finite models.

Notes
-----
Exercise nested queries, missing relations and invalid frames.
"""

from contextlib import nullcontext
from typing import Self

import pytest

from modellang_core import Database, decode_modal, encode_modal, parse
from modellang_core.modal import collect_agents, parse_formula, query
from modellang_core.syntax import tree
from tests import EXAMPLES
from tests.support.cli import cli_error, cli_output, invoke_json
from tests.support.examples import modal_frame, relations
from tests.support.headers import compatibility_header
from tests.support.repl import run_script
from tests.support.subtests import SubtestSuite
from tests.support.workspace import FileSuite

# SECTION: CONSTANTS


FILE = EXAMPLES / 'modal/agents.model'
SRC = FILE.read_text(encoding='utf8')
BASE = SRC.split('prove:')[0]


# !SECTION


# SECTION: TESTS


class TestAgent(SubtestSuite, FileSuite):
    """Exercise knowledge and belief in finite models."""

    filename = 'reports.modeldb'

    def test_actual(self: Self) -> None:
        """Check the actual world's knowledge claims."""
        f = modal_frame(BASE)
        for text, status in [
            ('Raining', 'PROVED'),
            ('Alice knows Raining', 'PROVED'),
            ('Bob knows Raining', 'REFUTED'),
            ('Bob knows not Raining', 'REFUTED'),
            ('Bob believes not Raining', 'PROVED'),
            ('Bob believes Raining', 'REFUTED'),
            ('Bob knows Cloudy', 'PROVED'),
        ]:
            assert query(f, 'Actual', text)['status'] == status, text

    @pytest.mark.parametrize(
        'a, b',
        [
            ('version: 1', compatibility_header(26)),
            ('Alice:', 'not:'),
            ('belief: [Dry]', 'belief: []'),
            ('belief: [Dry]', 'belief: [Elsewhere]'),
            ('- [Actual, Dry]', '- [Actual]'),
            ('- [Actual, Dry]', '- []'),
            ('- [Actual, Dry]', '- [Nowhere]'),
            ('- [Actual, Dry]', '- [Dry, Dry]'),
            ('- [Actual, Dry]', '- [Actual, Dry]\n      - [Actual]'),
            ('Dry: [Dry]', 'Dry: [Actual, Dry]'),
            ('      Dry: [Dry]\n', ''),
            ('knowledge:', 'memory:'),
        ],
    )
    def test_bad_frames(
        self: Self,
        a: str,
        b: str,
    ) -> None:
        """
        Reject invalid agent frames.

        Parameters
        ----------
        a, b : str
            Original text and its replacement.
        """
        with pytest.raises(ValueError):
            modal_frame(BASE.replace(a, b))

    def test_english(self: Self) -> None:
        """Translate statements about agents."""
        for s in [
            'Alice knows that Bob believes that it is not raining.',
            'Bob believes that Ada is a teacher.',
            'Alice knows that it rains.',
        ]:
            formula = encode_modal(s)
            assert parse_formula(encode_modal(decode_modal(formula))) == parse_formula(
                formula,
            )
        assert (
            decode_modal('Alice knows Bob believes ¬Raining')
            == 'Alice knows that Bob believes that it is not raining.'
        )
        assert encode_modal('Alice knows that it rains.') == 'Alice knows Raining'

    def test_generic_edges(self: Self) -> None:
        """Check generic accessibility edges."""
        f = modal_frame(BASE + 'accessibility:\n  Actual: [Dry]\n')
        assert query(f, 'Actual', 'necessarily Raining')['status'] == 'REFUTED'
        assert query(f, 'Actual', 'Alice knows Raining')['status'] == 'PROVED'
        assert (
            query(f, 'Actual', 'possibly Bob believes not Raining')['alternatives'][0][
                'world'
            ]
            == 'Dry'
        )

    def test_kd45_exhaustive(self: Self) -> None:
        """Exhaustively check KD45 belief relations."""
        for edges, serial, transitive in relations('ABC'):
            euclidean = all(
                set(row) <= set(edges[b]) for row in edges.values() for b in row
            )
            src = 'Ann:\n  belief:\n' + ''.join(
                f'    {a}: [{', '.join(v)}]\n' for a, v in edges.items()
            )
            expectation = (
                nullcontext()
                if serial and transitive and euclidean
                else pytest.raises(ValueError)
            )
            with self.subtests.test(edges=edges), expectation:
                collect_agents(tree(src), edges)

    def test_laws(self: Self) -> None:
        """Check modal laws for agents."""
        rows = parse(SRC + '  - Bob believes P implies P\n')[1].modal_results
        assert [r['status'] for r in rows] == ['PROVED'] * 17 + ['REFUTED']
        witness = rows[-1]['countermodel']
        assert witness['assignment']['Dry']['P']
        assert not witness['assignment']['Actual']['P']
        assert witness['agents']['Bob']['belief']['Actual'] == ['Dry']

    def test_missing_relation(self: Self) -> None:
        """Handle an absent accessibility relation."""
        f = modal_frame(BASE.replace('    belief: [Dry]\n', ''))
        for expr in [
            'Bob believes P',
            'Unknown knows P',
            'necessarily Unknown knows P',
            'Alice knows (Bob believes P)',
            'Bob knows',
        ]:
            with self.subtests.test(expr=expr), pytest.raises(ValueError):
                query(f, 'Actual', expr)

    def test_negation_scope(self: Self) -> None:
        """Keep negation within its intended scope."""
        assert parse_formula('not Bob knows P') != parse_formula('Bob knows not P')
        assert parse_formula('Bob knows P and Q') == parse_formula(
            '(Bob knows P) and Q',
        )
        assert parse_formula('Alice knows Bob believes P') == parse_formula(
            'Alice knows (Bob believes P)',
        )

    def test_nested(self: Self) -> None:
        """Evaluate nested beliefs."""
        f = modal_frame(BASE)
        result = query(f, 'Actual', 'Bob believes (Alice knows not Raining)')
        assert result['status'] == 'PROVED'
        assert result['alternatives'] == [
            dict(world='Actual', agent='Bob', operator='believes', worlds=['Dry']),
            dict(world='Dry', agent='Alice', operator='knows', worlds=['Dry']),
        ]
        assert (
            query(f, 'Actual', 'Bob believes (actually Raining)')['status'] == 'PROVED'
        )

    def test_open(self: Self) -> None:
        """Preserve uncertainty in an open frame."""
        f = modal_frame(BASE.replace('complete', 'open'))
        assert query(f, 'Actual', 'Bob knows Raining')['status'] == 'UNKNOWN'
        assert query(f, 'Actual', 'Bob believes not Raining')['status'] == 'UNKNOWN'
        assert query(f, 'Actual', 'Alice knows Raining')['status'] == 'PROVED'

    def test_premise(self: Self) -> None:
        """Distinguish modal premises from goals."""
        src = BASE.replace('complete', 'open').replace(
            'facts: [Raining, Cloudy]',
            'facts:\n      - Bob knows Raining',
        )
        assert query(modal_frame(src), 'Dry', 'Raining')['status'] == 'PROVED'
        with pytest.raises(ValueError, match='inconsistent'):
            modal_frame(src.replace('facts: [Cloudy]', 'facts:\n      - not Raining'))

    def test_persistence(self: Self) -> None:
        """Preserve agent relations in stored snapshots."""
        with Database(self.path, create=True) as db:
            db.load(BASE)
            db.load(BASE.replace('belief: [Dry]', 'belief: [Actual]'))
            for rev, expected in [(1, 'REFUTED'), (2, 'PROVED')]:
                result = db.modal('RainReport', 'Actual', 'Bob believes Raining', rev)
                assert result['status'] == expected

    def test_cli(self: Self) -> None:
        """Run agent queries through the CLI."""
        result = invoke_json(dict, 'modal', 'agents', FILE)
        assert result['Bob']['knowledge']['Dry'] == ['Actual', 'Dry']
        goal = 'Alice knows (Bob believes not Raining)'
        result = invoke_json(dict, 'modal', 'ask', FILE, 'Actual', goal)
        assert result['status'] == 'PROVED'
        cli_output('modal', 'agents', '--help')
        cli_error('modal', 'ask', FILE, 'Actual', 'Eve knows P')

    def test_repl(self: Self) -> None:
        """Query beliefs in an interactive session."""
        out = run_script('agents', FILE)
        assert '"status": "REFUTED"' in out
        assert '"operator": "believes"' in out
        assert '"status": "PROVED"' in out


# !SECTION
