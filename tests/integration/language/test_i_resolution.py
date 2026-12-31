"""
:mod:`tests.integration.language.test_i_resolution` module.

Check local and standard module resolution through the CLI.
"""

from typing import Self

from tests.support.cli import cli_error, cli_output, invoke_json
from tests.support.workspace import WorkspaceSuite

# SECTION: TESTS


class TestImportDiagnostics(WorkspaceSuite):
    """Check lint diagnostics for local and standard imports."""

    def test_import_diagnostic(self: Self) -> None:
        """Locate errors in imported sources."""
        path = self.root / 'a.model'
        path.write_text(
            'ontology: X\nversion: 1\nimports:\n  b: b.model',
            encoding='utf8',
        )
        (self.root / 'b.model').write_text(
            'ontology: Y\nversion: 1\nclasses:\n   - C',
            encoding='utf8',
        )
        findings = invoke_json(list, 'lint', path, '--json', expected=2)
        assert findings[0]['path'].endswith('b.model')

    def test_unused_import(self: Self) -> None:
        """Identify unused imports."""
        path = self.root / 'a.model'
        path.write_text('ontology: X\nversion: 1\nimports:\n  g: std.geometry')
        assert 'W002' in cli_output('lint', path, expected=1)
        path.write_text(path.read_text().replace('std.geometry', 'std.unknown'))
        cli_error('lint', path)


# !SECTION
