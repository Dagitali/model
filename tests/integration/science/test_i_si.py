"""
:mod:`tests.integration.science.test_i_si` module.

Test SI calculations and the generated unit ontology.

Notes
-----
Compare SI command results across the CLI and REPL.
"""

from collections.abc import Callable
from typing import Self

import pytest

from modellang_core.science.si import CATALOG
from tests import EXAMPLES, ROOT
from tests.support.cli import cli_error, cli_output, invoke
from tests.support.repl import run_script
from tools import build_si

# SECTION: TESTS


class TestMeasurement:
    """Exercise SI calculations and the generated unit ontology."""

    def test_catalog(self: Self) -> None:
        """List each catalog symbol in source order."""
        listing = cli_output('si', 'list')
        symbols = [row.split()[0] for row in listing.splitlines()]
        assert symbols == [symbol for symbol, *_ in CATALOG]

    def test_dimensions(self: Self) -> None:
        """Report incompatible dimension signatures."""
        for phrase in ('check J against W', 'convert 1 kg to s'):
            status, out, err = invoke('si', *phrase.split())
            assert (status, out) == (1, '')
            assert 'incompatible dimensions' in err

    def test_generated(self: Self) -> None:
        """Compare the generated SI ontology with its source catalog."""
        ontology: Callable[[], str] = build_si.ontology
        source = ROOT / 'modellang_core/stdlib/si.model'
        assert source.read_text(encoding='utf-8') == ontology()
        assert len({s for s, *_ in CATALOG}) == 29

    def test_import(self: Self) -> None:
        """Prove classifications through the standard SI import."""
        out = cli_output('run', EXAMPLES / 'sciences/si.model')
        assert '(7 rows)' in out
        assert 'StdSI.Meter' in out
        assert 'PROVED goal ¬StdSI.Newton' in out

    def test_repl(self: Self) -> None:
        """Calculate quantities interactively."""
        out = run_script('si')
        for result in ('1.25 m', '273.15 K', '5 K', '1000 m', 'MATCH'):
            assert result in out


class TestGrammar:
    """Verify measurement phrases and their accepted prepositions."""

    @pytest.mark.parametrize(
        ('phrase', 'answer'),
        [
            ('convert -1e-3 m to mm', '-1 mm'),
            ('add -1/2 °C to 1 K --interval', '0.5 K'),
            ('convert 0 °C to K', '273.15 K'),
            ('convert 1/3 m to cm', '100/3 cm'),
            ('convert 1 °C to K --interval', '1 K'),
            ('convert 1 km to m', '1000 m'),
            ('convert 1 from km to m', '1000 m'),
            ('add 25 cm to 1 m', '1.25 m'),
            ('add 1 m to 25 cm', '125 cm'),
            ('subtract 25 cm from 1 m', '0.75 m'),
            ('subtract 1 m from 25 cm', '-75 cm'),
            ('subtract -5 °C from 1 K --interval', '6 K'),
            ('check N against kg*m/s^2', 'MATCH m*kg*s^-2'),
            ('convert 1 km m', None),
            ('add 2 m from 1 m', None),
            ('subtract 3 m to 5 m', None),
            ('convert 1 to km from m', None),
            ('check kg s', None),
        ],
    )
    def test_prepositions(
        self: Self,
        phrase: str,
        answer: str | None,
    ) -> None:
        """
        Check measurement prepositions in both the CLI and REPL.

        Parameters
        ----------
        phrase : str
            Measurement command with valid or misplaced prepositions.
        answer : str or None
            Expected result, or None for a missing or invalid preposition.
        """
        for status, output, error in (
            invoke('si', *phrase.split()),
            invoke(source=f':si {phrase}\n:quit\n'),
        ):
            if answer is None:
                assert (status, output) == (2, '')
                assert 'expected' in error
            else:
                assert (status, output, error) == (0, answer + '\n', '')

    def test_unknown_operation(self: Self) -> None:
        """Report the supported operations in interactive mode."""
        assert 'expected convert, dimension' in cli_error(source=':si unknown\n')


# !SECTION
