"""
:mod:`tests.integration.logic.proofs.test_i_prover` module.

Check first-order proof outcomes against complete ontologies.
"""

from typing import Self

from modellang_core import search_proofs, v1
from tests import EXAMPLES
from tests.support.cli import cli_output, execute

# SECTION: TESTS


class TestEntailment:
    """Check proof examples with quantified claims."""

    example = EXAMPLES / 'logic/counterexamples.model'

    def test_countermodel(self: Self) -> None:
        """Separate a falsifying interpretation from an entailed negation."""
        out = cli_output('prove', self.example, expected=1)
        assert 'PROVED theorem Mice.instance' in out
        assert 'Universal instantiation of axiom Mice.size (?x = Mice.Jerry)' in out
        assert 'Mice.Mouse(Mice.Jerry) ⇒ Mice.Small(Mice.Jerry)' in out
        assert 'UNKNOWN theorem Mice.converse' in out
        assert 'Mice.Small(@1) = true, Mice.Mouse(@1) = false' in out
        assert 'REFUTED theorem Mice.impossible' in out
        assert out.count('Countermodel:') == 1
        assert 'witness!' not in out

    def test_countermodel_scope(self: Self) -> None:
        """Keep the witness local to its goal and preserve query statuses."""
        source = self.example.read_text(encoding='utf8')
        goal = '∀ ?x: Small. Mouse(?x)'
        result = v1.ask(goal, source=source)
        assert result['status'] == 'UNKNOWN'
        assert 'Countermodel:' in result['explanation']
        for query in ('Small(Jerry)', 'Jerry is_a Small'):
            result = v1.ask(query, source=source)
            assert result['status'] == 'PROVED'
            assert 'Universal instantiation' in result['explanation']
        for query in ('Cat(Jerry)', 'Jerry is_a Cat'):
            result = v1.ask(query, source=source)
            assert result['status'] == 'DISPROVED'
            assert 'Countermodel:' not in result['explanation']
        without_rule = source.replace('  size: ∀ ?x: Mouse. Small(?x)\n', '')
        result = v1.ask('Jerry is_a Small', source=without_rule)
        assert result['status'] == 'UNKNOWN'
        assert 'Mice.Small(Mice.Jerry) = false' in result['explanation']

    def test_countermodel_search(self: Self) -> None:
        """Use the entire theory and discard partial budget evidence."""
        source = self.example.read_text(encoding='utf8')
        report = search_proofs(source, goal='converse')[-1]
        assert report['status'] == 'UNKNOWN'
        assert 'Countermodel:' in report['explanation']
        limited = search_proofs(source, goal='converse', budget=1)[-1]
        assert limited['status'] == 'UNKNOWN'
        assert 'explanation' not in limited

    def test_direct_universal(self: Self) -> None:
        """Show the binder substitution for an unconditional premise."""
        result = v1.ask(
            'A(b)',
            source="""ontology: T
version: 1
classes:
  - A
individuals:
  - b
axioms:
  all: ∀ ?x. A(?x)
""",
        )
        assert result['status'] == 'PROVED'
        assert '?x = T.b' in result['explanation']

    def test_foundations(self: Self) -> None:
        """Check the foundational proof cases."""
        out = cli_output('prove', EXAMPLES / 'proofs' / 'foundations.model')
        assert out.count('PROVED theorem') == 15

    def test_unnamed_witness(self: Self) -> None:
        """Allow an unnamed existential witness."""
        path = EXAMPLES / 'logic/mentors.model'
        ok, out = execute(path.read_text(encoding='utf-8'))
        assert ok
        assert 'PROVED theorem Mentors.two_people' in out
        assert '?s\nMentors.Ada' in out


# !SECTION
