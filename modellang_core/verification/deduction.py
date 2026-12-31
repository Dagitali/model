"""
:mod:`modellang_core.verification.deduction` module.

Derive portable formula proofs from named axioms.
"""

from __future__ import annotations

from collections.abc import Iterator
from typing import Any

from ..kernel import require

# SECTION: TYPE ALIASES


type Formula = tuple[Any, ...]


# !SECTION


# SECTION: FUNCTIONS


def deduction_payload(
    formulas: list[tuple[str, str, Formula]],
) -> dict[str, Any]:
    """
    Build independent derivations for every supported named obligation.

    Parameters
    ----------
    formulas : list
        Checked declarations in source order.

    Returns
    -------
    dict
        Named axioms and claim derivations.

    Raises
    ------
    ValueError
        A declaration or proof request cannot be replayed.
    """
    axioms: list[tuple[str, Formula]] = []
    goals: list[tuple[str, Formula]] = []
    for kind, name, tree in formulas:
        require(
            kind in ('axiom', 'lemma', 'theorem'),
            'unsupported formula declaration',
        )
        target = axioms if kind == 'axiom' else goals
        target.append((name, _portable(tree)))
    require(goals, 'no proof obligations')
    premises = [tree for _, tree in axioms]
    claims = []
    for name, goal in goals:
        try:
            steps = _deduce(premises, goal)
        except ValueError as exc:
            raise ValueError(f'{name}: {exc}') from exc
        claims.append(dict(name=name, goal=goal, steps=steps))
    return dict(axioms=axioms, claims=claims)


# !SECTION


# SECTION: PROTECTED FUNCTIONS


def _consequences(
    first: Formula,
    second: Formula,
) -> Iterator[tuple[str, Formula]]:
    """
    Enumerate candidate binary inferences for the proof search.

    Parameters
    ----------
    first, second : tuple
        Previously established formulas in premise order.

    Yields
    ------
    tuple
        Rule and prospective conclusion for independent replay.
    """
    if second[0] == '⇒':
        if first == second[1]:
            yield 'modus_ponens', second[2]
        if first == ('¬', second[2]):
            yield 'modus_tollens', ('¬', second[1])
    if first[0] == second[0] == '=' and first[2] == second[1]:
        yield 'eq_trans', ('=', first[1], second[2])
    if first[0] == '∨':
        for pivot, tail in (first[1:], first[1:][::-1]):
            complement = pivot[1] if pivot[0] == '¬' else ('¬', pivot)
            if second == complement:
                yield 'resolution', tail
            elif second[0] == '∨':
                for x, y in (second[1:], second[1:][::-1]):
                    if x == complement:
                        yield 'resolution', ('∨', tail, y)


def _deduce(
    premises: list[Formula],
    goal: Formula,
) -> list[tuple[str, list[int], Formula]]:
    """
    Search a bounded closure and serialize only the goal's dependencies.

    Parameters
    ----------
    premises : list
        Ordered embedded axioms.
    goal : tuple
        Resolved obligation.

    Returns
    -------
    list
        Steps referencing axioms or preceding conclusions.

    Raises
    ------
    ValueError
        No derivation was found within the search limit.
    """
    ids = {tree: i for i, tree in enumerate(premises)}
    if goal in ids:
        return [('reiterate', [ids[goal]], goal)]
    known = list(ids)
    reasons: dict[Formula, tuple[str, tuple[Formula, ...]]] = {}
    steps: list[tuple[str, list[int], Formula]] = []

    def add(
        tree: Formula,
        rule: str,
        *parents: Formula,
    ) -> None:
        """
        Record the first justification for a new formula.

        Parameters
        ----------
        tree : tuple
            Newly established formula.
        rule : str
            Inference used to justify it.
        *parents : tuple
            Supporting formulas in premise order.
        """
        if tree not in ids and tree not in reasons:
            require(len(reasons) < 256, 'deduction limit exceeded')
            reasons[tree] = rule, parents
            known.append(tree)

    def emit(
        tree: Formula,
    ) -> int:
        """
        Emit dependencies once in topological order.

        Parameters
        ----------
        tree : tuple
            Established conclusion.

        Returns
        -------
        int
            Row index for this conclusion.
        """
        if tree not in ids:
            rule, parents = reasons[tree]
            refs = [emit(parent) for parent in parents]
            ids[tree] = len(premises) + len(steps)
            steps.append((rule, refs, tree))
        return ids[tree]

    # Only construct introductions needed by this goal, never arbitrary
    # conjunctions of every pair of facts.
    def establish(
        tree: Formula,
    ) -> bool:
        """
        Try introductions using the current closure.

        Parameters
        ----------
        tree : tuple
            Requested subgoal.

        Returns
        -------
        bool
            Whether the subgoal has a derivation.
        """
        if tree in ids or tree in reasons:
            return True
        for rule, parents in _introductions(tree):
            if all(establish(parent) for parent in parents):
                add(tree, rule, *parents)
                return True
        return False

    for i, tree in enumerate(known):
        if establish(goal):
            break
        if tree[0] == '∧':
            add(tree[1], 'and_left', tree)
            add(tree[2], 'and_right', tree)
        if tree[0] == '=':
            add(('=', tree[2], tree[1]), 'eq_symm', tree)
        for other in known[: i + 1]:
            for a, b in ((tree, other), (other, tree)):
                for rule, result in _consequences(a, b):
                    add(result, rule, a, b)
    require(establish(goal), 'no portable deduction for goal')
    emit(goal)
    return steps


def _elements(
    items: list[Formula],
) -> tuple[str, ...]:
    """
    Extract only literal elements from an enumerated set.

    Parameters
    ----------
    items : list
        Unevaluated element nodes.

    Returns
    -------
    tuple
        Literal spellings in source order.

    Raises
    ------
    ValueError
        An element requires evaluation.
    """
    require(all(x[0] == 'literal' for x in items), 'expected literal set elements')
    return tuple(x[1] for x in items)


def _introductions(
    goal: Formula,
) -> Iterator[tuple[str, tuple[Formula, ...]]]:
    """
    Decompose a goal into sufficient subgoals.

    Parameters
    ----------
    goal : tuple
        Formula requested by the caller.

    Yields
    ------
    tuple
        Introduction rule and its ordered obligations.
    """
    match goal:
        case ('bool', True):
            yield 'truth', ()
        case ('∧', a, b):
            yield 'and_intro', (a, b)
        case ('∨', a, b):
            yield 'or_left', (a,)
            yield 'or_right', (b,)
        case ('⇔', a, b):
            yield 'iff_true', (a, b)
        case ('⊕', a, ('bool', False)):
            yield 'xor_false', (a,)
        case ('=', a, b) if a == b:
            yield 'eq_refl', ()
        case ('member', x, values) if x in values:
            yield 'set_member', ()
        case ('subset', a, b):
            yield 'set_subset', tuple(('member', x, b) for x in a)
        case ('set_equal', a, b):
            yield 'set_ext', (('subset', a, b), ('subset', b, a))


def _portable(
    tree: Formula,
) -> Formula:
    """
    Encode literal finite sets without trusting evaluated expressions.

    Parameters
    ----------
    tree : tuple
        Resolved formula from the declaration binder.

    Returns
    -------
    tuple
        Ground formula or a compact finite set relation.

    Raises
    ------
    ValueError
        The formula uses an unsupported operator.
    """
    if tree[0] in ('proposition', 'bool', '='):
        return tree
    if tree[0] in ('¬', '∧', '∨', '⇒', '⇔', '⊕'):
        return (tree[0], *(_portable(child) for child in tree[1:]))
    require(tree[0] == 'math', 'unsupported certificate formula')
    match tree[1]:
        case ('∈', ('literal', value), ('set', *items)):
            return 'member', value, _elements(items)
        case ('⊆' | '=' as op, ('set', *left), ('set', *right)):
            return (
                ('subset' if op == '⊆' else 'set_equal'),
                _elements(left),
                _elements(right),
            )
    raise ValueError('unsupported mathematical certificate goal')


# !SECTION
