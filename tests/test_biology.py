"""
:mod:`tests.test_biology` module.

Test taxonomic membership and anatomical composition.

Notes
-----
Exercise nested parts, skipped ranks and imported names.
"""

from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from unittest import TestCase

from modellang_core import Repl, close
from modellang_core.biology import RANKS, describe
from modellang_core.certificates import checked
from tests.test_release import invoke

# SECTION: CONSTANTS


ROOT = Path(__file__).resolve().parents[1]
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


class BiologyTests(TestCase):
    """Exercise taxonomic membership and anatomical composition."""

    @classmethod
    def setUpClass(cls):
        """Load the shared biology example for the class."""
        cls.program = checked(SRC, FILE)
        cls.proof = close(*cls.program[1:3])[0]

    def test_lineage(self):
        """Trace the ranks in a lineage."""
        lines = describe(self.program, 'lineage', 'Luna').splitlines()
        self.assertEqual([s.split(' · ')[0] for s in lines], list(RANKS))
        self.assertEqual(lines[-1], 'Species · Felis_catus')
        self.assertEqual(
            lines[:-1],
            describe(self.program, 'lineage', 'Felis').splitlines(),
        )

    def test_membership(self):
        """Infer taxonomic membership."""
        self.assertIn(
            ('StdBiology.in_taxon', 'CatAnatomy.Luna', 'CatAnatomy.Animalia'),
            self.proof,
        )
        self.assertNotIn(
            ('StdBiology.classified_as', 'CatAnatomy.Luna', 'CatAnatomy.Animalia'),
            self.proof,
        )
        self.assertIn(('isa', 'CatAnatomy.Luna', 'StdBiology.Mammal'), self.proof)
        self.assertNotIn(('isa', 'CatAnatomy.Luna', 'StdBiology.Species'), self.proof)

    def test_nested_parts(self):
        """Follow nested anatomical parts."""
        for p, x, y in (
            ('has_part', 'Luna', 'MuscleCell'),
            ('part_of', 'MuscleCell', 'Luna'),
            ('has_component', 'Luna', 'Circulation'),
            ('direct_part_of', 'MuscleCell', 'Myocardium'),
        ):
            self.assertIn(
                ('StdBiology.' + p, 'CatAnatomy.' + x, 'CatAnatomy.' + y),
                self.proof,
            )
        self.assertNotIn(
            ('StdBiology.direct_part_of', 'CatAnatomy.MuscleCell', 'CatAnatomy.Luna'),
            self.proof,
        )
        self.assertNotIn(
            ('isa', 'CatAnatomy.MuscleCell', 'StdBiology.Organ'),
            self.proof,
        )
        self.assertNotIn(
            ('StdBiology.in_taxon', 'CatAnatomy.MuscleCell', 'CatAnatomy.Felidae'),
            self.proof,
        )

    def test_paths(self):
        """Check biological relationship paths."""
        self.assertIn(
            'NESTED · MuscleCell via Circulation → LunaHeart → Myocardium',
            describe(self.program, 'parts', 'Luna'),
        )
        self.assertIn(
            'NESTED · Luna via Myocardium → LunaHeart → Circulation',
            describe(self.program, 'containers', 'MuscleCell'),
        )

    def test_nondefault_alias_and_skipped_ranks(self):
        """Resolve aliased imports with skipped ranks."""
        program = checked(SMALL, FILE)
        self.assertEqual(
            describe(program, 'lineage', 'Kit'),
            'Family · Cats\nSpecies · Cat',
        )
        self.assertEqual(describe(program, 'parts', 'Wall'), 'No recorded parts.')

    def test_unknown_relation_is_open(self):
        """Leave an unrecorded relationship undecided."""
        status, out, err = invoke('prove', str(FILE))
        self.assertEqual((status, err), (0, ''))
        self.assertEqual(out.count('PROVED goal'), 10)
        source = SMALL + 'prove:\n  - Wall b.direct_part_of Kit\n  - Kit is_a b.Heart\n'
        from modellang_core.conversation import answer

        program = checked(source, FILE)
        self.assertEqual(answer(program, program[3][0])[0], 'UNKNOWN')

    def test_misordered_taxa(self):
        """Reject reversed rank order."""
        with self.assertRaisesRegex(ValueError, 'more specific rank'):
            checked(SMALL.replace('species in Cats', 'order in Cats'), FILE)
        with self.assertRaisesRegex(ValueError, 'conflicting ranks'):
            checked(SMALL + 'facts:\n  - Cats is_a b.Genus\n', FILE)

    def test_cycles(self):
        """Detect cycles in biological relationships."""
        for edge in (
            'Kit b.part_of Kit',
            'Kit b.part_of Wall',
            'Cats b.parent_taxon Cat',
            'Wall b.has_part Kit',
        ):
            with (
                self.subTest(edge=edge),
                self.assertRaisesRegex(ValueError, 'CONTRADICTION'),
            ):
                checked(SMALL + 'facts:\n  - ' + edge + '\n', FILE)

    def test_invalid_declarations(self):
        """Reject malformed biological declarations."""
        for bad in (
            SMALL.replace('family', 'bogus'),
            SMALL.replace('Heart', 'Unknown'),
            SMALL.replace('Kit: Cat', 'Kit: Wall'),
            SMALL.replace(
                'Cat: species',
                'Cat: species in Missing\n    Extra: species',
            ),
            SMALL.replace('Pump: Heart', 'Kit: Heart'),
            SMALL.replace('  b: std.biology', '  b: std.si'),
        ):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                checked(bad, FILE)

    def test_multiple_parents(self):
        """Check multiple parent relationships."""
        with self.assertRaisesRegex(ValueError, 'incompatible values|cardinality'):
            checked(
                SMALL
                + 'facts:\n  - Animals is_a b.Kingdom\n  - Cat b.parent_taxon Animals\n',
                FILE,
            )

    def test_inverse_uses_plain_facts(self):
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
        self.assertIn('DIRECT · AnimalOne', describe(program, 'containers', 'HeartOne'))

    def test_unicellular(self):
        """Check the unicellular example."""
        checked(HEADER + 'facts:\n  - One is_a b.Cell\n  - One is_a b.Organism\n', FILE)

    def test_repl_script(self):
        """Replay the biology session script."""
        status, out, err = invoke(
            'repl',
            str(FILE),
            source=(ROOT / 'examples/repl/biology.repl').read_text(encoding='utf8'),
        )
        self.assertEqual((status, err), (0, ''))
        self.assertIn('PROVED Luna bio.in_taxon Felidae', out)
        self.assertIn('PROVED Luna has_a bio.has_part MuscleCell', out)
        self.assertIn('Therefore MuscleCell is part of LunaHeart.', out)
        self.assertIn('DISPROVED LunaHeart is_a bio.Organism', out)
        self.assertNotIn('has has', out)

    def test_transaction(self):
        """Keep rejected edits out of the workspace."""
        session = Repl()
        with redirect_stdout(StringIO()) as out:
            session.commit(SMALL, FILE)
            session.feed('Is Pump an organ?')
            session.feed('Is it part of Kit?')
            session.feed('Why?')
            with self.assertRaisesRegex(ValueError, 'CONTRADICTION'):
                session.feed('Kit is part of Wall.')
            self.assertEqual(session.source, SMALL)
            session.feed(':biology parts Kit')
        self.assertIn('PROVED Pump is_a b.Organ', out.getvalue())
        self.assertIn('NESTED · Wall via Pump', out.getvalue())

    def test_cli(self):
        """Run the biology commands."""
        code, out, err = invoke('biology', 'lineage', str(FILE), 'Luna')
        self.assertEqual((code, err), (0, ''))
        self.assertIn('Domain · Eukaryota', out)
        self.assertEqual(invoke('biology', 'parts', str(FILE), 'Mammalia')[0], 2)
        self.assertEqual(invoke('biology', 'lineage', str(FILE), 'LunaHeart')[0], 2)
        for cmd in ('lineage', 'parts', 'containers'):
            self.assertIn(
                'usage: model biology ' + cmd,
                invoke('biology', cmd, '--help')[1],
            )


# !SECTION
