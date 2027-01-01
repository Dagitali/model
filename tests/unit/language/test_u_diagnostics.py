"""
:mod:`tests.unit.language.test_u_diagnostics` module.

Test source coordinates in validation errors.
"""

from typing import Self

from modellang_core.language.diagnostics import error

# SECTION: TESTS


class TestSourceDiagnostics:
    """Exercise source diagnostics."""

    def test_unknown_section(self: Self) -> None:
        """Locate the offending token on the reported line."""
        issue = error(
            ValueError('line 2: unknown section bogus'),
            'ontology: Test\n  bogus: value',
            None,
        )
        assert (issue.path, issue.line, issue.column) == ('<stdin>', 2, 3)
        assert issue.code == 'E001'


# !SECTION
