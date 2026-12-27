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


# !SECTION
