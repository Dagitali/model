"""
:mod:`modellang_core.certificates` module.

Construct explicit proofs and portable artifacts.
"""

from __future__ import annotations

import json
from argparse import Namespace
from pathlib import Path
from typing import Any, TypedDict

from .kernel import dictionary_refs, digest, replay, require
from .logic.horn import Atom, Program, Rule, close, predicate_index, trace
from .provenance import manifest as manifest
from .syntax import SOURCE_VERSION as SOURCE_VERSION
from .syntax import Facts, dump_ir, source_level
from .syntax import source_header as source_header
from .syntax import typed_facts as typed_facts
from .validation import checked as checked
from .validation import checked_file

# SECTION: TYPES


# The portable proof format uses a JSON array for each application.
type ProofStep = list[str | list[int] | Atom]


# !SECTION


# SECTION: CLASSES


class _Claim(TypedDict):
    """Pair a Horn goal with its assumptions and replayable derivation."""

    name: str
    given: tuple[Atom, ...]
    goal: Atom
    steps: list[ProofStep]


# !SECTION


# SECTION: FUNCTIONS


def derive(
    facts: dict[Atom, str],
    rules: list[Rule],
    given: tuple[Atom, ...],
    goal: Atom,
    script: list[str] | None,
    namespace: str,
) -> list[ProofStep]:
    """
    Replay a proof script against the available facts and rules.

    Parameters
    ----------
    facts : dict
        Ground assertions and associated schema metadata.
    rules : sequence
        Horn clauses available for inference.
    given : sequence
        Initial assumptions for the current claim.
    goal : tuple
        Ground atom to establish.
    script : sequence
        Proof steps supplied by the author.
    namespace : str
        Namespace for resolving rule labels.

    Returns
    -------
    list
        Verified rule applications in replay order.

    Raises
    ------
    ValueError
        If the goal cannot be derived from the available facts.
    """
    rows = [*sorted(facts), *given]
    if script is not None:
        ids = {atom: i for i, atom in enumerate(rows)}
        steps: list[ProofStep] = []
        lookup = {r.name: r for r in rules}
        for name in script:
            full = name if '.' in name else namespace + '.' + name
            require(full in lookup, 'unknown proof rule ' + full)
            choices = {
                result: parents
                for result, parents in lookup[full].conclusions(predicate_index(ids))
                if result not in ids
            }
            require(len(choices) == 1, 'apply requires one new conclusion for ' + full)
            result, parents = choices.popitem()
            ids[result] = len(rows) + len(steps)
            steps.append([full, [ids[p] for p in parents], result])
        require(
            goal in ids and (not steps or steps[-1][2] == goal),
            'qed does not establish the requested goal',
        )
    else:
        tail = completion(rows, rules, goal)
        if tail is None:
            raise ValueError('goal outside Horn closure: ' + ' '.join(goal))
        return tail
    return steps


def completion(
    rows: list[Atom],
    rules: list[Rule],
    goal: Atom,
) -> list[ProofStep] | None:
    """
    Find the remaining steps needed to derive the requested goal.

    Parameters
    ----------
    rows : sequence
        Records in the order in which they are processed.
    rules : sequence
        Horn clauses available for inference.
    goal : tuple
        Ground conclusion to derive.

    Returns
    -------
    list or None
        Required suffix, or None if the goal is unreachable.
    """
    proof, _ = close(dict.fromkeys(rows, 'given'), rules)
    if goal not in proof:
        return None
    ids = {a: i for i, a in enumerate(rows)}
    tail: list[ProofStep] = []
    for atom in trace(proof, [goal]):
        label, parents = proof[atom]
        if parents:
            ids[atom] = len(rows) + len(tail)
            tail.append([label, [ids[p] for p in parents], atom])
    return tail


def horn_payload(
    program: Program,
) -> dict[str, Any]:
    """
    Assemble the Horn obligations and source digest for replay.

    Parameters
    ----------
    program : Program
        Parsed ontology, facts, rules, and commands.

    Returns
    -------
    dict
        Ground facts, rules, claims, and source lock.
    """
    _, facts, rules, commands = program
    lock = manifest(program)
    require(
        not getattr(facts, 'schema', {}).get('formulas')
        and not getattr(facts, 'schema', {}).get('induction'),
        'portable proofs support signed Horn goals only; use prove for formulas',
    )
    claims: list[_Claim] = []
    for cmd in commands:
        if cmd[0] == 'select':
            continue
        if cmd[0] == 'theorem':
            rule = cmd[1]
            name, given, goal = rule.name, rule.body, rule.head
        else:
            name, given, goal = f'goal_{len(claims) + 1}', (), cmd[1]
        claims.append(_Claim(name=name, given=given, goal=goal, steps=[]))
    require(claims, 'no proof obligations')
    payload: dict[str, Any] = dict(
        lock=digest(lock),
        facts=sorted(facts),
        rules={r.name: [r.body, r.head] for r in rules},
        claims=claims,
    )
    namespaces = {
        ns
        for ns, module in lock['modules'].items()
        if module.get('package', {}).get('kind') == 'dictionary'
    }
    if namespaces:
        payload['provenance'] = {
            'manifest': lock,
            'facts': [
                dict(
                    premise=facts[atom],
                    dictionaries=dictionary_refs([list(atom)], namespaces),
                )
                for atom in sorted(facts)
            ],
            'rules': {
                rule.name: dictionary_refs(
                    [list(a) for a in (*rule.body, rule.head)],
                    namespaces,
                )
                for rule in rules
            },
        }
    return payload


def pack(
    payload: dict[str, Any],
) -> dict[str, Any]:
    """
    Wrap the proof payload with its format and integrity digest.

    Parameters
    ----------
    payload : dict
        Structured request or proof data.

    Returns
    -------
    dict
        Envelope containing the payload and digest.
    """
    doc: dict[str, Any] = json.loads(
        json.dumps(
            dict(format='MODEL-Horn/1', payload=payload, sha256=digest(payload)),
        ),
    )
    replay(doc)
    return doc


def certificate(
    program: Program,
) -> dict[str, Any]:
    """
    Produce a portable certificate for the program's obligations.

    Parameters
    ----------
    program : Program
        Parsed ontology, facts, rules, and commands.

    Returns
    -------
    dict
        Certificate ready for independent replay.
    """
    payload = horn_payload(program)
    _, facts, rules, commands = program
    scripts = getattr(facts, 'schema', {}).get('scripts', {})
    namespace = manifest(program)['entry']
    for claim, (kind, _) in zip(
        payload['claims'],
        (c for c in commands if c[0] != 'select'),
        strict=False,
    ):
        script = scripts.get(claim['name']) if kind == 'theorem' else None
        claim['steps'] = derive(
            facts,
            rules,
            claim['given'],
            claim['goal'],
            script,
            namespace,
        )
    return pack(payload)


def output(
    path: Path | None,
    ext: str,
    data: dict[str, Any] | str,
) -> None:
    """
    Write a proof artifact beside the source file.

    Parameters
    ----------
    path : Path
        Location of the source or artifact.
    ext : str
        Suffix of the output artifact.
    data : str or dict
        Text or structured data to serialize.

    Raises
    ------
    ValueError
        If the destination is missing or would overwrite the source.
    OSError
        If the output cannot be written.
    """
    if path is None:
        raise ValueError('artifact generation needs a source file path')
    dest = path.with_suffix(ext)
    require(
        dest.resolve() != path.resolve() and not dest.is_symlink(),
        'invalid output destination',
    )
    text = (
        data
        if isinstance(data, str)
        else json.dumps(data, ensure_ascii=False, indent=2, sort_keys=True)
    )
    dest.write_text(text + '\n', encoding='utf8', newline='\n')
    print(dest)


def dispatch(
    args: Namespace,
    src: str,
    path: Path | None,
) -> None:
    """
    Run the requested compilation or certificate operation.

    Parameters
    ----------
    args : Namespace
        Parsed command options.
    src : str
        Source text to interpret.
    path : Path
        Location of the source or artifact.

    Raises
    ------
    ValueError
        If the source, artifact, or requested explanation is invalid.
    """
    if args.action == 'verify':
        doc = json.loads(src)
        if args.against:
            ref = checked_file(args.against)
        if isinstance(doc, dict) and doc.get('format') == 'MODEL-lock/1':
            require(
                args.against and doc == manifest(ref),
                'lock requires matching --against source',
            )
            print('VERIFIED module lock')
            return
        data = replay(doc)
        if args.against:
            require(
                certificate(ref)['payload'] == data,
                'certificate does not match source',
            )
        print(
            'VERIFIED',
            len(data['claims']),
            'claim(s)',
            'against source' if args.against else 'under embedded premises',
        )
        return
    program = checked(src, path)
    if args.action == 'compile':
        lock = manifest(program)
        output(path, '.modelir', dump_ir(program))
        output(path, '.modellock', lock)
        return
    if (
        args.action == 'export'
        and isinstance(program[1], Facts)
        and source_level(getattr(program[1], 'schema', {}).get('version')) >= 25
        and (
            program[1].schema.get('formulas')
            or 'natural_functions' in program[1].module.graph_blocks
        )
    ):
        from .interop.lean import export_lean

        print(export_lean(src, path), end='')
        return
    facts = program[1]
    if (
        args.action == 'explain'
        and isinstance(facts, Facts)
        and getattr(facts, 'schema', {}).get('formulas')
    ):
        from .logic.arguments import explain_arguments
        from .logic.truth_tables import DEFAULT_MAX_ROWS

        require(args.fmt != 'latex', 'propositional explanations require text output')
        require(
            not program[3] and not facts.schema.get('induction'),
            'explain requires separate propositional and other proof requests',
        )
        limit = DEFAULT_MAX_ROWS if args.max_rows is None else args.max_rows
        print(explain_arguments(facts, formal=args.level == 'formal', max_rows=limit))
        return
    if args.action == 'explain' and args.max_rows is not None:
        raise ValueError('--max-rows requires propositional formulas')
    doc = certificate(program)
    if args.action == 'prove':
        output(path, '.modelproof', doc)
        print('PROVED', len(doc['payload']['claims']), 'claim(s)')
    else:
        from .presentation import explain, lean

        print(
            lean(doc['payload'])
            if args.action == 'export'
            else explain(doc['payload'], args.level or 'beginner', args.fmt == 'latex'),
        )


# !SECTION
