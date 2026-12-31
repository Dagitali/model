"""
:mod:`modellang_core.certificates` module.

Construct explicit proofs and portable artifacts.
"""

from __future__ import annotations

import json
from argparse import Namespace
from collections.abc import Iterator
from pathlib import Path
from typing import Any, TypedDict

from .kernel import dictionary_refs, digest, replay, require
from .language.syntax import SOURCE_VERSION as SOURCE_VERSION
from .language.syntax import Facts, dump_ir, source_level
from .language.syntax import source_header as source_header
from .language.syntax import typed_facts as typed_facts
from .language.validation import checked as checked
from .language.validation import checked_file
from .logic.horn import Atom, Program, Rule, close, predicate_index, trace
from .provenance import manifest as manifest

# SECTION: TYPES


# The portable proof format uses a JSON array for each application.
type Formula = tuple[Any, ...]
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
        'this construction path supports signed Horn goals only; use prove for formulas',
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
            dict(
                format='MODEL-Deduction/1' if 'axioms' in payload else 'MODEL-Horn/1',
                payload=payload,
                sha256=digest(payload),
            ),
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
    if getattr(program[1], 'schema', {}).get('formulas'):
        return pack(_deduction_payload(program))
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
    if (
        args.action == 'export'
        and isinstance(facts, Facts)
        and getattr(facts, 'schema', {}).get('formulas')
    ):
        raise ValueError('legacy export supports signed Horn goals only')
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
    steps: list[tuple[str, list[int], Formula]] = []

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

    emit(goal)
    return steps


def _deduction_payload(
    program: Program,
) -> dict[str, Any]:
    """
    Build independent derivations for every supported named obligation.

    Parameters
    ----------
    program : Program
        Checked source containing formula requests.

    Returns
    -------
    dict
        Named axioms, claim derivations, and source digest.

    Raises
    ------
    ValueError
        A declaration or proof request cannot be replayed.
    """
    _, facts, _, commands = program
    assert isinstance(facts, Facts)
    require(
        not commands and not facts.schema.get('induction'),
        'mixed proof obligations',
    )
    axioms: list[tuple[str, Formula]] = []
    goals: list[tuple[str, Formula]] = []
    for kind, name, tree in facts.schema['formulas']:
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
    return dict(lock=digest(manifest(program)), axioms=axioms, claims=claims)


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
