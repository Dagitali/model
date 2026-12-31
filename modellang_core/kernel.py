"""
:mod:`modellang_core.kernel` module.

Replay Horn and deduction certificates independently of the MODEL package.

Notes
-----
The standalone verifier depends only on the Python standard library.
"""

import hashlib
import json
import re
from typing import Any, NotRequired, TypedDict, cast

# SECTION: TYPED DICTIONARIES


class DeductionPayload(TypedDict):
    """Named axioms, independent formula derivations, and source digest."""

    axioms: list[list[object]]
    claims: list[dict[str, object]]
    lock: str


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
    provenance : dict, optional
        Package identities and dictionary references by premise.
    """

    rules: dict[str, list[object]]
    facts: list[list[str]]
    claims: list[dict[str, object]]
    lock: str
    provenance: NotRequired[dict[str, object]]


# !SECTION


# SECTION: FUNCTIONS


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


def dictionary_refs(
    atoms: list[list[str]],
    namespaces: set[str],
) -> list[str]:
    """
    Identify the dictionaries referenced by qualified Horn terms.

    Parameters
    ----------
    atoms : list
        Premises and conclusions of one rule or fact.
    namespaces : set
        Dictionary namespaces in the source manifest.

    Returns
    -------
    list of str
        Distinct dictionary namespaces in lexical order.
    """
    return sorted(
        {
            ns
            for atom in atoms
            for term in atom
            if (ns := term.removeprefix('¬').partition('.')[0]) in namespaces
            and '.' in term
        },
    )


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


def replay(
    doc: object,
) -> Payload | DeductionPayload:
    """
    Replay the claims under their embedded premises.

    Parameters
    ----------
    doc : object
        Decoded certificate envelope, treated as untrusted input.

    Returns
    -------
    Payload or DeductionPayload
        Checked premises, claims, and source lock.

    Raises
    ------
    ValueError
        If validation or replay fails.
    """
    if type(doc) is not dict:
        raise ValueError('malformed certificate')
    require(
        set(doc) == {'format', 'payload', 'sha256'}
        and doc['format'] in ('MODEL-Horn/1', 'MODEL-Deduction/1'),
    )
    d = doc['payload']
    require(digest(d) == doc['sha256'], 'certificate checksum mismatch')
    require(type(d) is dict and isinstance(d.get('lock'), str))
    require(re.fullmatch('[a-f0-9]{64}', d['lock']))
    if doc['format'] == 'MODEL-Deduction/1':
        return _replay_deductions(d)
    require(set(d) - {'provenance'} == {'rules', 'facts', 'claims', 'lock'})
    facts, rules, claims = d['facts'], d['rules'], d['claims']
    require(
        type(facts) is list and type(rules) is dict and type(claims) is list and claims,
    )
    for a in facts:
        require(not atom(a), 'non-ground fact')
    for rule in rules.values():
        require(type(rule) is list and len(rule) == 2 and rule[0])
        clause(*rule)
    if 'provenance' in d:
        require(type(d['provenance']) is dict, 'invalid provenance')
        validate_provenance(d['provenance'], d['lock'], facts, rules)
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


def validate_provenance(
    data: dict[str, object],
    lock: str,
    facts: list[list[str]],
    rules: dict[str, list[Any]],
) -> None:
    """
    Check source bindings independently of publisher authentication.

    Parameters
    ----------
    data : dict
        Evidence supplied alongside Horn premises.
    lock : str
        Expected source manifest digest.
    facts, rules : list, dict
        Validated Horn premises and named clauses.

    Raises
    ------
    ValueError
        If the evidence disagrees with the manifest or premise references.
    """
    manifest = data.get('manifest')
    if not isinstance(manifest, dict) or digest(manifest) != lock:
        raise ValueError('provenance manifest mismatch')
    modules = manifest.get('modules')
    if not isinstance(modules, dict):
        raise ValueError('invalid provenance modules')
    namespaces = set()
    for ns, module in modules.items():
        if not isinstance(module, dict):
            raise ValueError('invalid provenance module')
        package = module.get('package')
        if isinstance(package, dict) and package.get('kind') == 'dictionary':
            require(
                package.get('namespace') == ns
                and all(
                    isinstance(package.get(k), str) and package[k]
                    for k in ('publisher', 'name', 'version', 'sha256')
                )
                and re.fullmatch('[a-f0-9]{64}', package['sha256']),
                'invalid dictionary provenance',
            )
            namespaces.add(ns)
    origins = data.get('facts')
    if not namespaces or not isinstance(origins, list) or len(origins) != len(facts):
        raise ValueError('invalid premise provenance')
    for origin, fact in zip(origins, facts, strict=True):
        require(
            isinstance(origin, dict)
            and isinstance(origin.get('premise'), str)
            and origin.get('dictionaries') == dictionary_refs([fact], namespaces),
            'invalid fact provenance',
        )
    require(
        data.get('rules')
        == {
            name: dictionary_refs([*body, head], namespaces)
            for name, (body, head) in rules.items()
        },
        'invalid rule provenance',
    )


# !SECTION


# SECTION: PROTECTED FUNCTIONS


def _formula(
    tree: object,
    depth: int = 0,
) -> None:
    """
    Validate a ground formula without accepting arbitrary syntax nodes.

    Parameters
    ----------
    tree : object
        JSON formula or subformula.
    depth : int, optional
        Current nesting level.

    Raises
    ------
    ValueError
        If a node is malformed or outside the replay fragment.
    """
    require(type(tree) is list and depth < 64, 'invalid formula')
    match tree:
        case ['proposition', str(name)] if name:
            return
        case ['bool', bool()]:
            return
        case ['=', str(a), str(b)] if (
            a and b and not a.startswith('?') and not b.startswith('?')
        ):
            return
        case ['¬', child]:
            _formula(child, depth + 1)
        case ['∧' | '∨' | '⇒' | '⇔' | '⊕', left, right]:
            _formula(left, depth + 1)
            _formula(right, depth + 1)
        case ['member' | 'subset' | 'set_equal', left, right]:
            sets = [right]
            if tree[0] == 'member':
                sets.append([left])
            else:
                sets.append(left)
            for items in sets:
                require(
                    type(items) is list
                    and all(
                        isinstance(x, str) and re.fullmatch('0|[1-9][0-9]*', x)
                        for x in items
                    ),
                    'invalid finite set',
                )
        case _:
            raise ValueError('unsupported certificate formula')


def _inference(
    rule: str,
    rows: list[list[object]],
    result: list[object],
) -> bool:
    """
    Check a single inference against its cited rows in premise order.

    Parameters
    ----------
    rule : str
        Built-in inference name.
    rows : list
        Earlier formulas selected by the step.
    result : list
        Proposed conclusion.

    Returns
    -------
    bool
        Whether the rule licenses this exact conclusion.
    """
    match rule, rows, result:
        case 'reiterate', [a], _:
            return result == a
        case 'truth', [], ['bool', True]:
            return True
        case 'modus_ponens', [a, ['⇒', b, c]], _:
            return a == b and result == c
        case 'modus_tollens', [['¬', c], ['⇒', a, b]], _:
            return c == b and result == ['¬', a]
        case 'iff_true', [a, b], _:
            return result == ['⇔', a, b]
        case 'xor_false', [a], _:
            return result == ['⊕', a, ['bool', False]]
        case 'and_intro', [a, b], _:
            return result == ['∧', a, b]
        case 'and_left', [['∧', a, _]], _:
            return result == a
        case 'and_right', [['∧', _, b]], _:
            return result == b
        case 'or_left', [a], ['∨', b, _]:
            return a == b
        case 'or_right', [a], ['∨', _, b]:
            return a == b
        case 'resolution', [['∨', a, b], other], _:
            # Resolve exactly one complementary pair, retaining both tails.
            for pivot, kept in ((a, b), (b, a)):
                if other == ['¬', pivot] or pivot == ['¬', other]:
                    return result == kept
                if other[0] == '∨':
                    for x, y in ((other[1], other[2]), (other[2], other[1])):
                        if (x == ['¬', pivot] or pivot == ['¬', x]) and result == [
                            '∨',
                            kept,
                            y,
                        ]:
                            return True
        case 'eq_refl', [], ['=', a, b]:
            return a == b
        case 'eq_symm', [['=', a, b]], _:
            return result == ['=', b, a]
        case 'eq_trans', [['=', a, b], ['=', c, d]], _:
            return b == c and result == ['=', a, d]
        case 'set_member', [], ['member', x, list() as values]:
            return x in values
        case 'set_subset', _, ['subset', list() as left, right]:
            return rows == [['member', x, right] for x in left]
        case 'set_ext', _, ['set_equal', left, right]:
            return rows == [['subset', left, right], ['subset', right, left]]
    return False


def _replay_deductions(
    payload: dict[str, Any],
) -> DeductionPayload:
    """
    Replay each deduction from its own copy of the named axioms.

    Parameters
    ----------
    payload : dict
        Decoded formula evidence after checksum verification.

    Returns
    -------
    DeductionPayload
        Validated premises and claims.

    Raises
    ------
    ValueError
        For an invalid rule, reference, formula, or final goal.
    """
    require(set(payload) == {'axioms', 'claims', 'lock'})
    axioms, claims = payload['axioms'], payload['claims']
    require(type(axioms) is list and type(claims) is list and claims)
    names: set[str] = set()
    premises = []
    for axiom in axioms:
        require(type(axiom) is list and len(axiom) == 2)
        name, tree = axiom
        require(isinstance(name, str) and name and name not in names)
        names.add(name)
        _formula(tree)
        premises.append(tree)
    for claim in claims:
        require(type(claim) is dict and set(claim) == {'name', 'goal', 'steps'})
        name, goal, steps = claim['name'], claim['goal'], claim['steps']
        require(isinstance(name, str) and name and name not in names)
        names.add(name)
        _formula(goal)
        require(type(steps) is list and steps, 'missing inference')
        seen = premises.copy()
        for step in steps:
            require(type(step) is list and len(step) == 3)
            rule, refs, result = step
            require(isinstance(rule, str) and type(refs) is list)
            require(
                all(type(i) is int and 0 <= i < len(seen) for i in refs),
                'forward or invalid reference',
            )
            _formula(result)
            require(
                _inference(rule, [seen[i] for i in refs], result),
                f'{name}: invalid inference at row {len(seen)} ({rule})',
            )
            seen.append(result)
        require(seen[-1] == goal, 'goal was not derived')
    return cast(DeductionPayload, payload)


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
