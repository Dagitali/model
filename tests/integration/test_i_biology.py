"""
:mod:`tests.integration.test_i_biology` module.

Test taxonomic membership and anatomical composition.

Notes
-----
Exercise nested parts, skipped ranks and imported names.
"""

from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from typing import ClassVar, Self

import pytest

from modellang_core import Repl, close
from modellang_core.biology import RANKS, describe
from modellang_core.certificates import checked
from modellang_core.logic import Program, Proof
from tests.support.cli import invoke
from tests.support.repl import run_script

# SECTION: CONSTANTS


ROOT = Path(__file__).resolve().parents[2]
FILE = ROOT / 'examples/sciences/biology.model'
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


class TestBiology:
    """Exercise taxonomic membership and anatomical composition."""

    program: ClassVar[Program]
    proof: ClassVar[Proof]

    @pytest.fixture(scope='class', autouse=True)
    @classmethod
    def prepare_examples(cls: type[Self]) -> None:
        """
        Load the shared biology example for the class.
        """
        cls.program = checked(SRC, FILE)
        cls.proof = close(*cls.program[1:3])[0]

    def test_lineage(self: Self) -> None:
        """Trace the ranks in a lineage."""
        lines = describe(self.program, 'lineage', 'Luna').splitlines()
        assert [s.split(' · ')[0] for s in lines] == list(RANKS)
        assert lines[-1] == 'Species · Felis_catus'
        assert lines[:-1] == describe(self.program, 'lineage', 'Felis').splitlines()

    def test_membership(self: Self) -> None:
        """Infer taxonomic membership."""
        assert (
            'StdBiology.in_taxon',
            'CatAnatomy.Luna',
            'CatAnatomy.Animalia',
        ) in self.proof
        assert (
            'StdBiology.classified_as',
            'CatAnatomy.Luna',
            'CatAnatomy.Animalia',
        ) not in self.proof
        assert ('isa', 'CatAnatomy.Luna', 'StdBiology.Mammal') in self.proof
        assert ('isa', 'CatAnatomy.Luna', 'StdBiology.Species') not in self.proof

    def test_nested_parts(self: Self) -> None:
        """Follow nested anatomical parts."""
        for p, x, y in (
            ('has_part', 'Luna', 'MuscleCell'),
            ('part_of', 'MuscleCell', 'Luna'),
            ('has_component', 'Luna', 'Circulation'),
            ('direct_part_of', 'MuscleCell', 'Myocardium'),
        ):
            assert (
                'StdBiology.' + p,
                'CatAnatomy.' + x,
                'CatAnatomy.' + y,
            ) in self.proof
        assert (
            'StdBiology.direct_part_of',
            'CatAnatomy.MuscleCell',
            'CatAnatomy.Luna',
        ) not in self.proof
        assert ('isa', 'CatAnatomy.MuscleCell', 'StdBiology.Organ') not in self.proof
        assert (
            'StdBiology.in_taxon',
            'CatAnatomy.MuscleCell',
            'CatAnatomy.Felidae',
        ) not in self.proof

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

    def test_nondefault_alias_and_skipped_ranks(self: Self) -> None:
        """Resolve aliased imports with skipped ranks."""
        program = checked(SMALL, FILE)
        assert describe(program, 'lineage', 'Kit') == 'Family · Cats\nSpecies · Cat'
        assert describe(program, 'parts', 'Wall') == 'No recorded parts.'

    def test_unknown_relation_is_open(self: Self) -> None:
        """Leave an unrecorded relationship undecided."""
        status, out, err = invoke('prove', FILE)
        assert (status, err) == (0, '')
        assert out.count('PROVED goal') == 10
        source = SMALL + 'prove:\n  - Wall b.direct_part_of Kit\n  - Kit is_a b.Heart\n'
        from modellang_core.conversation import answer

        program = checked(source, FILE)
        assert answer(program, program[3][0])[0] == 'UNKNOWN'

    def test_misordered_taxa(self: Self) -> None:
        """Reject reversed rank order."""
        with pytest.raises(ValueError, match='more specific rank'):
            checked(SMALL.replace('species in Cats', 'order in Cats'), FILE)
        with pytest.raises(ValueError, match='conflicting ranks'):
            checked(SMALL + 'facts:\n  - Cats is_a b.Genus\n', FILE)

    @pytest.mark.parametrize(
        'edge',
        (
            'Kit b.part_of Kit',
            'Kit b.part_of Wall',
            'Cats b.parent_taxon Cat',
            'Wall b.has_part Kit',
        ),
    )
    def test_cycles(
        self: Self,
        edge: str,
    ) -> None:
        """
        Detect cycles in biological relationships.

        Parameters
        ----------
        edge : str
            Input for this case.
        """
        with pytest.raises(ValueError, match='CONTRADICTION'):
            checked(SMALL + 'facts:\n  - ' + edge + '\n', FILE)

    @pytest.mark.parametrize(
        'bad',
        (
            SMALL.replace('family', 'bogus'),
            SMALL.replace('Heart', 'Unknown'),
            SMALL.replace('Kit: Cat', 'Kit: Wall'),
            SMALL.replace(
                'Cat: species',
                'Cat: species in Missing\n    Extra: species',
            ),
            SMALL.replace('Pump: Heart', 'Kit: Heart'),
            SMALL.replace('  b: std.biology', '  b: std.si'),
        ),
    )
    def test_invalid_declarations(
        self: Self,
        bad: str,
    ) -> None:
        """
        Reject malformed biological declarations.

        Parameters
        ----------
        bad : str
            Input for this case.
        """
        with pytest.raises(ValueError):
            checked(bad, FILE)

    def test_multiple_parents(self: Self) -> None:
        """Check multiple parent relationships."""
        with pytest.raises(ValueError, match='incompatible values|cardinality'):
            checked(
                SMALL
                + 'facts:\n  - Animals is_a b.Kingdom\n  - Cat b.parent_taxon Animals\n',
                FILE,
            )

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

    def test_unspecified_part_path(self: Self) -> None:
        """Avoid inventing a direct link for a general part assertion."""
        source = SMALL.replace('Wall: Tissue part_of Pump', 'Wall: Tissue')
        program = checked(source + 'facts:\n  - Kit b.has_part Wall\n', FILE)
        assert describe(program, 'parts', 'Kit').splitlines() == [
            'DIRECT · Pump',
            'has_part · Wall',
        ]

    def test_unicellular(self: Self) -> None:
        """Check the unicellular example."""
        checked(HEADER + 'facts:\n  - One is_a b.Cell\n  - One is_a b.Organism\n', FILE)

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
        session = Repl()
        with redirect_stdout(StringIO()) as out:
            session.commit(SMALL, FILE)
            session.feed('Is Pump an organ?')
            session.feed('Is it part of Kit?')
            session.feed('Why?')
            with pytest.raises(ValueError, match='CONTRADICTION'):
                session.feed('Kit is part of Wall.')
            assert session.source == SMALL
            session.feed(':biology parts Kit')
        assert 'PROVED Pump is_a b.Organ' in out.getvalue()
        assert 'NESTED · Wall via Pump' in out.getvalue()

    def test_cli(self: Self) -> None:
        """Run the biology commands."""
        code, out, err = invoke('biology', 'lineage', FILE, 'Luna')
        assert (code, err) == (0, '')
        assert 'Domain · Eukaryota' in out
        assert invoke('biology', 'parts', FILE, 'Mammalia')[0] == 2
        assert invoke('biology', 'lineage', FILE, 'LunaHeart')[0] == 2


# !SECTION
