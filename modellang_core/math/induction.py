"""
:mod:`modellang_core.math.induction` module.

Exact induction over polynomial recurrences and finite constructor trees.
"""

from __future__ import annotations

import ast
import re
from collections.abc import Iterator, Mapping
from contextlib import AbstractContextManager
from math import comb
from typing import TYPE_CHECKING, Any, NamedTuple, Protocol, Self

from ..kernel import require
from ..lexical import ID
from .sequences import SequenceConfig, fit_polynomial

if TYPE_CHECKING:
    import sympy as sp  # type: ignore[import-untyped]

# SECTION: PROTECTED TYPE ALIASES


type _Fields = dict[str, str | _Node]


# !SECTION


# SECTION: PROTECTED PROTOCOLS


class _Node(Protocol):
    """Read nested induction declarations with source-aware errors."""

    def locate_errors(self: Self) -> AbstractContextManager[None]:
        """Attach the source line to a declaration error."""
        ...

    def mapping(self: Self) -> Iterator[tuple[str, str, Self]]:
        """Iterate over field names, inline values, and child nodes."""
        ...


# !SECTION


# SECTION: PROTECTED CLASSES


class _Structure(NamedTuple):
    """Keep compiled equations local to the claims sharing a declaration."""

    constructors: dict[str, list[str]]
    measures: dict[str, _Fields]
    symbols: dict[str, sp.Symbol]
    equations: dict[str, dict[sp.Symbol, sp.Expr]]
    bindings: dict[str, list[dict[sp.Symbol, sp.Symbol]]]


# !SECTION


# SECTION: FUNCTIONS


def block(
    value: str | _Node,
) -> _Fields:
    """
    Extract fields from a nested declaration.

    Parameters
    ----------
    value : str or Node
        Inline text or a nested declaration.

    Returns
    -------
    dict
        Fields of the nested declaration.

    Raises
    ------
    ValueError
        If the value is inline.
    """
    if isinstance(value, str):
        raise ValueError('expected an indented block')
    return {key: text or node for key, text, node in value.mapping()}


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
        Case label, outcome, and supporting detail.
    """
    return dict(case=label, status='PROVED' if zero else 'OPEN', detail=detail)


def collect(
    blocks: Mapping[str, _Node],
    plan: dict[str, dict[str, Any]],
) -> dict[str, Any]:
    """
    Compile inductive structures and proof reports.

    Parameters
    ----------
    blocks : mapping
        Source sections indexed by header.
    plan : dict
        Only the selected sequence configurations are used.

    Returns
    -------
    dict
        Structures and associated proof results.
    """
    types = {}
    proofs = []
    if 'structures' in blocks:
        for name, value, node in blocks['structures'].mapping():
            with node.locate_errors():
                require(re.fullmatch(ID, name), 'invalid structure name')
                types[name] = structure(value or node)
    linked = set()
    if 'induction' in blocks:
        for name, value, node in blocks['induction'].mapping():
            with node.locate_errors():
                require(re.fullmatch(ID, name), 'invalid induction name')
                cfg = block(value or node)
                proof = (
                    structural(name, cfg, types)
                    if 'structure' in cfg
                    else natural(name, cfg, plan.get('sequences', {}))
                )
                if sequence := proof.get('sequence'):
                    require(sequence not in linked, 'ambiguous recurrence for sequence')
                    linked.add(sequence)
                proofs.append(proof)
    structures = {
        k: dict(constructors=v.constructors, measures=v.measures)
        for k, v in types.items()
    }
    return dict(structures=structures, proofs=proofs)


def natural(
    name: str,
    cfg: _Fields,
    sequences: Mapping[str, SequenceConfig],
) -> dict[str, Any]:
    """
    Check the base and successor cases for a sequence.

    Parameters
    ----------
    name : str
        Identifier to look up or declare.
    cfg : dict
        Options governing the declaration.
    sequences : mapping
        Selected observations and enabled methods by sequence name.

    Returns
    -------
    dict
        Proof report for the sequence.

    Raises
    ------
    ValueError
        If the recurrence or selected polynomial is invalid.
    """
    import sympy as sp

    required = {'start', 'base', 'step'}
    require(
        cfg.keys() in (required | {'formula'}, required | {'sequence'}),
        'expected start, base, step and either formula or sequence',
    )
    initial = scalar(cfg['start'])
    require(re.fullmatch(r'[0-9]+', initial), 'start must be a natural number')
    start = int(initial)
    base = polynomial(cfg['base'], {})
    n, previous = sp.symbols('n previous')
    step = polynomial(cfg['step'], dict(n=n, previous=previous))
    require(sp.degree(step, previous) <= 1, 'step must be affine in previous')
    if 'sequence' in cfg:
        seq = scalar(cfg['sequence'])
        data = sequences.get(seq)
        if not data or start != 1:
            raise ValueError(
                'discovered sequences require a selected sequence starting at 1',
            )
        fit = (
            fit_polynomial(data['values']) if 'polynomial' in data['methods'] else None
        )
        if fit is None:
            raise ValueError('no supported polynomial for ' + seq)
        formula = str(fit.expression)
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
    report: dict[str, Any] = dict(
        name=name,
        method='mathematical induction',
        statement=f'a(n) = {formula} for n >= {start}',
        definition=cfg,
        cases=cases,
        status='PROVED',
    )
    if 'sequence' in cfg:
        report['sequence'] = cfg['sequence']
    if first == base and residual == 0:
        return report
    index, value = start, base
    if first == base:
        # A nonzero degree-d residual cannot vanish at d+1 consecutive integers.
        degree = int(sp.degree(residual, n))
        failed = next(
            i for i in range(start, start + degree + 1) if residual.subs(n, i) != 0
        )
        index, value = failed + 1, actual.subs(n, failed)
    report.update(
        status='REFUTED',
        counterexample=dict(n=index, actual=str(value), claimed=str(f.subs(n, index))),
    )
    return report


def polynomial(
    text: str | _Node,
    env: dict[str, sp.Symbol],
) -> sp.Expr:
    """
    Translate permitted arithmetic operations without executing source text.

    Parameters
    ----------
    text : str or Node
        Inline expression or a nested block to reject.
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
        if not isinstance(t, ast.BinOp):
            raise ValueError('expected polynomial arithmetic')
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


def scalar(
    value: str | _Node,
) -> str:
    """
    Require an inline value.

    Parameters
    ----------
    value : str or Node
        Inline text or a nested declaration.

    Returns
    -------
    str
        Value without a nested declaration.

    Raises
    ------
    ValueError
        If the value is a nested block.
    """
    if not isinstance(value, str):
        raise ValueError('expected an inline expression')
    return value


def structural(
    name: str,
    cfg: _Fields,
    types: dict[str, _Structure],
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

    error = 'expected a known structure and claim'
    require(cfg.keys() == {'structure', 'claim'}, error)
    key = scalar(cfg['structure'])
    require(key in types, error)
    data = types[key]
    symbols = data.symbols
    parts = scalar(cfg['claim']).split('=')
    require(len(parts) == 2, 'expected equality between measures')
    lhs, rhs = (polynomial(s, symbols) for s in parts)
    claim = sp.expand(lhs - rhs)
    cases = []
    witness: dict[str, Any] | None = None
    bases = [k for k, children in data.constructors.items() if not children]
    for ctor, children in data.constructors.items():
        values = data.equations[ctor]
        # Bound work before composing nonlinear measures with the goal.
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
        substitutions = data.bindings[ctor]
        hypotheses = [claim.xreplace(binding) for binding in substitutions]
        remainder = residual
        if hypotheses and claim != 0:
            variables = (v for binding in substitutions for v in binding.values())
            _, remainder = sp.reduced(residual, hypotheses, *variables, domain=sp.QQ)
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
        if remainder == 0 or (children and witness):
            continue
        # Only a concrete constructor application may refute an open case.
        for leaf in bases if children else [ctor]:
            assignment = {
                binding[m]: value
                for binding in substitutions
                for m, value in data.equations[leaf].items()
            }
            if residual.xreplace(assignment) != 0:
                witness = dict(constructor=ctor)
                if children:
                    witness['children'] = [leaf] * len(children)
                witness.update(
                    actual=str(lhs.xreplace(values).xreplace(assignment)),
                    claimed=str(rhs.xreplace(values).xreplace(assignment)),
                )
                break
    result: dict[str, Any] = dict(
        name=name,
        method='structural induction',
        structure=key,
        statement=cfg['claim'],
        cases=cases,
        status='PROVED' if all(c['status'] == 'PROVED' for c in cases) else 'UNKNOWN',
    )
    if witness:
        result.update(status='REFUTED', counterexample=witness)
    return result


def structure(
    node: str | _Node,
) -> _Structure:
    """
    Read constructors and measures for a finite signature.

    Parameters
    ----------
    node : str or Node
        Structure declaration, which must be a nested block.

    Returns
    -------
    _Structure
        Original declarations and compiled measure equations.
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
        error = 'expected Constructor: [child, ...]'
        require(re.fullmatch(ID, k), error)
        text = scalar(raw)
        require(re.fullmatch(r'\[.*\]', text), error)
        args = text[1:-1].strip()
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
    symbols = {m: sp.Symbol(m) for m in measures}
    equations = {}
    bindings = {}
    for ctor, children in ctors.items():
        bindings[ctor] = [
            {symbol: sp.Symbol(f'{child}.{m}') for m, symbol in symbols.items()}
            for child in children
        ]
        env = {v.name: v for binding in bindings[ctor] for v in binding.values()}
        equations[ctor] = {
            symbols[m]: polynomial(rows[ctor], env) for m, rows in measures.items()
        }
    return _Structure(ctors, measures, symbols, equations, bindings)


# !SECTION
