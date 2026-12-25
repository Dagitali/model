"""
:mod:`tests.integration.test_i_invariants` module.

Check generated Horn programs against finite interpretations and proof replay.
"""

import json
from itertools import combinations
from typing import Self
from unittest.mock import patch

import pytest
from hypothesis import example, given, settings
from hypothesis import strategies as st

from modellang_core import v1
from modellang_core.certificates import certificate
from modellang_core.kernel import digest, replay
from modellang_core.validation import checked
from tests.support.cli import cli_output

# SECTION: CONSTANTS


CASES = settings(max_examples=64, derandomize=True, deadline=None)
CLASSES = 'ABCD'
INDIVIDUALS = ('Tile', 'Box')
WORLDS = [
    set(world)
    for size in range(len(CLASSES) + 1)
    for world in combinations(CLASSES, size)
]
HEADER = 'ontology: Tiny\nversion: 1\ndeclarations: implicit\n'
type Facts = set[tuple[str, str]]
type Rules = list[tuple[str, str]]

CLASS = st.sampled_from(CLASSES)
FACTS = st.sets(st.tuples(st.sampled_from(INDIVIDUALS), CLASS), min_size=1)
BODIES = st.sampled_from([*CLASSES, *map(''.join, combinations(CLASSES, 2))])
RULES = st.lists(st.tuples(BODIES, CLASS), max_size=6, unique=True)


# !SECTION


# SECTION: FUNCTIONS


def entailed(
    facts: Facts,
    rules: Rules,
) -> Facts:
    """
    Intersect all satisfying assignments for each independent individual.

    Parameters
    ----------
    facts : set
        Known individual and class pairs.
    rules : list
        Conjunctions of unary classes and their implied classes.

    Returns
    -------
    set
        Memberships true in every interpretation of the inputs.
    """
    result: Facts = set()
    for name in INDIVIDUALS:
        known = {cls for subject, cls in facts if subject == name}
        models = [
            world
            for world in WORLDS
            if known <= world
            and all(not set(body) <= world or head in world for body, head in rules)
        ]
        result.update((name, cls) for cls in set.intersection(*models))
    return result


def ontology(
    facts: Facts,
    rules: Rules,
) -> str:
    """
    Render a deterministic source that can be pasted into a regression test.

    Parameters
    ----------
    facts : set
        Individual memberships.
    rules : list
        Rule bodies and conclusions in declaration order.

    Returns
    -------
    str
        Native MODEL document.
    """
    lines = [HEADER + 'facts:']
    lines.extend(f'  - {name} is_a {cls}' for name, cls in sorted(facts))
    if rules:
        lines.append('rules:')
        for index, (body, head) in enumerate(rules):
            condition = ' ∧ '.join(f'?x is_a {cls}' for cls in body)
            lines.append(f'  r{index}: {condition} ⇒ ?x is_a {head}')
    return '\n'.join(lines) + '\n'


# !SECTION


# SECTION: TESTS


class TestCoreInvariants:
    """Preserve public behavior across parsing, reasoning and replay."""

    @CASES
    @given(facts=FACTS, rules=RULES)
    @example(facts={('Tile', 'A')}, rules=[('A', 'B'), ('B', 'C')])
    def test_certificate(
        self: Self,
        facts: Facts,
        rules: Rules,
    ) -> None:
        """
        Replay every entailed goal and reject a rehashed false claim.

        Parameters
        ----------
        facts : set
            Ground premises.
        rules : list
            Generated implications.
        """
        goals = sorted(entailed(facts, rules))
        source = ontology(facts, rules) + 'proofs:\n'
        source += ''.join(f'  - {name} is_a {cls}\n' for name, cls in goals)
        document = json.loads(json.dumps(certificate(checked(source, None))))
        claims = replay(document)['claims']
        assert [claim['goal'] for claim in claims] == [
            ['isa', name, cls] for name, cls in goals
        ]
        # Recompute the checksum to exercise proof checks beyond the envelope.
        document['payload']['claims'][0]['goal'][1] = 'Absent'
        document['sha256'] = digest(document['payload'])
        with pytest.raises(ValueError, match='goal was not derived'):
            replay(document)

    @CASES
    @given(facts=FACTS, rules=RULES)
    # Shrunk witnesses for single-pass evaluation and cross-subject joins.
    @example(facts={('Tile', 'A')}, rules=[('B', 'C'), ('A', 'B')])
    @example(facts={('Box', 'A'), ('Tile', 'C')}, rules=[('AC', 'B')])
    @example(facts={('Tile', 'A')}, rules=[('B', 'C'), ('C', 'B')])
    def test_closure(
        self: Self,
        facts: Facts,
        rules: Rules,
    ) -> None:
        """
        Compare exact derived membership with the independent truth table.

        Parameters
        ----------
        facts : set
            Initial memberships.
        rules : list
            Implications that may contain cycles or shared premises.
        """
        _, premises, implications, _ = v1.parse(ontology(facts, rules))
        proof, _ = v1.close(premises, implications)
        assert set(proof) == {
            ('isa', name, cls) for name, cls in entailed(facts, rules)
        }
        v1.verify(proof, premises, implications)

    @CASES
    @given(facts=FACTS, rules=RULES)
    def test_round_trip(
        self: Self,
        facts: Facts,
        rules: Rules,
    ) -> None:
        """
        Preserve the parsed representation and stabilize both layouts.

        Parameters
        ----------
        facts : set
            Initial memberships.
        rules : list
            Generated implications.
        """
        source = ontology(facts, rules)
        source += 'proofs:\n  - Tile is_a A\n  - ¬Box is_a D\n'
        program = v1.parse(source)
        for table in (False, True):
            formatted = v1.serialize(program, table)
            restored = v1.parse(formatted)
            assert v1.dump_ir(restored) == v1.dump_ir(program)
            assert v1.serialize(restored, table) == formatted


class TestEvidence:
    """Distinguish a witnessed violation from insufficient evidence."""

    @pytest.mark.parametrize(
        ('subject', 'verdict'),
        [('Tile', 'DISPROVED'), ('Box', 'UNKNOWN')],
    )
    def test_counterexample(
        self: Self,
        subject: str,
        verdict: str,
    ) -> None:
        """
        Require both sides of a counterexample to bind the same individual.

        Parameters
        ----------
        subject : str
            Individual with explicit negative evidence.
        verdict : str
            Expected verdict for the universal claim.
        """
        source = (
            HEADER + f'facts:\n  - Tile is_a A\n  - ¬{subject} is_a B\n'
            'theorems:\n  claim: ?x is_a A ⇒ ?x is_a B\n'
        )
        output = cli_output('prove', '-', source=source, expected=1)
        assert output.splitlines()[1].startswith(f'{verdict} claim:')

    def test_inconclusive(self: Self) -> None:
        """Distinguish an undecided formula from interrupted proof search."""
        source = (
            'ontology: T\nversion: 1\nclasses:\n  - A\n  - B\ninstances:\n  Tile: A\n'
            'axioms:\n  identity: ∀ ?x. A(?x) ⇒ A(?x)\n'
        )
        goal = 'Tile is_a B'
        assert v1.ask(goal, source=source)['status'] == 'UNKNOWN'
        timeout = {'status': 'UNKNOWN', 'reason': 'timeout'}
        with patch('modellang_core.search.solve', return_value=timeout):
            answer = v1.ask(goal, source=source)
        assert answer['status'] == 'INCONCLUSIVE'
        assert answer['explanation'] == 'timeout'


# !SECTION
