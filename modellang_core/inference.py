"""Incremental Horn closure using a work queue and bound argument indexes."""

from collections import defaultdict, deque

from .logic import _verify_steps, substitute, verify


def extend(
    facts,
    rules,
    previous=None,
):
    return _extend(facts, rules, previous, False)


def _extend(
    facts,
    rules,
    previous,
    trusted,
):
    """
    Only new truths trigger rule joins. Reuse checked steps only for a verified
    prefix.
    """
    proof = dict(previous or {})
    proof.update({a: (label, ()) for a, label in facts.items()})
    queue = deque(a for a in facts if not previous or a not in previous)
    indexes = defaultdict(list)
    triggers = defaultdict(list)

    def index(
        row,
    ):
        p, x, y = row
        for key in ((p, None, None), (p, x, None), (p, None, y)):
            indexes[key].append(row)

    def candidates(
        pattern,
        env,
    ):
        p, x, y = substitute(pattern, env)
        x = None if x.startswith('?') else x
        y = None if y.startswith('?') else y
        if x is not None and y is not None:
            return [(p, x, y)] if (p, x, y) in proof else []
        return indexes.get((p, x, y), ())

    def bind(
        pattern,
        row,
        env,
    ):
        values = env.copy()
        for term, value in zip(pattern, row, strict=False):
            if (
                values.setdefault(term, value) if term.startswith('?') else term
            ) != value:
                return None
        return values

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
