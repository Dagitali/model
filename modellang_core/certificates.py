"""
:mod:`modellang_core.certificates` module.

Construct explicit proofs, source manifests and portable artifacts.
"""

from __future__ import annotations

import hashlib
import json
from argparse import Namespace
from pathlib import Path
from typing import TYPE_CHECKING, Any, TypedDict

from .kernel import digest, replay, require
from .logic import Atom, Program, Rule, close, predicate_index, trace
from .syntax import (
    SOURCE_VERSION,
    Facts,
    dump_ir,
    source_header,
    source_level,
    typed_facts,
)
from .validation import checked as checked
from .validation import checked_file

if TYPE_CHECKING:
    from .modules import Module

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


def manifest(
    program: Program,
) -> dict[str, Any]:
    """
    Build a manifest of module versions, hashes and imports.

    Parameters
    ----------
    program : Program
        Parsed ontology, facts, rules and commands.

    Returns
    -------
    dict
        Entry identity and source hashes for the import graph.
    """
    entry = getattr(program[1], 'module', None)
    if not entry:
        name, facts, _, _ = program
        facts = typed_facts(
            facts,
            'use a native MODEL file with an ontology: header',
            'original',
        )
        header = source_header(facts.original)
        return {
            'format': 'MODEL-lock/1',
            'entry': name,
            'modules': {
                name: dict(
                    version=header.removesuffix('.0') if header else SOURCE_VERSION,
                    sha256=hashlib.sha256(facts.original.encode()).hexdigest(),
                    imports={},
                ),
            },
        }
    modules = {}

    def visit(
        m: Module,
    ) -> None:
        """
        Add one imported module and its dependencies to the manifest.

        Parameters
        ----------
        m : Module
            Module that owns the declarations.
        """
        if m.namespace in modules:
            return
        modules[m.namespace] = dict(
            version=m.version,
            sha256=hashlib.sha256(m.source.encode()).hexdigest(),
            imports={k: d.namespace for k, d in m.imports.items()},
        )
        for dep in m.imports.values():
            visit(dep)

    visit(entry)
    return dict(format='MODEL-lock/1', entry=entry.namespace, modules=modules)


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
        Parsed ontology, facts, rules and commands.

    Returns
    -------
    dict
        Ground facts, rules, claims and source lock.
    """
    _, facts, rules, commands = program
    lock = manifest(program)
    require(
        not getattr(facts, 'schema', {}).get('formulas')
        and not getattr(facts, 'schema', {}).get('induction'),
        'portable proofs support positive Horn goals only; use prove for formulas',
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
    return dict(
        lock=digest(lock),
        facts=sorted(facts),
        rules={r.name: [r.body, r.head] for r in rules},
        claims=claims,
    )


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
    doc = json.loads(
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
        Parsed ontology, facts, rules and commands.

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
    args : sequence
        Operands in the order supplied by the caller.
    src : str
        Source text to interpret.
    path : Path
        Location of the source or artifact.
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
        from .lean import export_lean

        print(export_lean(src, path), end='')
        return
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
