"""Standalone Horn certificate replay. Only the Python standard library is required."""

import hashlib
import json
import re


def digest(obj):
    return hashlib.sha256(
        json.dumps(obj, sort_keys=True, separators=(',', ':')).encode()
    ).hexdigest()


def require(ok, why='malformed certificate'):
    if not ok:
        raise ValueError(why)


def atom(a):
    if type(a) is list and a and isinstance(a[0], str) and a[0].startswith('¬'):
        require(
            re.fullmatch(r'¬[A-Za-z_][A-Za-z_0-9]*(?:\.[A-Za-z_][A-Za-z_0-9]*)?', a[0])
        )
        a = [a[0][1:], *a[1:]]
    require(
        type(a) is list
        and len(a) == 3
        and all(
            isinstance(t, str)
            and re.fullmatch(
                r'\??[A-Za-z_][A-Za-z_0-9]*(?:\.[A-Za-z_][A-Za-z_0-9]*)?|[0-9]+', t
            )
            for t in a
        )
    )
    require(not a[0].startswith('?') and not (a[0] == 'isa' and a[2].startswith('?')))
    return {t for t in a if t.startswith('?')}


def clause(body, head):
    require(type(body) is list)
    bound = set()
    for a in body:
        bound.update(atom(a))
    require(atom(head) <= bound, 'unbound variable')


def replay(doc):
    require(
        type(doc) is dict
        and set(doc) == {'format', 'payload', 'sha256'}
        and doc['format'] == 'MODEL-Horn/1'
    )
    d = doc['payload']
    require(digest(d) == doc['sha256'], 'certificate checksum mismatch')
    require(type(d) is dict and set(d) == {'rules', 'facts', 'claims', 'lock'})
    require(type(d['lock']) is str and re.fullmatch('[a-f0-9]{64}', d['lock']))
    facts, rules, claims = d['facts'], d['rules'], d['claims']
    require(
        type(facts) is list and type(rules) is dict and type(claims) is list and claims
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
            and isinstance(item['name'], str)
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
                type(refs) is list and len(refs) == len(body), 'wrong premise count'
            )
            env = {}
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
    return d


if __name__ == '__main__':
    import sys

    try:
        with open(sys.argv[1], encoding='utf8') as f:
            data = replay(json.load(f))
        print('VERIFIED', len(data['claims']), 'claim(s) under embedded premises')
    except (IndexError, ValueError, OSError, RecursionError) as e:
        sys.exit(str(e))
