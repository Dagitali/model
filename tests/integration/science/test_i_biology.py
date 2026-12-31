"""
:mod:`tests.integration.science.test_i_biology` module.

Test taxonomic membership and anatomical composition.

Notes
-----
Exercise nested parts, skipped ranks, and imported names.
"""

from collections.abc import Callable
from functools import partial
from typing import Self

import pytest

from modellang_core.language.validation import checked
from modellang_core.logic.horn import Program
from modellang_core.reasoning.answers import answer
from modellang_core.science import biology
from modellang_core.science.biology import RANKS
from tests import EXAMPLES
from tests.support import InvalidInputSuite
from tests.support.cli import cli_error, cli_output
from tests.support.examples import ExampleSuite, InvalidDeclarationSuite
from tests.support.repl import ReplSuite, run_script

# SECTION: CONSTANTS


describe: Callable[[Program, str, str], str] = biology.describe

FILE = EXAMPLES / 'sciences/biology.model'
SRC = FILE.read_text(encoding='utf8')
HEADER = """ontology: Sample
version: 1
imports:
  b: std.biology
"""
SMALL = (
    HEADER
    + """biology:
  taxonomy:
    Cats: family
    Cat: species in Cats
  organisms:
    Kit: Cat
  anatomy:
    Pump: Heart part_of Kit
    Wall: Tissue part_of Pump
"""
)


# !SECTION


# SECTION: TESTS


@InvalidInputSuite.cases(
    [
        ('Kit b.part_of Kit', 'CONTRADICTION'),
        ('Kit b.part_of Wall', 'CONTRADICTION'),
        ('Cats b.parent_taxon Cat', 'CONTRADICTION'),
        ('Wall b.has_part Kit', 'CONTRADICTION'),
        ('Cats is_a b.Genus', 'conflicting ranks'),
        (
            'Animals is_a b.Kingdom\n  - Cat b.parent_taxon Animals',
            'incompatible values',
        ),
    ],
)
class TestInvalidRelationships(InvalidInputSuite):
    """Detect cycles, conflicting ranks, and multiple parents."""

    prefix = SMALL + 'facts:\n  - '
    parse_input = staticmethod(partial(checked, path=FILE))


@InvalidDeclarationSuite.cases(
    [
        ('species in Cats', 'order in Cats', 'more specific rank'),
        ('family', 'bogus', 'expected RANK'),
        ('Heart', 'Unknown', 'expected an anatomical class'),
        ('Kit: Cat', 'Kit: Wall', 'Sample.Wall violates range StdBiology.Taxon'),
        (
            'Cat: species',
            'Cat: species in Missing\n    Extra: species',
            'Missing: expected individual',
        ),
        ('Pump: Heart', 'Kit: Heart', 'duplicate biology name Kit'),
        ('  b: std.biology', '  b: std.si', 'requires a direct import of std.biology'),
    ],
)
class TestInvalidBiology(InvalidDeclarationSuite):
    """Reject malformed biological declarations for the expected reason."""

    example = SMALL, FILE


class TestBiology(ExampleSuite):
    """Exercise taxonomic membership and anatomical composition."""

    example = SRC, FILE

    def test_cli(self: Self) -> None:
        """Run the biology commands."""
        out = cli_output('biology', 'lineage', FILE, 'Luna')
        assert 'Domain · Eukaryota' in out
        cli_error('biology', 'parts', FILE, 'Mammalia')
        cli_error('biology', 'lineage', FILE, 'LunaHeart')

    def test_inverse_uses_plain_facts(self: Self) -> None:
        """Infer inverse relationships from ordinary facts."""
        program = checked(
            HEADER
            + """facts:
  - AnimalOne is_a b.Organism
  - HeartOne is_a b.Heart
  - AnimalOne has_a b.has_component HeartOne
""",
            FILE,
        )
        assert 'DIRECT · AnimalOne' in describe(program, 'containers', 'HeartOne')

    def test_lineage(self: Self) -> None:
        """Trace the ranks in a lineage."""
        lines = describe(self.program, 'lineage', 'Luna').splitlines()
        assert [s.split(' · ')[0] for s in lines] == list(RANKS)
        assert lines[-1] == 'Species · Felis_catus'
        assert lines[:-1] == describe(self.program, 'lineage', 'Felis').splitlines()

    def test_membership(self: Self) -> None:
        """Infer taxonomic membership."""
        luna = 'CatAnatomy.Luna'
        kingdom = 'CatAnatomy.Animalia'
        assert ('StdBiology.in_taxon', luna, kingdom) in self.proof
        assert ('StdBiology.classified_as', luna, kingdom) not in self.proof
        assert ('isa', luna, 'StdBiology.Mammal') in self.proof
        assert ('isa', luna, 'StdBiology.Species') not in self.proof

    def test_nested_parts(self: Self) -> None:
        """Follow nested anatomical parts."""
        cell = 'CatAnatomy.MuscleCell'
        luna = 'CatAnatomy.Luna'
        assert {
            ('StdBiology.has_part', luna, cell),
            ('StdBiology.part_of', cell, luna),
            ('StdBiology.has_component', luna, 'CatAnatomy.Circulation'),
            ('StdBiology.direct_part_of', cell, 'CatAnatomy.Myocardium'),
        } <= self.proof.keys()
        assert ('StdBiology.direct_part_of', cell, luna) not in self.proof
        assert ('isa', cell, 'StdBiology.Organ') not in self.proof
        assert ('StdBiology.in_taxon', cell, 'CatAnatomy.Felidae') not in self.proof

    def test_nondefault_alias_and_skipped_ranks(self: Self) -> None:
        """Resolve aliased imports with skipped ranks."""
        program = checked(SMALL, FILE)
        assert describe(program, 'lineage', 'Kit') == 'Family · Cats\nSpecies · Cat'
        assert describe(program, 'parts', 'Wall') == 'No recorded parts.'

    def test_paths(self: Self) -> None:
        """Check biological relationship paths."""
        assert (
            'NESTED · MuscleCell via Circulation → LunaHeart → Myocardium'
            in describe(self.program, 'parts', 'Luna')
        )
        assert 'NESTED · Luna via Myocardium → LunaHeart → Circulation' in describe(
            self.program,
            'containers',
            'MuscleCell',
        )

    def test_unicellular(self: Self) -> None:
        """Check the unicellular example."""
        checked(HEADER + 'facts:\n  - One is_a b.Cell\n  - One is_a b.Organism\n', FILE)

    def test_unknown_relation_is_open(self: Self) -> None:
        """Leave an unrecorded relationship undecided."""
        out = cli_output('prove', FILE)
        assert out.count('PROVED goal') == 10
        source = SMALL + 'prove:\n  - Wall b.direct_part_of Kit\n  - Kit is_a b.Heart\n'
        program = checked(source, FILE)
        assert answer(program, program[3][0])[0] == 'UNKNOWN'

    def test_unspecified_part_path(self: Self) -> None:
        """Avoid inventing a direct link for a general part assertion."""
        source = SMALL.replace('Wall: Tissue part_of Pump', 'Wall: Tissue')
        program = checked(source + 'facts:\n  - Kit b.has_part Wall\n', FILE)
        assert describe(program, 'parts', 'Kit').splitlines() == [
            'DIRECT · Pump',
            'has_part · Wall',
        ]


class TestBiologySession(ReplSuite):
    """Exercise interactive part relationships and failed edits."""

    def test_repl_script(self: Self) -> None:
        """Replay the biology session script."""
        out = run_script('biology', FILE)
        assert 'PROVED Luna bio.in_taxon Felidae' in out
        assert 'PROVED Luna has_a bio.has_part MuscleCell' in out
        assert 'Therefore MuscleCell is part of LunaHeart.' in out
        assert 'DISPROVED LunaHeart is_a bio.Organism' in out
        assert 'has has' not in out

    def test_transaction(self: Self) -> None:
        """Keep rejected edits out of the workspace."""
        self.shell.commit(SMALL, FILE)
        out = self.send('Is Pump an organ?', 'Is it part of Kit?', 'Why?')
        assert 'PROVED Pump is_a b.Organ' in out
        with pytest.raises(ValueError, match='CONTRADICTION'):
            self.send('Kit is part of Wall.')
        assert self.shell.source == SMALL
        assert 'NESTED · Wall via Pump' in self.send(':biology parts Kit')


# !SECTION
