"""
:mod:`modellang_core.logic.inference` module.

Incremental Horn closure using a work queue and bound argument indexes.
"""

from __future__ import annotations

from collections import defaultdict, deque
from collections.abc import Sequence

from .horn import Atom, Bindings, Proof, Rule, _verify_steps, substitute, verify

# SECTION: PROTECTED FUNCTIONS


def _extend(
    facts: dict[Atom, str],
    rules: list[Rule],
    previous: Proof | None,
    trusted: bool,
) -> tuple[Proof, int]:
    """
    Extend a verified proof prefix using only new facts to trigger joins.

    Parameters
    ----------
    facts : dict
        Ground assertions and associated schema metadata.
    rules : sequence
        Horn clauses available for inference.
    previous : dict
        Previously checked proof indexed by atom.
    trusted : bool
        Whether the previous proof prefix has already been checked.

    Returns
    -------
    tuple
        Updated proof and number of processed rows.
    """
    previous = previous or {}
    proof = previous.copy()
    proof.update({a: (label, ()) for a, label in facts.items()})
    queue = deque(a for a in facts if a not in previous)
    indexes: defaultdict[tuple[str, str | None, str | None], list[Atom]] = defaultdict(
        list,
    )
    triggers = defaultdict(list)

    def bind(
        pattern: Atom,
        row: Atom,
        env: Bindings,
    ) -> Bindings | None:
        """
        Extend a substitution with a matching ground fact.

        Parameters
        ----------
        pattern : tuple
            Rule premise with possible variable arguments.
        row : tuple
            Ground predicate and its bound arguments.
        env : dict
            Bindings already established by earlier premises.

        Returns
        -------
        dict or None
            Extended bindings, or None for a mismatch.
        """
        values = env.copy()
        for term, value in zip(pattern, row, strict=False):
            if (
                values.setdefault(term, value) if term.startswith('?') else term
            ) != value:
                return None
        return values

    def candidates(
        pattern: Atom,
        env: Bindings,
    ) -> Sequence[Atom]:
        """
        Select proof rows compatible with the bound arguments.

        Parameters
        ----------
        pattern : tuple
            Rule premise with possible variable arguments.
        env : dict
            Bindings already established by earlier premises.

        Returns
        -------
        sequence
            Compatible rows from the argument indexes.
        """
        p, left, right = substitute(pattern, env)
        x = None if left.startswith('?') else left
        y = None if right.startswith('?') else right
        if x is not None and y is not None:
            return [(p, x, y)] if (p, x, y) in proof else []
        return indexes.get((p, x, y), ())

    def index(
        row: Atom,
    ) -> None:
        """
        Index a derived fact by its bound argument positions.

        Parameters
        ----------
        row : tuple
            Ground predicate and its bound arguments.
        """
        p, x, y = row
        for key in ((p, None, None), (p, x, None), (p, None, y)):
            indexes[key].append(row)

    for a in proof:
        index(a)
    for rule in rules:
        for pos, pattern in enumerate(rule.body):
            triggers[pattern[0]].append((rule, pos))

    processed = 0
    while queue:
        row = queue.popleft()
        processed += 1
        for rule, pos in triggers[row[0]]:
            first = bind(rule.body[pos], row, {})
            if first is None:
                continue
            states = [(first, {pos: row})]
            while states:
                env, parents = states.pop()
                if len(parents) == len(rule.body):
                    head = substitute(rule.head, env)
                    if head not in proof:
                        proof[head] = (
                            rule.name,
                            tuple(parents[i] for i in range(len(rule.body))),
                        )
                        queue.append(head)
                        index(head)
                    continue
                choices = (
                    (i, candidates(a, env))
                    for i, a in enumerate(rule.body)
                    if i not in parents
                )
                i, rows = min(choices, key=lambda choice: len(choice[1]))
                for candidate in rows:
                    more = bind(rule.body[i], candidate, env)
                    if more is not None:
                        states.append((more, parents | {i: candidate}))
    if trusted:
        _verify_steps(
            ((a, s) for a, s in proof.items() if a not in previous),
            facts,
            rules,
            set(previous),
        )
    else:
        verify(proof, facts, rules)
    return proof, processed


# !SECTION


# SECTION: FUNCTIONS


def extend(
    facts: dict[Atom, str],
    rules: list[Rule],
    previous: Proof | None = None,
) -> tuple[Proof, int]:
    """
    Extend a Horn closure from previously derived facts.

    Parameters
    ----------
    facts : dict
        Ground assertions and associated schema metadata.
    rules : sequence
        Horn clauses available for inference.
    previous : dict, optional
        Previously checked proof indexed by atom.

    Returns
    -------
    tuple
        Proof mapping and number of processed rows.

    Raises
    ------
    ValueError
        If the resulting proof fails verification.
    """
    return _extend(facts, rules, previous, False)


# !SECTION
