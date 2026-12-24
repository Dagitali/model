"""
:mod:`tests.integration.test_i_category` module.

Test finite categories and the facts derived from them.

Notes
-----
Check identities, inverses and witnesses to failures of associativity.
"""

from collections.abc import Mapping
from itertools import product
from typing import Self

import pytest

from modellang_core.category import check_table, evaluate
from modellang_core.certificates import checked
from modellang_core.logic import close
from tests import EXAMPLES
from tests.support.cli import cli_error, cli_output
from tests.support.examples import ExampleSuite
from tests.support.repl import run_script

# SECTION: CONSTANTS


FILE = EXAMPLES / 'math/category.model'
SRC = FILE.read_text(encoding='utf-8').split('prove:')[0]
HEADER = SRC.split('  Chain:')[0]


# !SECTION


# SECTION: TESTS


class TestCategory(ExampleSuite):
    """Exercise finite categories and the facts derived from them."""

    example = SRC, FILE

    def test_chain(self: Self) -> None:
        """Compose arrows in a chain."""
        facts = self.program[1]
        assert hasattr(facts, 'categories')
        chain = facts.categories['Chain']
        assert (len(chain.table), chain.triples) == (20, 35)
        assert chain.compose('f', 'g') == 'fg'
        assert chain.compose('idA', 'f') == 'f'
        assert chain.compose('f', 'idB') == 'f'
        assert chain.compose('fg', 'h') == chain.compose('f', 'gh')
        with pytest.raises(ValueError):
            chain.compose('g', 'f')

    def test_proofs(self: Self) -> None:
        """Check proofs about derived category facts."""
        composition = 'Diagrams.f_then_g'
        assert {
            ('isa', 'Diagrams.Chain', 'StdCategory.VerifiedCategory'),
            ('isa', 'Diagrams.flip', 'StdCategory.Isomorphism'),
            ('isa', 'Diagrams.idA', 'StdCategory.Identity'),
            ('StdCategory.first', composition, 'Diagrams.f'),
            ('StdCategory.second', composition, 'Diagrams.g'),
            ('StdCategory.result', composition, 'Diagrams.fg'),
        } <= self.proof.keys()
        assert ('isa', 'Diagrams.f', 'StdCategory.Isomorphism') not in self.proof

    def test_empty_and_discrete(self: Self) -> None:
        """Handle empty and discrete categories."""
        program = checked(
            HEADER
            + '  Empty:\n    objects: []\n  Singleton:\n    objects:\n      X: unit\n',
            FILE,
        )
        assert evaluate(['table', 'Empty'], program) == 'No composable pairs.'
        assert (
            '1 object, 1 morphism, 1 composable pair, 1 composable triple '
            in evaluate(['report'], program)
        )
        assert evaluate(['table', 'Singleton'], program) == 'unit then unit = unit'

    def test_distinct_inverses(self: Self) -> None:
        """Distinguish inverse arrows."""
        program = checked(
            HEADER
            + """  Pair:
    composition:
      forward then back: one
      back then forward: two
    morphisms:
      forward: X → Y
      back: Y -> X
    objects:
      X: one
      Y: two
""",
            FILE,
        )
        proof = close(*program[1:3])[0]
        assert ('StdCategory.inverse_of', 'Diagrams.forward', 'Diagrams.back') in proof

    def test_associativity_witness(self: Self) -> None:
        """Report a witness to failed associativity."""
        src = SRC.replace(
            '      fgh: A -> D',
            '      fgh: A -> D\n      alt: A -> D',
        ).replace('f then gh: fgh', 'f then gh: alt')
        with pytest.raises(ValueError, match=r'associativity fails.*= fgh.*= alt'):
            checked(src, FILE)

    def test_three_element_tables(self: Self) -> None:
        # Every possible binary operation on three arrows with a fixed unit.
        """Enumerate small composition tables."""
        names = ('e', 'a', 'b')
        arrows = {f: ('X', 'X') for f in names}
        for results in product(names, repeat=4):
            table = dict(zip(product(('a', 'b'), ('a', 'b')), results, strict=False))

            def op(
                x: str,
                y: str,
                table: Mapping[tuple[str, str], str] = table,
            ) -> str:
                """
                Compose two elements using the table and its identity.

                Parameters
                ----------
                x : str
                    First element in the composition.
                y : str
                    Second element in the composition.
                table : dict, optional
                    Product indexed by a pair of nonidentity elements.

                Returns
                -------
                str
                    Element produced by the composition.
                """
                return y if x == 'e' else x if y == 'e' else table[x, y]

            associative = all(
                op(op(x, y), z) == op(x, op(y, z))
                for x, y, z in product(names, repeat=3)
            )
            if associative:
                assert check_table({'X': 'e'}, arrows, table).triples == 27
            else:
                with pytest.raises(ValueError, match='associativity'):
                    check_table({'X': 'e'}, arrows, table)

    def test_identity_failures(self: Self) -> None:
        """Detect violations of identity laws."""
        for pair, side in [('keep then flip', 'right'), ('flip then keep', 'left')]:
            with pytest.raises(ValueError, match=side + ' identity fails'):
                checked(SRC + f'      {pair}: keep\n', FILE)
        checked(SRC + '      flip then keep: flip\n', FILE)

    def test_missing(self: Self) -> None:
        """Detect missing composition entries."""
        with pytest.raises(ValueError, match='missing composition f then g'):
            checked(SRC.replace('      f then g: fg\n', ''), FILE)

    def test_invalid_types(self: Self) -> None:
        """Reject arrows with incompatible endpoints."""
        for old, new, why in [
            ('f then g: fg', 'g then f: fg', 'cannot compose'),
            ('f then g: fg', 'f then g: gh', 'must have type'),
            ('f then g: fg', 'f then g: bad', 'unknown morphism'),
            ('A -> B', 'X -> B', 'undeclared endpoint'),
        ]:
            with pytest.raises(ValueError, match=why):
                checked(SRC.replace(old, new), FILE)

    @pytest.mark.parametrize(
        'old, new',
        [
            ('std.category', 'std.si'),
            ('B: idB', 'B: idA'),
            ('Bit: keep', 'A: keep'),
            ('fgh: A', 'f_then_g: A'),
            ('objects:', 'points:'),
            ('g then h', 'g after h'),
            ('f then gh: fgh', 'f then g: fg'),
        ],
    )
    def test_bad_declarations(
        self: Self,
        old: str,
        new: str,
    ) -> None:
        """
        Reject malformed categories.

        Parameters
        ----------
        old, new : str
            Original text and its replacement.
        """
        with pytest.raises(ValueError):
            checked(SRC.replace(old, new), FILE)

    def test_cli(self: Self) -> None:
        """Run category commands."""
        assert (
            cli_output('category', 'compose', FILE, 'f', 'then', 'g')
            == 'f then g = fg\n'
        )
        assert '35 composable triples' in cli_output('category', 'report', FILE)
        assert 'flip then flip = keep' in cli_output(
            'category',
            'table',
            FILE,
            'Toggle',
        )
        with pytest.raises(ValueError, match='expected report'):
            evaluate(['compose', 'f'], self.program)
        for args in [
            ('g', 'then', 'f'),
            ('f', 'then', 'flip'),
            ('f', 'and', 'g'),
            ('bad', 'then', 'f'),
        ]:
            cli_error('category', 'compose', FILE, *args)

    def test_repl(self: Self) -> None:
        """Inspect a category interactively."""
        out = run_script('category', FILE)
        for phrase in [
            'f then g = fg',
            'flip then flip = keep',
            'PROVED Chain is_a cat.VerifiedCategory',
            'flip is inverse to flip',
        ]:
            assert phrase in out


# !SECTION
