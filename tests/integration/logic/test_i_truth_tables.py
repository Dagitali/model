"""
:mod:`tests.integration.logic.test_i_truth_tables` module.

Verify truth-table output, import resolution, and row limits.
"""

from pathlib import Path
from typing import Self
from unittest.mock import patch

from tests import EXAMPLES
from tests.support.cli import cli_error, cli_output, invoke, invoke_json

# SECTION: CONSTANTS

EXAMPLE = EXAMPLES / 'logic/propositions.model'

# !SECTION


# SECTION: TESTS


class TestTruthTableCommand:
    """Exercise truth tables through the CLI."""

    def test_aliases(
        self: Self,
        tmp_path: Path,
    ) -> None:
        """
        Keep formula labels independent of import order.

        Parameters
        ----------
        tmp_path : Path
            Project importing one module under two aliases.
        """
        (tmp_path / 'lib.model').write_text(
            'ontology: Lib\nversion: 1\npropositions:\n  - P\n  - Q\n',
            encoding='utf8',
        )
        path = tmp_path / 'root.model'
        args = ('truth-table', path)
        for first, second in [('a', 'z'), ('z', 'a')]:
            path.write_text(
                'ontology: Root\nversion: 1\nimports:\n'
                f'  {first}: lib.model\n  {second}: lib.model\n',
                encoding='utf8',
            )
            table = invoke_json(dict, *args, 'z.P xor a.P', '--json', '--max-rows', '2')
            assert table['variables'] == ['a.P']
            assert table['rows'] == [[False, False], [True, False]]
            assert table['classification'] == 'contradiction'
            report = invoke_json(
                dict,
                *args,
                'z.P',
                '--equivalent-to',
                'a.Q',
                '--cnf',
                '--dnf',
                '--json',
            )
            assert report['counterexample'] == {'a.Q': False, 'z.P': True}
            assert report['cnf'] == report['dnf'] == 'z.P'

    def test_default_limit(self: Self) -> None:
        """Reject eleven variables before allocating a single assignment."""
        names = [f'P{i}' for i in range(11)]
        source = 'ontology: Wide\nversion: 1\npropositions:\n' + ''.join(
            f'  - {name}\n' for name in names
        )
        args = ('truth-table', '-', ' or '.join(names), '--json')
        with patch('modellang_core.logic.truth_tables.product') as product:
            status, out, error = invoke(*args, source=source)
            product.assert_not_called()
        assert (status, out) == (2, '')
        assert '2048 rows required' in error and '1024' in error
        assert '--max-rows' in error
        result = invoke_json(dict, *args, '--max-rows', '2048', source=source)
        assert len(result['rows']) == 2048

    def test_imports(
        self: Self,
        tmp_path: Path,
    ) -> None:
        """
        Distinguish names from the local and imported namespaces.

        Parameters
        ----------
        tmp_path : Path
            Isolated directory containing both modules.
        """
        base = 'version: 1\npropositions:\n  - P\n'
        (tmp_path / 'lib.model').write_text('ontology: Lib\n' + base)
        path = tmp_path / 'root.model'
        path.write_text('ontology: Root\n' + base + 'imports:\n  lib: lib.model\n')
        table = invoke_json(dict, 'truth-table', path, 'lib.P xor P', '--json')
        assert table['variables'] == ['P', 'lib.P']
        assert table['classification'] == 'contingency'
        assert len(table['rows']) == 4
        result = invoke_json(
            dict,
            'truth-table',
            path,
            'lib.P',
            '--equivalent-to',
            'P',
            '--cnf',
            '--json',
        )
        assert result['counterexample'] == {'P': False, 'lib.P': True}
        assert result['cnf'] == 'lib.P'

    def test_invalid(self: Self) -> None:
        """Reject undeclared operands, predicates, and nonpositive limits."""
        args = ('truth-table', EXAMPLE)
        assert 'typed ontology' in cli_error(
            'truth-table',
            EXAMPLES / 'legacy/geometry.model',
            'true',
        )
        inconsistent = 'ontology: Invalid\nversion: 1\naxioms:\n  impossible: false\n'
        assert 'inconsistent premises' in cli_error(
            'truth-table',
            '-',
            'true',
            source=inconsistent,
        )
        assert 'undeclared' in cli_error(*args, 'P and Missing')
        assert 'positive' in cli_error(*args, 'P', '--max-rows', '0')
        assert 'limit of 3' in cli_error(*args, 'P or Q', '--max-rows', '3')
        assert 'propositional formula' in cli_error(
            'truth-table',
            EXAMPLES / 'logic/geometry.model',
            'Circle(C)',
        )

    def test_order(self: Self) -> None:
        """Keep column and row order independent of first occurrence."""
        args = ('truth-table', EXAMPLE, 'Q → P')
        expected = {
            'variables': ['P', 'Q'],
            'rows': [
                [False, False, True],
                [False, True, False],
                [True, False, True],
                [True, True, True],
            ],
            'classification': 'contingency',
        }
        assert invoke_json(dict, *args, '--json') == expected
        assert cli_output(*args).splitlines() == [
            'P\tQ\tQ → P',
            'false\tfalse\ttrue',
            'false\ttrue\tfalse',
            'true\tfalse\ttrue',
            'true\ttrue\ttrue',
            'Classification: contingency',
        ]

    def test_analysis(self: Self) -> None:
        """Compare implication and material disjunction despite the axioms."""
        args = ('truth-table', EXAMPLE, 'P → Q')
        assert cli_output(*args, '--analyze').splitlines() == [
            'Valid: false',
            'Satisfiable: true',
        ]
        assert invoke_json(
            dict,
            *args,
            '--equivalent-to',
            '¬P ∨ Q',
            '--cnf',
            '--dnf',
            '--max-terms',
            '3',
            '--json',
        ) == {
            'valid': False,
            'satisfiable': True,
            'equivalent': True,
            'cnf': '¬P ∨ Q',
            'dnf': '(¬P ∧ ¬Q) ∨ (¬P ∧ Q) ∨ (P ∧ Q)',
        }

    def test_comparison_scope(self: Self) -> None:
        """Compare the union and convert only the first formula."""
        args = ('truth-table', EXAMPLE, 'P', '--equivalent-to', 'Q')
        assert '4 rows required' in cli_error(*args, '--max-rows', '2')
        assert invoke_json(dict, *args, '--cnf', '--json') == {
            'valid': False,
            'satisfiable': True,
            'equivalent': False,
            'counterexample': {'P': False, 'Q': True},
            'cnf': 'P',
        }
        assert 'undeclared' in cli_error(
            'truth-table',
            EXAMPLE,
            'true',
            '--equivalent-to',
            'Missing',
        )

    def test_conversion_limits(self: Self) -> None:
        """Reject large forms without emitting a partial result."""
        args = ('truth-table', EXAMPLE)
        assert 'requires' in cli_error(*args, 'P', '--max-terms', '1')
        assert 'positive' in cli_error(*args, 'P', '--cnf', '--max-terms', '0')
        for formula, kind in [('P ∧ Q', 'CNF clauses'), ('P ∨ Q', 'DNF terms')]:
            error = cli_error(
                *args,
                formula,
                '--cnf',
                '--dnf',
                '--max-terms',
                '2',
                '--json',
            )
            assert f'3 {kind} required' in error and '--max-terms' in error


# !SECTION
