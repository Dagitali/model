"""
:mod:`modellang_core.interactive.comparison` module.

Compare independent, validated ontology snapshots without executing commands.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from ..language.provenance import manifest
from ..language.validation import Prepared
from ..logic.horn import Atom
from ..logic.learning import missing
from ..logic.proofs.prover import Prover
from ..logic.proofs.solver import check_claim
from ..presentation.rendering import render

if TYPE_CHECKING:
    import z3  # type: ignore[import-untyped]

# SECTION: PROTECTED FUNCTIONS


def _audit(
    snapshot: Prepared,
    prover: Prover,
) -> dict[str, list[str]]:
    """
    Test each rule independently against all the other premises.

    Parameters
    ----------
    snapshot : Prepared
        Program declaring the rules under review.
    prover : Prover
        Consistent snapshot with tracked premises.

    Returns
    -------
    dict
        Forced emptiness, individually redundant rules, and undecided checks.
    """
    empty, redundant, undecided = [], [], []
    for message in prover.class_conflicts(locations=False):
        if message.startswith('EMPTY '):
            empty.append(message.removeprefix('EMPTY '))
        else:
            undecided.append(message)
    rules = {'rule ' + rule.name for rule in snapshot.program[2]}
    z = prover.z
    solver = z.Solver()
    solver.set(timeout=5000)
    switches = [z.FreshBool() for _ in prover.premises]
    for switch, premise in zip(switches, prover.premises, strict=True):
        solver.add(z.Implies(switch, premise))
    for i, label in enumerate(prover.names.values()):
        if label not in rules:
            continue
        with solver:
            solver.add(z.Not(prover.premises[i]))
            result = solver.check(*switches[:i], *switches[i + 1 :])
            if result == z.unsat:
                redundant.append(label.removeprefix('rule '))
            elif result == z.unknown:
                undecided.append(f'{label}: {solver.reason_unknown()}')
    return dict(
        emptyClasses=empty,
        redundantRules=sorted(redundant),
        inconclusive=undecided,
    )


def _claims(
    snapshot: Prepared,
    prover: Prover,
    atoms: set[Atom],
) -> dict[tuple[str, str], z3.BoolRef]:
    """
    Index explicit obligations and the ground conclusions under review.

    Parameters
    ----------
    snapshot : Prepared
        Checked commands and closure.
    prover : Prover
        Snapshot vocabulary.
    atoms : set
        Changed ground facts and requested proof goals from both inputs.

    Returns
    -------
    dict
        Claims keyed by kind and qualified name.
    """
    claims = {(kind, name): expr for kind, name, expr in prover.goals}
    for command in snapshot.program[3]:
        if command[0] == 'theorem':
            claims['theorem', command[1].name] = prover.rule(command[1])
    for atom in sorted(atoms):
        try:
            claims['ground', render(atom)] = prover.atom(atom, {})
        except KeyError:
            # The other version may be the only one declaring this symbol.
            continue
    return claims


def _modules(
    snapshot: Prepared,
) -> dict[str, dict[str, str]]:
    """
    Identify modules without exporting paths or repository credentials.

    Parameters
    ----------
    snapshot : Prepared
        Independently linked source tree.

    Returns
    -------
    dict
        Namespace to source digest and optional package pins.
    """
    records = manifest(snapshot.program, include_packages=True)['modules']
    result = {}
    for name, record in records.items():
        package = record.get('package', {})
        pin = {'sha256': record['sha256']}
        for key in ('publisher', 'version', 'commit'):
            if package.get(key):
                pin[key] = package[key]
        if package:
            pin['packageSha256'] = package['sha256']
        result[name] = pin
    return result


# !SECTION


# SECTION: FUNCTIONS


def compare_versions(
    before: Prepared,
    after: Prepared,
) -> dict[str, Any]:
    """
    Recheck conclusions against independent versions of the same ontology.

    Parameters
    ----------
    before : Prepared
        Original ontology and its resolved dependencies.
    after : Prepared
        Updated ontology and its resolved dependencies.

    Returns
    -------
    dict
        Changed verdicts, evidence, source pins, and per-version findings.

    Raises
    ------
    ValueError
        If the snapshots are not comparable first-order ontologies.
    """
    old, new = before.prover, after.prover
    if old is None or new is None:
        raise ValueError('comparison requires two native first-order ontologies')
    entry = getattr(before.program[1], 'schema', {})['namespace']
    if entry != getattr(after.program[1], 'schema', {})['namespace']:
        raise ValueError('comparison requires the same entry namespace')
    sources, updated = _modules(before), _modules(after)
    modules = {
        name: dict(before=sources.get(name), after=updated.get(name))
        for name in sorted(sources.keys() | updated.keys())
        if sources.get(name) != updated.get(name)
    }
    atoms = before.proof.keys() ^ after.proof.keys()
    for snapshot in (before, after):
        atoms.update(cmd[1] for cmd in snapshot.program[3] if cmd[0] == 'prove')
    ground = {render(atom): atom for atom in atoms}
    left, right = _claims(before, old, atoms), _claims(after, new, atoms)
    previous = dict(zip(old.names.values(), old.premises, strict=True))
    # Moving a fact to a different line changes its label, not its meaning.
    current = set(new.premises)
    changes = []
    unresolved = []
    for key in sorted(left.keys() | right.keys()):
        kind, name = key
        absent = 'UNDECLARED' if kind == 'ground' else 'ABSENT'
        a, support = (
            check_claim(old.solver, old.names, left[key])
            if key in left
            else (absent, [])
        )
        b, replacement = (
            check_claim(new.solver, new.names, right[key])
            if key in right
            else (absent, [])
        )
        revised = key in left and key in right and not left[key].eq(right[key])
        if (
            a == b
            and not revised
            and b != 'INCONCLUSIVE'
            and not (kind == 'ground' and b == 'UNKNOWN')
        ):
            continue
        lost = (
            a == 'PROVED' and not revised and b in ('UNKNOWN', 'REFUTED', 'UNDECLARED')
        )
        removed = (
            [label for label in support if previous[label] not in current]
            if lost
            else []
        )
        needs = []
        if kind == 'ground' and b == 'UNKNOWN':
            needs = [
                dict(rule=rule, premise=render(need))
                for rule, need in missing(
                    ground[name],
                    after.program[2],
                    after.proof,
                    after.index,
                )
                if check_claim(new.solver, new.names, new.atom(need, {}))[0]
                == 'UNKNOWN'
            ]
        if a == b == 'UNKNOWN' and not revised:
            if needs:
                unresolved.append(dict(claim=name, candidates=needs))
            continue
        changes.append(
            dict(
                kind=kind,
                claim=name,
                before=a,
                after=b,
                revised=revised,
                lostSupport=lost,
                previousEvidence=[] if a == 'INCONCLUSIVE' else support,
                currentEvidence=[] if b == 'INCONCLUSIVE' else replacement,
                diagnostics=(support if a == 'INCONCLUSIVE' else [])
                + (replacement if b == 'INCONCLUSIVE' else []),
                missingPremises=removed,
                candidates=needs,
            ),
        )
    return dict(
        namespace=entry,
        modules=modules,
        changes=changes,
        unresolved=unresolved,
        before=_audit(before, old),
        after=_audit(after, new),
    )


# !SECTION
