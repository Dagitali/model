"""
:mod:`tests.integration.test_i_invariants` module.

Check generated Horn programs against finite interpretations and proof replay.
"""

import json
from itertools import combinations
from pathlib import Path
from typing import Self
from unittest.mock import patch

import pytest
from hypothesis import example, given, settings
from hypothesis import strategies as st

from modellang_core import v1
from modellang_core.kernel import digest, replay
from modellang_core.language.validation import checked
from modellang_core.verification.certificates import certificate
from tests.support.cli import cli_output

# SECTION: TYPE ALIASES


type Pairs = set[tuple[str, str]]
type Rules = list[tuple[str, str]]


# !SECTION


# SECTION: CONSTANTS


CASES = settings(max_examples=64, derandomize=True, deadline=None)
SYMBOLS = 'ABCD'
INDIVIDUALS = ('Tile', 'Box')
WORLDS = [
    set(world)
    for size in range(len(SYMBOLS) + 1)
    for world in combinations(SYMBOLS, size)
]
HEADER = 'ontology: Tiny\nversion: 1\ndeclarations: implicit\n'

SYMBOL = st.sampled_from(SYMBOLS)
EDGES = st.sets(st.tuples(SYMBOL, SYMBOL), min_size=1, max_size=8)
FACTS = st.sets(st.tuples(st.sampled_from(INDIVIDUALS), SYMBOL), min_size=1)
BODIES = st.sampled_from([*SYMBOLS, *map(''.join, combinations(SYMBOLS, 2))])
RULES = st.lists(st.tuples(BODIES, SYMBOL), max_size=6, unique=True)


# !SECTION


# SECTION: FUNCTIONS


def entailed(
    facts: Pairs,
    rules: Rules,
) -> Pairs:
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
    result: Pairs = set()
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
    facts: Pairs,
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


def paths(
    edges: Pairs,
) -> Pairs:
    """
    Find positive-length paths by visiting successors from each vertex.

    Parameters
    ----------
    edges : set
        Directed connections.

    Returns
    -------
    set
        Reachable pairs, including reflexive pairs only on cycles.
    """
    result: Pairs = set()
    for start in SYMBOLS:
        pending = [start]
        while pending:
            current = pending.pop()
            for left, right in edges:
                if left == current and (start, right) not in result:
                    result.add((start, right))
                    pending.append(right)
    return result


def routes(
    edges: Pairs,
) -> str:
    """
    Render a graph with direct and recursive reachability rules.

    Parameters
    ----------
    edges : set
        Directed connections.

    Returns
    -------
    str
        Native ontology with binary predicates.
    """
    facts = ''.join(f'  - {a} direct {b}\n' for a, b in sorted(edges))
    return (
        HEADER + 'facts:\n' + facts + 'rules:\n'
        '  first: ?x direct ?y ⇒ ?x reachable ?y\n'
        '  onward: ?x reachable ?y ∧ ?y direct ?z ⇒ ?x reachable ?z\n'
    )


# !SECTION


# SECTION: TESTS


class TestCoreInvariants:
    """Preserve public behavior across parsing, reasoning, and replay."""

    @CASES
    @given(facts=FACTS, rules=RULES)
    @example(facts={('Tile', 'A')}, rules=[('A', 'B'), ('B', 'C')])
    def test_certificate(
        self: Self,
        facts: Pairs,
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
        facts: Pairs,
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
    @given(edges=EDGES)
    @example(edges={('A', 'A'), ('B', 'B')})
    @example(edges={('A', 'B'), ('B', 'A')})
    @example(edges={('A', 'B'), ('A', 'C'), ('B', 'D'), ('C', 'D')})
    def test_reachability(
        self: Self,
        edges: Pairs,
    ) -> None:
        """
        Compare recursive joins and repeated variables with graph traversal.

        Parameters
        ----------
        edges : set
            Directed edges, including possible loops and disconnected nodes.
        """
        source = routes(edges)
        expected = paths(edges)
        for table in (False, True):
            text = v1.serialize(v1.parse(source), table)
            result = v1.select('?x, ?y where ?x reachable ?y', source=text)
            assert result['columns'] == ['?x', '?y']
            assert result['rows'] == [list(pair) for pair in sorted(expected)]
            cycles = v1.select('?x where ?x reachable ?x', source=text)
            assert cycles['rows'] == [[a] for a, b in sorted(expected) if a == b]

    @CASES
    @given(edges=EDGES)
    @example(edges={('C', 'B'), ('B', 'A')})
    def test_recursive_certificate(
        self: Self,
        edges: Pairs,
    ) -> None:
        """
        Verify a path proof and reject a substituted rule conclusion.

        Parameters
        ----------
        edges : set
            Direct connections from which to derive a path.
        """
        reachable = paths(edges)
        start, end = min(reachable - edges or reachable)
        source = routes(edges) + f'proofs:\n  - {start} reachable {end}\n'
        document = json.loads(json.dumps(certificate(checked(source, None))))
        claim = replay(document)['claims'][0]
        assert claim['goal'] == ['reachable', start, end]
        # Keep the rule, premises, and requested goal intact.
        payload = document['payload']
        payload['claims'][0]['steps'][-1][2][2] = 'Absent'
        document['sha256'] = digest(payload)
        with pytest.raises(ValueError, match='invalid conclusion'):
            replay(document)

    @CASES
    @given(facts=FACTS, rules=RULES)
    def test_round_trip(
        self: Self,
        facts: Pairs,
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

    @CASES
    @given(edges=EDGES, start=SYMBOL, end=SYMBOL)
    @example(edges={('A', 'B')}, start='B', end='A')
    @example(edges={('A', 'B'), ('B', 'C')}, start='A', end='C')
    def test_signed_queries(
        self: Self,
        edges: Pairs,
        start: str,
        end: str,
    ) -> None:
        """
        Distinguish absent paths from explicit evidence against a path.

        Parameters
        ----------
        edges : set
            Directed connections.
        start : str
            Query origin.
        end : str
            Query destination.
        """
        source = routes(edges)
        goal = f'{start} reachable {end}'
        positive = v1.ask(goal, source=source)['status']
        negative = v1.ask('¬' + goal, source=source)['status']
        if (start, end) in paths(edges):
            assert (positive, negative) == ('PROVED', 'DISPROVED')
        else:
            assert (positive, negative) == ('UNKNOWN', 'UNKNOWN')
            signed = source.replace('facts:\n', f'facts:\n  - ¬{goal}\n')
            assert v1.ask(goal, source=signed)['status'] == 'DISPROVED'
            assert v1.ask('¬' + goal, source=signed)['status'] == 'PROVED'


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

    @pytest.mark.parametrize('reason', ['timeout', 'solver budget exhausted'])
    def test_inconclusive(
        self: Self,
        tmp_path: Path,
        reason: str,
    ) -> None:
        """
        Distinguish an undecided formula from interrupted proof search.

        Parameters
        ----------
        tmp_path : Path
            Directory for the CLI copy of the same ontology.
        reason : str
            Cause of the interrupted search reported by the engine.
        """
        source = (
            'ontology: T\nversion: 1\nclasses:\n  - A\n  - B\ninstances:\n  Tile: A\n'
            'axioms:\n  identity: ∀ ?x. A(?x) ⇒ A(?x)\n'
        )
        goal = 'Tile is_a B'
        assert v1.ask(goal, source=source)['status'] == 'UNKNOWN'
        path = tmp_path / 'timeout.model'
        path.write_text(source, encoding='utf8')
        interrupted = {'status': 'UNKNOWN', 'reason': reason}
        with patch(
            'modellang_core.logic.proofs.search.solve',
            return_value=interrupted,
        ):
            answer = v1.ask(goal, source=source)
            result = v1.infer('prove', goal, source=source)
            report = cli_output('infer', 'prove', path, goal, expected=1)
        assert result['status'] == 'INCONCLUSIVE'
        assert result['evidence'] == [{'explanation': reason}]
        assert report.splitlines() == [
            f'INCONCLUSIVE [logic] {goal}',
            'Method: logical entailment',
            reason,
        ]
        assert answer['status'] == 'INCONCLUSIVE'
        assert answer['explanation'] == reason


# !SECTION
