"""
:mod:`tests.test_physics` module.

Test mechanics expressions and measurement syntax.

Notes
-----
Check forces, unit products and the limits of dimensional analysis.
"""

from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from unittest import TestCase

from modellang_core import Repl
from modellang_core.certificates import checked
from modellang_core.physics import LAWS, SYMBOLS, check
from modellang_core.si import parse_unit
from tests.test_release import invoke
from tools.check_roadmap import validate

# SECTION: CONSTANTS


ROOT = Path(__file__).resolve().parents[1]
CART = ROOT / 'examples/sciences/physics.model'
EXAMPLE = CART.read_text(encoding='utf8')


# !SECTION


# SECTION: TESTS


class MechanicsTests(TestCase):
    """Check dimensional reasoning and equations of motion."""

    def test_laws(self):
        """Check the bundled mechanics laws."""
        for name, (formula, conditions) in LAWS.items():
            with self.subTest(law=name):
                self.assertTrue(conditions)
                self.assertEqual(
                    check(formula).dims,
                    parse_unit(SYMBOLS[formula.split()[0]][1]).dimensions,
                )

    def test_force(self):
        """Validate force dimensions."""
        self.assertEqual(check('F=m*a').dims, parse_unit('kg*m/s^2').dimensions)
        self.assertTrue(check('F=a*m').vector)
        self.assertTrue(check('p=F*t').vector)
        self.assertFalse(check('K=m*speed^2/2').vector)

    def test_products(self):
        """Combine quantities in products."""
        self.assertTrue(check('tau=cross(r,F)').vector)
        self.assertFalse(check('W=dot(F,r)').vector)
        self.assertFalse(check('P=W*t^-1').vector)

    def test_invalid(self):
        """Reject invalid quantity expressions."""
        for eq in [
            'F=m*v',
            'v=v0+a',
            'v=v0+speed',
            'F=m*speed/t',
            'F=m*a*t',
            'K=m*v^2/2',
            'W=F*r',
            'P=dot(m,v)',
            'W=cross(F,r)',
            'm=p/v',
            'F=a^13',
            'F=q',
            'F =',
            'F==m*a',
            'x.y=F',
            'F=abs(a)',
            'p=v/0',
            'F=[a]',
            'F=m*a; v=0',
        ]:
            with self.subTest(eq=eq), self.assertRaises(ValueError):
                check(eq)

    def test_limit_of_check(self):
        """Check the scope of dimensional validation."""
        self.assertEqual(check('F=2*m*a'), check('F=m*a'))

    def test_standard_quantities(self):
        """Verify the standard physical quantities."""
        facts = checked(EXAMPLE, CART)[1]
        for name, _, _ in SYMBOLS.values():
            self.assertIn('StdPhysics.' + name, facts.declared)
        self.assertEqual(len(facts.physics_results), 3)

    def test_example(self):
        """Run the mechanics example."""
        status, out, err = invoke('run', str(CART))
        self.assertEqual((status, err), (0, ''))
        self.assertEqual(out.count('MATCH '), 3)
        self.assertIn(
            'PROVED goal Cart.CartOne has StdPhysics.secondLawAppliesIn Cart.Lab',
            out,
        )

    def test_missing_condition(self):
        """Handle a missing condition."""
        source = EXAMPLE.replace('  - CartOne is_a ph.ConstantMassSystem\n', '')
        shell = Repl()
        with redirect_stdout(StringIO()) as out:
            shell.commit(source, CART)
            shell.feed(':ask CartOne ph.secondLawAppliesIn Lab')
        self.assertIn('UNKNOWN', out.getvalue())

    def test_bad_equation(self):
        """Reject an invalid mechanics equation."""
        with self.assertRaisesRegex(ValueError, 'second_law.*incompatible dimensions'):
            checked(EXAMPLE.replace('F = m*a', 'F = m*v'), CART)

    def test_no_assumed_shape(self):
        """Require explicit scalar or vector information."""
        with self.assertRaisesRegex(ValueError, 'scalar/vector'):
            checked(EXAMPLE.replace('vector N', 'scalar N'), CART)

    def test_custom_variables(self):
        """Resolve user-defined quantities."""
        source = """ontology: Custom
version: 1
physics:
  quantities:
    length: scalar km
    duration: scalar s
    rate: scalar m/s
  equations:
    rate_check: rate = length/duration
"""
        session = Repl()
        with redirect_stdout(StringIO()) as out:
            session.commit(source, None)
            session.feed(':physics check length = rate*duration')
            with self.assertRaisesRegex(ValueError, 'unknown quantity'):
                session.feed(':physics check F=m*a')
        self.assertIn('MATCH scalar m', out.getvalue())

    def test_diagnostic(self):
        """Locate a dimensional diagnostic."""
        src = 'ontology: Test\nversion: 1\nphysics:\n  equations:\n    bad: F = m*v\n'
        code, out, err = invoke('check', '-', source=src)
        self.assertEqual(code, 2)
        self.assertIn('bad', err)
        self.assertNotIn('VALID', out)

    def test_cli(self):
        """Run mechanics commands."""
        self.assertEqual(invoke('physics', 'check', 'F = m*a')[0], 0)
        code, out, err = invoke('physics', 'check', 'F = m*v')
        self.assertEqual((code, out), (1, ''))
        self.assertIn('incompatible dimensions', err)
        self.assertIn('constant mass', invoke('physics', 'laws')[1])
        self.assertIn('NetForce', invoke('physics', 'symbols')[1])

    def test_repl(self):
        """Inspect quantities interactively."""
        script = (ROOT / 'examples/repl/physics.repl').read_text()
        status, out, err = invoke(source=script)
        self.assertEqual((status, err), (0, ''))
        self.assertIn('MATCH scalar', out)
        self.assertIn('MATCH vector', out)

    def test_rejected_update(self):
        """Preserve valid state after a rejected update."""
        session = Repl(CART)
        with self.assertRaises(ValueError):
            for line in [
                ':replace',
                *EXAMPLE.replace('F = m*a', 'F = m*v').splitlines(),
                ':end',
            ]:
                session.feed(line)
        self.assertEqual(session.source, EXAMPLE)


class GrammarTests(TestCase):
    """Verify measurement phrases and their accepted prepositions."""

    def test_prepositions(self):
        """Check prepositions in measurement phrases."""
        for args, answer in [
            ('convert 1 km to m', '1000 m'),
            ('convert 1 from km to m', '1000 m'),
            ('add 25 cm to 1 m', '1.25 m'),
            ('add 1 m to 25 cm', '125 cm'),
            ('subtract 25 cm from 1 m', '0.75 m'),
            ('subtract 1 m from 25 cm', '-75 cm'),
            ('subtract -5 °C from 1 K --interval', '6 K'),
            ('check N against kg*m/s^2', 'MATCH m*kg*s^-2'),
        ]:
            with self.subTest(args=args):
                for result in [
                    invoke('si', *args.split()),
                    invoke(source=f':si {args}\n:quit\n'),
                ]:
                    self.assertEqual(result, (0, answer + '\n', ''))

    def test_wrong_grammar(self):
        """Reject invalid measurement grammar."""
        for args in (
            'convert 1 km m',
            'add 2 m from 1 m',
            'subtract 3 m to 5 m',
            'convert 1 to km from m',
            'check kg s',
        ):
            with self.subTest(args=args):
                status, out, err = invoke('si', *args.split())
                self.assertEqual((status, out), (2, ''))
                self.assertIn('expected', err)

    def test_roadmap(self):
        """Check the documented mechanics milestone."""
        import re

        text = (ROOT / 'ROADMAP.md').read_text(encoding='utf8')
        version = re.search(
            r'^version = "([^"]+)"',
            (ROOT / 'pyproject.toml').read_text(),
            re.M,
        )[1]
        validate(text, version)
        with self.assertRaises(ValueError):
            validate(text, '0.0.0')
        with self.assertRaises(ValueError):
            validate(
                text.replace(
                    '## Planned Releases',
                    f'## Planned Releases\n| {version} | duplicate | item |',
                ),
                version,
            )


# !SECTION
