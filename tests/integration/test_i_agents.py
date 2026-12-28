"""
:mod:`tests.integration.test_i_agents` module.

Test knowledge and belief in finite models.

Notes
-----
Exercise nested queries, missing relations, and invalid frames.
"""

from collections.abc import Callable
from contextlib import nullcontext
from typing import Self

import pytest

from modellang_core import Database, decode_modal, encode_modal, syntax
from modellang_core.logic import modal
from modellang_core.logic.modal import parse_formula, query
from modellang_core.logic.modal_language import inspect_frame
from tests import EXAMPLES
from tests.support import checked_field
from tests.support.cli import cli_error, cli_output, invoke_json
from tests.support.examples import (
    InvalidParseSuite,
    modal_frame,
    modal_results,
    relations,
)
from tests.support.headers import compatibility_header
from tests.support.repl import run_script
from tests.support.subtests import SubtestSuite
from tests.support.workspace import FileSuite

# SECTION: CONSTANTS


collect_agents: Callable[[syntax.Node, dict[str, list[str]]], object] = (
    modal.collect_agents
)
tree: Callable[[str], syntax.Node] = syntax.tree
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
        ('original', 'invalid', 'reason'),
        [
            ('- [Dry]', '- [Dry, Dry]', 'distinct identifiers'),
            ('- [Dry]', '- [Actual]', 'overlapping knowledge cells'),
            ('- [Dry]', '- [Missing]', 'unknown knowledge world'),
            ('belief: [Dry]', 'belief: [Dry, Dry]', 'distinct identifiers'),
            ('Dry: [Dry]', 'Dry: []', 'nonempty belief set'),
            ('Dry: [Dry]', 'Dry: [Missing]', 'unknown belief target'),
            ('Dry: [Dry]', 'Dry: [Actual, Dry]', 'KD45'),
        ],
    )
    def test_alternative_diagnostic(
        self: Self,
        original: str,
        invalid: str,
        reason: str,
    ) -> None:
        """
        Point to the offending knowledge cell or belief declaration.

        Parameters
        ----------
        original, invalid : str
            Valid declaration and its malformed replacement.
        reason : str
            Expected validation message fragment.
        """
        source = BASE.replace(original, invalid, 1)
        (error,) = invoke_json(list, 'lint', '-', '--json', source=source, expected=2)
        assert error['code'] == 'E001'
        assert reason in error['message']
        line = source.splitlines()[error['line'] - 1]
        assert line == error['source']
        assert line[error['column'] - 1 :] == invalid

    def test_cli(self: Self) -> None:
        """Run agent queries through the CLI."""
        result = invoke_json(dict, 'modal', 'agents', FILE)
        assert result['Bob']['knowledge']['Dry'] == ['Actual', 'Dry']
        goal = 'Alice knows (Bob believes not Raining)'
        result = invoke_json(dict, 'modal', 'ask', FILE, 'Actual', goal)
        assert result['status'] == 'PROVED'
        cli_output('modal', 'agents', '--help')
        cli_error('modal', 'ask', FILE, 'Actual', 'Eve knows P')

    def test_countermodel_snapshot(self: Self) -> None:
        """Keep edits to a countermodel out of the frame and its trace."""
        frame = modal_frame(BASE.replace('modal:', 'modal:\n  domain: [Alice]'))
        result = query(frame, 'Actual', 'Bob knows Raining')
        assert result['status'] == 'REFUTED'
        witness = checked_field(result, 'countermodel', dict)
        witness['accessibility']['Actual'].append('Dry')
        witness['domain'].clear()
        witness['agents']['Bob']['knowledge']['Actual'].remove('Dry')
        assert frame['edges']['Actual'] == []
        assert frame['domain'] == ['Alice']
        assert witness['agents']['Bob']['knowledge']['Dry'] == ['Actual', 'Dry']
        steps = checked_field(result, 'alternatives', list)
        assert steps[0]['worlds'] == ['Actual', 'Dry']
        assert query(frame, 'Actual', 'Bob knows Raining')['status'] == 'REFUTED'

    def test_english(self: Self) -> None:
        """Translate statements about agents."""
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
        result = query(f, 'Actual', 'possibly Bob believes not Raining')
        assert checked_field(result, 'alternatives', list)[0]['world'] == 'Dry'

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

    def test_inspection_snapshot(self: Self) -> None:
        """Editing a uniform belief row must not affect any other row."""
        program = syntax.parse(BASE)
        agents = inspect_frame(program, ['agents'])
        belief = agents['Bob']['belief']
        belief['Actual'].clear()
        assert belief['Dry'] == ['Dry']
        assert inspect_frame(program, ['agents'])['Bob']['belief']['Actual'] == ['Dry']

    def test_laws(self: Self) -> None:
        """Check modal laws for agents."""
        rows = modal_results(SRC + '  - Bob believes P implies P\n')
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

    def test_missing_worlds(self: Self) -> None:
        """Locate an agent declaration that has no frame."""
        source = 'ontology: Empty\nversion: 1\nagents:\n  Bob:\n    belief: [Dry]\n'
        (error,) = invoke_json(list, 'lint', '-', '--json', source=source, expected=2)
        assert 'modal sections require worlds' in error['message']
        assert (error['line'], error['column'], error['source']) == (3, 1, 'agents:')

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

    def test_persistence(self: Self) -> None:
        """Preserve agent relations in stored snapshots."""
        with Database(self.path, create=True) as db:
            db.load(BASE)
            db.load(BASE.replace('belief: [Dry]', 'belief: [Actual]'))
            for rev, expected in [(1, 'REFUTED'), (2, 'PROVED')]:
                result = db.modal('RainReport', 'Actual', 'Bob believes Raining', rev)
                assert result['status'] == expected

    def test_premise(self: Self) -> None:
        """Distinguish modal premises from goals."""
        src = BASE.replace('complete', 'open').replace(
            'facts: [Raining, Cloudy]',
            'facts:\n      - Bob knows Raining',
        )
        assert query(modal_frame(src), 'Dry', 'Raining')['status'] == 'PROVED'
        with pytest.raises(ValueError, match='inconsistent'):
            modal_frame(src.replace('facts: [Cloudy]', 'facts:\n      - not Raining'))

    def test_query_snapshot(self: Self) -> None:
        """Editing one trace must not change a later knowledge verdict."""
        frame = modal_frame(BASE)
        result = query(frame, 'Actual', 'Bob knows Raining')
        assert result['status'] == 'REFUTED'
        steps = checked_field(result, 'alternatives', list)
        steps[0]['worlds'].remove('Dry')
        assert query(frame, 'Actual', 'Bob knows Raining')['status'] == 'REFUTED'

    def test_repl(self: Self) -> None:
        """Query beliefs in an interactive session."""
        out = run_script('agents', FILE)
        assert '"status": "REFUTED"' in out
        assert '"operator": "believes"' in out
        assert '"status": "PROVED"' in out


@InvalidParseSuite.cases(
    [
        ('version: 1', compatibility_header(26), 'agents require a typed ontology'),
        ('Alice:', 'not:', 'reserved agent not'),
        ('belief: [Dry]', 'belief: []', 'nonempty belief set'),
        ('belief: [Dry]', 'belief: [Elsewhere]', 'unknown belief target Elsewhere'),
        ('- [Actual, Dry]', '- [Actual]', 'missing knowledge worlds'),
        ('- [Actual, Dry]', '- []', 'empty knowledge cell'),
        ('- [Actual, Dry]', '- [Nowhere]', 'unknown knowledge world Nowhere'),
        ('- [Actual, Dry]', '- [Dry, Dry]', 'distinct identifiers'),
        (
            '- [Actual, Dry]',
            '- [Actual, Dry]\n      - [Actual]',
            'overlapping knowledge cells',
        ),
        ('Dry: [Dry]', 'Dry: [Actual, Dry]', 'KD45 requires identical belief sets'),
        ('      Dry: [Dry]\n', '', 'missing belief worlds'),
        ('knowledge:', 'memory:', 'expected knowledge or belief'),
    ],
)
class TestInvalidAgentFrames(InvalidParseSuite):
    """Reject invalid agent frames during parsing."""

    example = BASE, FILE


# !SECTION
