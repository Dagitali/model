"""
:mod:`tests.integration.cli.test_i_inspection` module.

Inspect offline declarations and references using installed CLI conventions.
"""

from pathlib import Path
from typing import Self

from tests.support.cli import cli_error, cli_output, invoke_json

# SECTION: TESTS


class TestInspection:
    """Check declarations in context, including ambiguous imports."""

    def test_ambiguity(
        self: Self,
        tmp_path: Path,
    ) -> None:
        """
        Require qualification when two dictionaries define Cell.

        Parameters
        ----------
        tmp_path : Path
            Isolated module graph.
        """
        for name in ('Biology', 'Spreadsheet'):
            (tmp_path / f'{name}.model').write_text(
                f'ontology: {name}\nversion: 1\nclasses:\n  - Cell\n',
                encoding='utf8',
            )
        root = tmp_path / 'main.model'
        root.write_text(
            'ontology: Root\nversion: 1\nimports:\n  bio: Biology.model\n  sheet: Spreadsheet.model\n',
            encoding='utf8',
        )
        message = cli_error('show', root, 'Cell')
        assert (
            'ambiguous' in message
            and 'Biology.Cell' in message
            and 'Spreadsheet.Cell' in message
        )
        assert invoke_json(dict, 'show', root, 'bio.Cell')['name'] == 'Biology.Cell'

    def test_declarations(self: Self) -> None:
        """Find an inflection and resolve a qualified reference."""
        example = 'examples/standard.model'
        assert invoke_json(dict, 'map')['namespaces']['std.geometry'] == 'StdGeometry'
        assert invoke_json(dict, 'show', 'StdGeometry.Square')['symbol'] == 'Square'
        assert 'ambiguous' in cli_error('show', 'Square')
        assert 'StdGeometry' in cli_output('map', example)
        assert (
            invoke_json(list, 'find', 'examples/language/mice.model', 'mice')[0]['name']
            == 'Animals.Mouse'
        )
        ref = invoke_json(dict, 'references', example, 'geo.Square')
        assert ref['name'] == 'StdGeometry.Square'
        assert any(loc['uri'].endswith('/standard.model') for loc in ref['references'])

    def test_dependencies(self: Self) -> None:
        """Trace a conclusion back to an imported or local premise."""
        report = invoke_json(dict, 'dependencies', 'examples/geometry.model', 'goal_1')
        assert report['claims'][0]['support'] == dict(
            premises=[['isa', 'S', 'Square']],
            rules=['is_a(Square,Rectangle)'],
        )
        deduction = invoke_json(
            dict,
            'dependencies',
            'examples/logic/modus-tollens.model',
            'conclusion',
        )
        support = deduction['claims'][0]['support']
        assert support['rules'] == ['modus_tollens']
        assert support['premises'] == deduction['axioms']
        assert report['facts'][0] == ['isa', 'S', 'Square']
        assert report['claims'][0]['steps'][0][0] == 'is_a(Square,Rectangle)'

    def test_signatures(self: Self) -> None:
        """Inspect fixed arguments, formula types, and dimensional units."""
        square = invoke_json(dict, 'signature', 'examples/standard.model', 'alg.square')
        assert square['inputs'] == ['{-2, -1, 0, 1, 2}']
        assert square['output'] == '{0, 1, 2, 3, 4}'
        assert 'codomain: Outputs' in square['declaration']
        source = 'examples/logic/between.model'
        assert (
            invoke_json(dict, 'signature', source, 'Between')['inputs']
            == ['Geometry.Point'] * 3
        )
        assert invoke_json(dict, 'type', source, 'Between(A,B,C)')['type'] == 'Boolean'
        assert 'expects 3 arguments' in cli_error('type', source, 'Between(A,B)')
        assert invoke_json(dict, 'type', source, '2 + 3')['type'] == 'Rational'
        assert invoke_json(dict, 'type', 'm*m') == dict(
            expression='m*m',
            dimension='m^2',
            type='Area',
        )


# !SECTION
