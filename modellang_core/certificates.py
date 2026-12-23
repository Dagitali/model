"""
:mod:`modellang_core.certificates` module.

Construct explicit proofs, source manifests and portable artifacts.
"""

import hashlib
import json
from pathlib import Path

from .kernel import digest, replay, require
from .logic import Program, close, matches, substitute, verify
from .modules import validate
from .syntax import SOURCE_VERSION, dump_ir, parse, source_header, source_level

# SECTION: FUNCTIONS


def manifest(
    program,
):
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
        require(
            hasattr(facts, 'original'),
            'use a native MODEL file with an ontology: header',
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
        m,
    ):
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


def checked(
    src: str,
    path: Path | None,
) -> Program:
    """
    Validate consistency and replay the derived proof.

    Parameters
    ----------
    src : str
        Ontology source.
    path : Path, optional
        Source location for import resolution.

    Returns
    -------
    Program
        Parsed program with checked assumptions.

    Raises
    ------
    ValueError
        If parsing, proof replay or consistency checking fails.
    """
    program = parse(src, path)
    _, facts, rules, _ = program
    if hasattr(facts, 'declared'):
        facts.original = src
    proof, _ = close(facts, rules)
    verify(proof, facts, rules)
    validate(facts, proof)
    if 'formulas' in getattr(facts, 'schema', {}):
        from .prover import Prover

        Prover(facts, rules).consistent()
    return program


def derive(
    facts,
    rules,
    given,
    goal,
    script,
    namespace,
):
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
    """
    known = dict.fromkeys([*sorted(facts), *given], 'initial')
    ids = {a: i for i, a in enumerate([*sorted(facts), *given])}
    steps = []
    if script is not None:
        lookup = {r.name: r for r in rules}
        for name in script:
            full = name if '.' in name else namespace + '.' + name
            require(full in lookup, 'unknown proof rule ' + full)
            r = lookup[full]
            index = {}
            for a in known:
                index.setdefault(a[0], []).append(a)
            choices = {
                substitute(r.head, env): parents
                for env, parents in matches(r.body, index)
                if substitute(r.head, env) not in known
            }
            require(len(choices) == 1, 'apply requires one new conclusion for ' + full)
            a, parents = next(iter(choices.items()))
            known[a] = full
            ids[a] = len(facts) + len(given) + len(steps)
            steps.append([full, [ids[p] for p in parents], a])
        require(
            goal in known and (not steps or steps[-1][2] == goal),
            'qed does not establish the requested goal',
        )
    else:
        steps = completion([*sorted(facts), *given], rules, goal)
        require(steps is not None, 'goal outside Horn closure: ' + ' '.join(goal))
    return steps


def completion(
    rows,
    rules,
    goal,
):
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
    proof, _ = close(dict.fromkeys(rows), rules)
    if goal not in proof:
        return None
    needed = {goal}
    for atom, (_, parents) in reversed(list(proof.items())):
        if atom in needed:
            needed.update(parents)
    ids = {a: i for i, a in enumerate(rows)}
    tail = []
    for atom, (label, parents) in proof.items():
        if atom in needed and parents:
            ids[atom] = len(rows) + len(tail)
            tail.append([label, [ids[p] for p in parents], atom])
    return tail


def horn_payload(
    program,
):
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
    claims = []
    for kind, arg in commands:
        if kind == 'select':
            continue
        name, given, goal = (
            (arg.name, arg.body, arg.head)
            if kind == 'theorem'
            else (f'goal_{len(claims) + 1}', (), arg)
        )
        claims.append(dict(name=name, given=given, goal=goal, steps=[]))
    require(claims, 'no proof obligations')
    return dict(
        lock=digest(lock),
        facts=sorted(facts),
        rules={r.name: [r.body, r.head] for r in rules},
        claims=claims,
    )


def pack(
    payload,
):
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
    program,
):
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
    path,
    ext,
    data,
):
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
    require(path is not None, 'artifact generation needs a source file path')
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
    args,
    src,
    path,
):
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
            ref = checked(args.against.read_text(encoding='utf8'), args.against)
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
