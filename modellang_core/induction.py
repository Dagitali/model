"""
:mod:`modellang_core.induction` module.

Exact induction over polynomial recurrences and finite constructor trees.
"""

from __future__ import annotations

import ast
import re
from typing import TYPE_CHECKING, Any

from .kernel import require
from .logic import ID
from .syntax import Node

if TYPE_CHECKING:
    import sympy as sp

# SECTION: FUNCTIONS


def fields(
    node: Node,
) -> dict[str, str | Node]:
    """
    Read scalar fields and nested declarations by name.

    Parameters
    ----------
    node : Node
        Parsed declaration with its source location.

    Returns
    -------
    dict
        Declaration fields keyed by name.
    """
    return {k: v if v else child for k, v, child in node.mapping()}


def scalar(
    value: str | Node,
) -> str:
    """
    Require an inline value.

    Parameters
    ----------
    value : object
        Value to check or convert.

    Returns
    -------
    str
        Value without a nested declaration.
    """
    require(isinstance(value, str), 'expected an inline expression')
    return value


def block(
    value: str | Node,
) -> dict[str, str | Node]:
    """
    Extract fields from a nested declaration.

    Parameters
    ----------
    value : object
        Value to check or convert.

    Returns
    -------
    dict
        Fields of the nested declaration.
    """
    require(not isinstance(value, str), 'expected an indented block')
    return fields(value)


def polynomial(
    text: str,
    env: dict[str, sp.Symbol],
) -> sp.Expr:
    """
    Translate permitted arithmetic operations without executing source text.

    Parameters
    ----------
    text : str
        Source text to interpret.
    env : dict
        Current bindings for variables.

    Returns
    -------
    sympy.Expr
        Exact expression in the supplied environment.

    Raises
    ------
    ValueError
        If the expression uses syntax outside the polynomial grammar.
    """
    from math import comb

    import sympy as sp

    text = scalar(text).strip()
    require(
        len(text) <= 512 and re.fullmatch(r'[a-zA-Z_0-9. +*/()^\-]+', text),
        'invalid polynomial',
    )
    try:
        root = ast.parse(text.replace('^', '**'), mode='eval').body
    except SyntaxError:
        raise ValueError('invalid polynomial ' + text) from None

    def visit(
        t: ast.AST,
    ) -> sp.Expr:
        """
        Translate a recurrence term to an exact symbolic expression.

        Parameters
        ----------
        t : ast.AST
            Arithmetic syntax node being translated.

        Returns
        -------
        sympy.Expr
            Exact value of the subtree.

        Raises
        ------
        ValueError
            If the subtree contains an unsupported operation.
        """
        if isinstance(t, ast.Constant) and type(t.value) is int:
            return sp.Integer(t.value)
        if isinstance(t, (ast.Name, ast.Attribute)):
            name = ast.unparse(t)
            require(name in env, 'unknown induction variable ' + name)
            return env[name]
        if isinstance(t, ast.UnaryOp) and isinstance(t.op, (ast.UAdd, ast.USub)):
            value = visit(t.operand)
            return -value if isinstance(t.op, ast.USub) else value
        require(isinstance(t, ast.BinOp), 'expected polynomial arithmetic')
        x, y = visit(t.left), visit(t.right)
        if isinstance(t.op, ast.Add):
            result = x + y
        elif isinstance(t.op, ast.Sub):
            result = x - y
        elif isinstance(t.op, ast.Mult):
            require(
                len(sp.Add.make_args(x.expand())) * len(sp.Add.make_args(y.expand()))
                <= 4096,
                'product expansion too large',
            )
            result = x * y
        elif isinstance(t.op, ast.Div):
            require(y.is_Rational and y != 0, 'division requires a nonzero constant')
            result = x / y
        elif isinstance(t.op, ast.Pow):
            require(
                y.is_Integer and 0 <= y <= 12,
                'expected integer exponent from 0 to 12',
            )
            count = len(sp.Add.make_args(x.expand()))
            require(
                comb(count + int(y) - 1, int(y)) <= 4096,
                'power expansion too large',
            )
            result = x**y
        else:
            raise ValueError('unsupported polynomial operator')
        require(
            all(
                max(abs(int(a.p)).bit_length(), int(a.q).bit_length()) <= 4096
                for a in result.atoms(sp.Rational)
            ),
            'integer too large',
        )
        if result.free_symbols:
            require(
                sp.total_degree(result) <= 16
                and len(sp.Add.make_args(result.expand())) <= 512,
                'polynomial too large',
            )
        return result

    return visit(root)


def case(
    label: str,
    zero: bool,
    detail: str,
) -> dict[str, Any]:
    """
    Record the outcome and evidence for one induction case.

    Parameters
    ----------
    label : str
        Name used to identify the statement in reports.
    zero : object
        Residual tested for equality to zero.
    detail : str
        Additional text for the selected node.

    Returns
    -------
    dict
        Case label, outcome and supporting detail.
    """
    return dict(case=label, status='PROVED' if zero else 'OPEN', detail=detail)


def natural(
    name: str,
    cfg: dict[str, str | Node],
    plan: dict[str, dict[str, Any]],
) -> dict[str, Any]:
    """
    Check the base and successor cases for a sequence.

    Parameters
    ----------
    name : str
        Identifier to look up or declare.
    cfg : dict
        Options governing the declaration.
    plan : object
        Requested strategy or execution plan.

    Returns
    -------
    dict
        Proof report for the sequence.
    """
    import sympy as sp

    from .discovery import patterns

    required = {'start', 'base', 'step'}
    require(
        cfg.keys() in (required | {'formula'}, required | {'sequence'}),
        'expected start, base, step and either formula or sequence',
    )
    require(
        re.fullmatch(r'[0-9]+', scalar(cfg['start'])),
        'start must be a natural number',
    )
    start = int(cfg['start'])
    base = polynomial(cfg['base'], {})
    n, previous = sp.symbols('n previous')
    step = polynomial(cfg['step'], dict(n=n, previous=previous))
    require(sp.degree(step, previous) <= 1, 'step must be affine in previous')
    seq = cfg.get('sequence')
    if seq is not None:
        data = plan.get('sequences', {}).get(scalar(seq))
        require(
            data and start == 1,
            'discovered sequences require a selected sequence starting at 1',
        )
        candidate = next(
            (r for r in patterns(seq, data) if r['kind'] == 'polynomial'),
            None,
        )
        require(candidate, 'no supported polynomial for ' + seq)
        formula = candidate['statement'].split(' = ', 1)[1]
        value = base
        for i, v in enumerate(data['values'], 1):
            require(value == v, f'recurrence conflicts with {seq} at index {i}')
            value = step.xreplace({n: sp.Integer(i), previous: value})
    else:
        formula = scalar(cfg['formula'])
    f = polynomial(formula, {'n': n})
    first = f.subs(n, start)
    actual = step.xreplace({previous: f})
    target = f.subs(n, n + 1)
    residual = sp.expand(actual - target)
    cases = [
        case(
            f'Base n = {start}',
            base == first,
            f'Initial value {base}, formula value {first}',
        ),
        case(
            'Successor',
            residual == 0,
            f'Assume a(n) = {formula} for arbitrary n >= {start}. After substitution, a(n+1) - f(n+1) = {residual}',
        ),
    ]
    report = dict(
        name=name,
        method='mathematical induction',
        statement=f'a(n) = {formula} for n >= {start}',
        definition=cfg,
        cases=cases,
        status='PROVED',
    )
    if seq:
        report['sequence'] = seq
    if first != base or residual != 0:
        # A nonzero degree-d residual cannot vanish at d+1 consecutive integers.
        index = start
        value = base
        if first == base:
            index = (
                next(
                    i
                    for i in range(start, start + int(sp.degree(residual, n)) + 1)
                    if residual.subs(n, i) != 0
                )
                + 1
            )
            value = actual.subs(n, index - 1)
        report.update(
            status='REFUTED',
            counterexample=dict(
                n=index,
                actual=str(value),
                claimed=str(f.subs(n, index)),
            ),
        )
    return report


def structure(
    node: Node,
) -> dict[str, dict[str, Any]]:
    """
    Read constructors and measures for a finite signature.

    Parameters
    ----------
    node : Node
        Parsed declaration with its source location.

    Returns
    -------
    dict
        Constructors and their measures.
    """
    import sympy as sp

    cfg = block(node)
    require(
        cfg.keys()
        == {
            'constructors',
            'measures',
        },
        'expected constructors and measures',
    )
    ctors = {}
    for k, raw in block(cfg['constructors']).items():
        require(
            re.fullmatch(ID, k) and re.fullmatch(r'\[.*\]', scalar(raw)),
            'expected Constructor: [child, ...]',
        )
        args = raw[1:-1].strip()
        children = [x.strip() for x in args.split(',')] if args else []
        require(
            len(set(children)) == len(children)
            and all(re.fullmatch(ID, x) for x in children),
            'invalid or repeated child',
        )
        ctors[k] = children
    require([] in ctors.values(), 'structure needs a base constructor')
    measures = {k: block(v) for k, v in block(cfg['measures']).items()}
    for k, rows in measures.items():
        require(
            re.fullmatch(ID, k) and rows.keys() == ctors.keys(),
            'every measure requires exactly one equation per constructor',
        )
    for k, args in ctors.items():
        env = {f'{a}.{m}': sp.Symbol(f'{a}.{m}') for a in args for m in measures}
        for rows in measures.values():
            polynomial(rows[k], env)
    return dict(constructors=ctors, measures=measures)


def structural(
    name: str,
    cfg: dict[str, str | Node],
    types: dict[str, dict[str, Any]],
) -> dict[str, Any]:
    """
    Verify the induction obligations for each constructor.

    Parameters
    ----------
    name : str
        Identifier to look up or declare.
    cfg : dict
        Options governing the declaration.
    types : dict
        Type declarations in the current scope.

    Returns
    -------
    dict
        Verification results for the supplied invariant.
    """
    import sympy as sp

    require(
        cfg.keys() == {'structure', 'claim'} and scalar(cfg['structure']) in types,
        'expected a known structure and claim',
    )
    data = types[cfg['structure']]
    measures = data['measures']
    symbols = {m: sp.Symbol(m) for m in measures}
    parts = scalar(cfg['claim']).split('=')
    require(len(parts) == 2, 'expected equality between measures')
    lhs, rhs = (polynomial(s, symbols) for s in parts)
    claim = sp.expand(lhs - rhs)
    cases = []
    witness = None
    bases = {
        k: {m: polynomial(rows[k], {}) for m, rows in measures.items()}
        for k, children in data['constructors'].items()
        if not children
    }
    for ctor, children in data['constructors'].items():
        env = {f'{a}.{m}': sp.Symbol(f'{a}.{m}') for a in children for m in measures}
        values = {
            symbols[m]: polynomial(rows[ctor], env) for m, rows in measures.items()
        }
        # Bound work before composing nonlinear measures with the goal.
        from math import comb

        terms = 0
        for term in sp.Add.make_args(claim):
            count = 1
            for symbol, power in term.as_powers_dict().items():
                if symbol in values:
                    size = len(sp.Add.make_args(values[symbol].expand()))
                    count *= comb(size + int(power) - 1, int(power))
            terms += count
        require(terms <= 4096, 'constructor expansion too large')
        residual = sp.expand(claim.xreplace(values))
        hypotheses = [
            claim.xreplace({s: env[f'{a}.{m}'] for m, s in symbols.items()})
            for a in children
        ]
        remainder = residual
        if hypotheses and claim != 0:
            _, remainder = sp.reduced(residual, hypotheses, *env.values(), domain=sp.QQ)
        detail = (
            'Assume ' + ', '.join(f'{h} = 0' for h in hypotheses) + '. '
            if children
            else 'Base. '
        )
        cases.append(
            case(
                ctor,
                remainder == 0,
                detail + f'Residual {residual} reduces to {remainder}.',
            ),
        )
        if children and remainder != 0 and not witness:
            # Only a concrete constructor application may refute an open case.
            for leaf, base in bases.items():
                assignment = {
                    env[f'{a}.{m}']: v for a in children for m, v in base.items()
                }
                if residual.xreplace(assignment) != 0:
                    witness = dict(
                        constructor=ctor,
                        children=[leaf] * len(children),
                        actual=str(lhs.xreplace(values).xreplace(assignment)),
                        claimed=str(rhs.xreplace(values).xreplace(assignment)),
                    )
                    break
        if not children and remainder != 0:
            witness = dict(
                constructor=ctor,
                actual=str(lhs.xreplace(values)),
                claimed=str(rhs.xreplace(values)),
            )
    result = dict(
        name=name,
        method='structural induction',
        structure=cfg['structure'],
        statement=cfg['claim'],
        cases=cases,
        status='PROVED' if all(c['status'] == 'PROVED' for c in cases) else 'UNKNOWN',
    )
    if witness:
        result.update(status='REFUTED', counterexample=witness)
    return result


def collect(
    blocks: dict[str, Node],
    plan: dict[str, dict[str, Any]],
) -> dict[str, dict[str, Any]]:
    """
    Compile inductive structures and proof reports.

    Parameters
    ----------
    blocks : dict
        Source sections indexed by header.
    plan : object
        Requested strategy or execution plan.

    Returns
    -------
    dict
        Structures and associated proof results.
    """
    types = {}
    proofs = []
    if 'structures' in blocks:
        for name, node in fields(blocks['structures']).items():
            require(re.fullmatch(ID, name), 'invalid structure name')
            types[name] = structure(node)
    linked = set()
    if 'induction' in blocks:
        for name, node in fields(blocks['induction']).items():
            require(re.fullmatch(ID, name), 'invalid induction name')
            cfg = block(node)
            if 'structure' in cfg:
                proof = structural(name, cfg, types)
            else:
                proof = natural(name, cfg, plan)
                if 'sequence' in proof:
                    require(
                        proof['sequence'] not in linked,
                        'ambiguous recurrence for sequence',
                    )
                    linked.add(proof['sequence'])
            proofs.append(proof)
    return dict(structures=types, proofs=proofs)


# !SECTION
