"""
:mod:`modellang_core.analogy.verification` module.

Check mapped premises, theorem proofs, and antecedent feasibility.
"""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING, Any

from ..kernel import require
from ..language.source import Node, bullets, tree
from ..logic.horn import Rule
from .mapping import bind, replace, symbols
from .theory import Term, Theory, formula, local

if TYPE_CHECKING:
    import z3  # type: ignore[import-untyped]

    from ..logic.proofs.prover import Prover

# SECTION: FUNCTIONS


def check(
    prover: Prover,
    expr: z3.BoolRef,
) -> dict[str, Any]:
    # The fresh replay in solve() uses only premises in this prover.
    """
    Retain the proof status and evidence for one mapping obligation.

    Parameters
    ----------
    prover : Prover
        Reasoning context with the current premises.
    expr : z3.ExprRef
        Solver expression for the current obligation.

    Returns
    -------
    dict
        Verdict and selected proof metadata.
    """
    from ..logic.proofs.search import solve

    row = solve(prover, 'obligation', '', expr)
    return {k: row[k] for k in ('status', 'method', 'selected', 'reason')}


def evaluate_plan(
    node: Node,
    path: Path | None,
) -> dict[str, Any]:
    """
    Resolve both endpoints and verify the proposed analogy.

    Parameters
    ----------
    node : Node
        Parsed declaration with its source location.
    path : Path or None
        Location of the source or artifact.

    Returns
    -------
    dict
        Report for the resolved source and target.

    Raises
    ------
    ValueError
        If the plan has no input file or its endpoints are invalid.
    """
    if not path:
        raise ValueError('analogy plans require an input file path')
    fields = {k: (v, n) for k, v, n in node.mapping()}
    require(
        {'source', 'target', 'map'}
        <= fields.keys()
        <= {'source', 'target', 'map', 'theorems'},
        'expected source, target, map and optional theorems',
    )

    def endpoint(
        key: str,
    ) -> Path:
        """
        Locate a plan endpoint relative to the source file.

        Parameters
        ----------
        key : str
            Lookup key in the current scope.

        Returns
        -------
        Path
            Resolved ontology path.
        """
        rel = Path(fields[key][0])
        root = Path(path).resolve().parent
        file = (root / rel).resolve()
        require(
            not rel.is_absolute()
            and file.is_relative_to(root)
            and file.suffix == '.model',
            'expected relative .model path inside the plan directory',
        )
        return file

    pairs = {k: v for k, v, n in fields['map'][1].mapping() if n.leaf()}
    goals = list(bullets(fields['theorems'][1])) if 'theorems' in fields else None
    require(goals is None or goals, 'empty theorem list')
    return verify_analogy(endpoint('source'), endpoint('target'), pairs, theorems=goals)


def nonvacuous(
    prover: Prover,
    expr: z3.BoolRef,
) -> str:
    """
    Classify whether the antecedent can hold.

    Parameters
    ----------
    prover : Prover
        Reasoning context with the current premises.
    expr : z3.ExprRef
        Solver expression for the current obligation.

    Returns
    -------
    str
        Feasibility status for the antecedent.
    """
    z = prover.z
    while z.is_quantifier(expr) and expr.is_forall():
        args = [
            z.FreshConst(expr.var_sort(i), 'witness') for i in range(expr.num_vars())
        ]
        expr = z.substitute_vars(expr.body(), *reversed(args))
    if not z.is_implies(expr):
        return 'not applicable'
    impossible, _ = prover.try_unsat(expr.arg(0))
    return (
        'impossible'
        if impossible
        else 'unknown'
        if impossible is None
        else 'satisfiable'
    )


def read_plan(
    path: str | Path,
) -> tuple[dict[str, Any], Path]:
    """
    Load a plan and locate the target ontology.

    Parameters
    ----------
    path : Path
        Location of the source or artifact.

    Returns
    -------
    tuple
        Verification report and target path.

    Raises
    ------
    ValueError
        If the input is not a standalone analogy plan.
    """
    p = Path(path).resolve()
    text = p.read_text(encoding='utf8')
    from ..language.validation import checked

    _, facts, _, _ = checked(text, p)
    report = getattr(facts, 'schema', {}).get('analogy')
    if not isinstance(report, dict) or not report:
        raise ValueError('expected a standalone analogy plan')
    block = next(n for k, _, n in tree(text).mapping() if k == 'analogy')
    target = next(v for k, v, _ in block.mapping() if k == 'target')
    return report, p.parent / target


def verify_analogy(
    source: str | Path,
    target: str | Path,
    mapping: dict[str, str],
    *,
    theorems: list[str] | None = None,
) -> dict[str, object]:
    """
    Check a proposed mapping and selected transfers.

    Parameters
    ----------
    source : str or Path
        Source ontology file.
    target : str or Path
        Independent target ontology file.
    mapping : dict
        Source symbols mapped to target names.
    theorems : list of str, optional
        Named source goals. Defaults to all goals.

    Returns
    -------
    dict[str, object]
        Verification status and evidence for transferred goals.

    Raises
    ------
    ValueError
        If a symbol or requested theorem is invalid.
    """
    a, b = Theory(source), Theory(target)
    require(a.path != b.path, 'choose two independent ontology files')
    rename = bind(a, b, mapping, True)
    names = sorted(a.goals) if theorems is None else list(theorems)
    require(
        len(set(names)) == len(names) and set(names) <= a.goals.keys(),
        'unknown or duplicate source theorem',
    )

    obligations = []
    for premise in a.premises:
        terms: tuple[Term, ...]
        if premise[0] == 'signature':
            terms = premise[2]
            key, domain, rng, lo, hi = replace(premise[2], rename)
            sig = b.prover.signatures[key]
            same = (domain, rng, lo, hi) == (
                sig.domain,
                sig.range,
                sig.minimum,
                sig.maximum,
            )
            result = dict(
                status='PROVED' if same else 'MISMATCH',
                method='signature comparison',
                selected=[key],
                reason='' if same else 'domain, range or cardinality differs',
            )
            statement = (
                f'{key} : {domain} → {rng} [{lo}..{hi if hi is not None else '*'}]'
            )
        elif premise[0] == 'rule':
            rule = premise[2]
            terms = (rule.body, rule.head)
            r = Rule(rule.name, replace(rule.body, rename), replace(rule.head, rename))
            statement = str(r).split(': ', 1)[1]
            result = check(b.prover, b.prover.rule(r))
        else:
            terms = premise[2]
            translated = replace(terms, rename)
            statement = formula(translated)
            result = check(b.prover, b.prover.formula(translated, {}))
        involved = rename.keys() & symbols(terms)
        obligations.append(
            dict(
                kind=premise[0],
                source=premise[1],
                translated=statement,
                symbols=sorted({local(rename[key]) for key in involved}),
                **result,
            ),
        )
    preserved = all(r['status'] == 'PROVED' for r in obligations)
    transfers = []
    for name in names:
        t = a.goals[name]
        mapped = replace(t, rename)
        src = a.prover.formula(t, {})
        dst = b.prover.formula(mapped, {})
        original = check(a.prover, src)
        target_check = check(b.prover, dst)
        original['antecedent'] = nonvacuous(a.prover, src)
        target_check['antecedent'] = nonvacuous(b.prover, dst)
        reasons = []
        if not preserved:
            reasons.append('unverified mapping')
        for side, item in (('source', original), ('target', target_check)):
            if item['status'] != 'PROVED':
                reasons.append(side + ' ' + item['status'])
            if item['antecedent'] not in ('satisfiable', 'not applicable'):
                reasons.append(side + ' antecedent ' + item['antecedent'])
        transfers.append(
            dict(
                name=name,
                statement=formula(t),
                translated=formula(mapped),
                target_formula=formula(mapped, 'domain.'),
                source_check=original,
                target_check=target_check,
                status='BLOCKED' if reasons else 'TRANSFERRED',
                reasons=reasons,
            ),
        )
    return dict(
        source=a.info,
        target=b.info,
        map=dict(sorted(mapping.items())),
        matched=sum(replace(t, rename) in b.features for t in a.features),
        features=len(a.features),
        mapping_status='VERIFIED' if preserved else 'UNVERIFIED',
        obligations=obligations,
        transfers=transfers,
        status='VERIFIED'
        if preserved and all(t['status'] == 'TRANSFERRED' for t in transfers)
        else 'BLOCKED',
    )


# !SECTION
