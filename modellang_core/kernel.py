"""
:mod:`modellang_core.kernel` module.

Replay Horn certificates independently of the MODEL package.

Notes
-----
The standalone verifier depends only on the Python standard library.
"""

import hashlib
import json
import re
from typing import TypedDict, cast

# SECTION: TYPED DICTIONARIES


class Payload(TypedDict):
    """
    The validated fields of a standalone Horn proof.

    Attributes
    ----------
    rules : dict[str, list[object]]
        Rule bodies and heads indexed by their identifiers.
    facts : list[list[str]]
        Ground premises available before proof replay.
    claims : list[dict[str, object]]
        Proof obligations and their replay steps.
    lock : str
        Digest of the source manifest.
    """

    rules: dict[str, list[object]]
    facts: list[list[str]]
    claims: list[dict[str, object]]
    lock: str


# !SECTION


# SECTION: FUNCTIONS


def digest(
    obj: object,
) -> str:
    """
    Compute a stable digest of the compact sorted JSON encoding.

    Parameters
    ----------
    obj : object
        JSON-compatible payload.

    Returns
    -------
    str
        Hexadecimal SHA-256 digest.

    Raises
    ------
    TypeError
        If a value cannot be serialized.
    """
    return hashlib.sha256(
        json.dumps(obj, sort_keys=True, separators=(',', ':')).encode(),
    ).hexdigest()


def require(
    ok: object,
    why: str = 'malformed certificate',
) -> None:
    """
    Reject a failed validation condition.

    Parameters
    ----------
    ok : object
        Condition tested for truth.
    why : str, optional
        Diagnostic shown for a false condition.

    Raises
    ------
    ValueError
        If the condition fails.
    """
    if not ok:
        raise ValueError(why)


def atom(
    a: object,
) -> set[str]:
    """
    Validate a certificate atom before using its tokens.

    Parameters
    ----------
    a : object
        Decoded JSON triple with optional predicate negation.

    Returns
    -------
    set of str
        Variable names occurring in the atom.

    Raises
    ------
    ValueError
        If the atom shape or tokens are invalid.
    """
    if type(a) is list and a and isinstance(a[0], str) and a[0].startswith('¬'):
        require(
            re.fullmatch(r'¬[A-Za-z_][A-Za-z_0-9]*(?:\.[A-Za-z_][A-Za-z_0-9]*)?', a[0]),
        )
        a = [a[0][1:], *a[1:]]
    require(
        type(a) is list
        and len(a) == 3
        and all(
            isinstance(t, str)
            and re.fullmatch(
                r'\??[A-Za-z_][A-Za-z_0-9]*(?:\.[A-Za-z_][A-Za-z_0-9]*)?|[0-9]+',
                t,
            )
            for t in a
        ),
    )
    tokens = cast(list[str], a)
    require(
        not tokens[0].startswith('?')
        and not (tokens[0] == 'isa' and tokens[2].startswith('?')),
    )
    return {t for t in tokens if t.startswith('?')}


def clause(
    body: object,
    head: object,
) -> None:
    """
    Require every head variable to occur in the premises.

    Parameters
    ----------
    body : object
        Decoded list of premise atoms.
    head : object
        Conclusion atom.

    Raises
    ------
    ValueError
        If a literal is invalid or a head variable is unbound.
    """
    require(type(body) is list)
    bound = set()
    for a in cast(list[object], body):
        bound.update(atom(a))
    require(atom(head) <= bound, 'unbound variable')


def replay(
    doc: object,
) -> Payload:
    """
    Replay the claims under their embedded premises.

    Parameters
    ----------
    doc : object
        Decoded certificate envelope, treated as untrusted input.

    Returns
    -------
    Payload
        Checked rules, facts, claims, and source lock.

    Raises
    ------
    ValueError
        If validation or replay fails.
    """
    if type(doc) is not dict:
        raise ValueError('malformed certificate')
    require(
        set(doc) == {'format', 'payload', 'sha256'} and doc['format'] == 'MODEL-Horn/1',
    )
    d = doc['payload']
    require(digest(d) == doc['sha256'], 'certificate checksum mismatch')
    require(type(d) is dict and set(d) == {'rules', 'facts', 'claims', 'lock'})
    require(type(d['lock']) is str and re.fullmatch('[a-f0-9]{64}', d['lock']))
    facts, rules, claims = d['facts'], d['rules'], d['claims']
    require(
        type(facts) is list and type(rules) is dict and type(claims) is list and claims,
    )
    for a in facts:
        require(not atom(a), 'non-ground fact')
    for rule in rules.values():
        require(type(rule) is list and len(rule) == 2 and rule[0])
        clause(*rule)
    for item in claims:
        require(
            type(item) is dict
            and set(item) == {'name', 'given', 'goal', 'steps'}
            and isinstance(item['name'], str),
        )
        clause(item['given'], item['goal'])
        seen = facts + item['given']
        require(type(item['steps']) is list)
        for step in item['steps']:
            require(type(step) is list and len(step) == 3)
            name, refs, result = step
            require(isinstance(name, str) and name in rules, 'unknown rule')
            body, head = rules[name]
            require(
                type(refs) is list and len(refs) == len(body),
                'wrong premise count',
            )
            env: dict[str, str] = {}
            for pattern, i in zip(body, refs, strict=False):
                require(
                    type(i) is int and 0 <= i < len(seen),
                    'forward or invalid reference',
                )
                for t, x in zip(pattern, seen[i], strict=False):
                    require(
                        (env.setdefault(t, x) if t.startswith('?') else t) == x,
                        'inconsistent premise',
                    )
            require(result == [env.get(t, t) for t in head], 'invalid conclusion')
            seen.append(result)
        literals = {tuple(a) for a in seen}
        for p, x, y in literals:
            if p.startswith('¬'):
                require((p[1:], x, y) not in literals, 'contradictory proof rows')
        require(item['goal'] in seen, 'goal was not derived')
    return cast(Payload, d)


# !SECTION


# SECTION: MAIN ENTRY POINT


if __name__ == '__main__':
    import sys

    try:
        with open(sys.argv[1], encoding='utf8') as f:
            data = replay(json.load(f))
        print('VERIFIED', len(data['claims']), 'claim(s) under embedded premises')
    except (IndexError, ValueError, OSError, RecursionError) as e:
        sys.exit(str(e))


# !SECTION
