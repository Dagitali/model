"""
:mod:`modellang_core.math.algebra` module.

Compute exact algebraic results from MODEL expressions.

Notes
-----
The evaluator accepts a restricted expression tree and never executes source
text.
"""

from __future__ import annotations

import re
from fractions import Fraction
from types import ModuleType
from typing import TYPE_CHECKING, Any

from ..kernel import require
from ..language.source import Node
from ..lexical import ID
from ..parsing import COMPARISONS
from .expressions.parser import BUILTINS, DOMAINS, OPS, TYPES, Expression

if TYPE_CHECKING:
    import sympy as sp

    from ..language.resolution import Module

# SECTION: CONSTANTS


OPERATIONS = {'expand', 'factor', 'simplify', 'solve'}


# !SECTION


# SECTION: FUNCTIONS


def polynomial(
    tree: tuple[Any, ...],
    module: Module,
    sp: ModuleType,
) -> sp.Expr:
    """
    Convert a restricted expression tree to a SymPy polynomial.

    Parameters
    ----------
    tree : tuple
        Parsed expression with its operator and operands.
    module : Module
        Module whose declarations are in scope.
    sp : module
        Symbolic mathematics library.

    Returns
    -------
    sympy.Expr
        Exact symbolic expression.
    """
    op, *args = tree
    if op == 'symbol':
        return module.symbolic[args[0]]
    if op == 'literal':
        q = Fraction(args[0])
        return sp.Rational(q.numerator, q.denominator)
    if op == 'name':
        q = module.values[args[0]]
        require(
            isinstance(q, Fraction),
            'only numeric constants may enter a polynomial',
        )
        return sp.Rational(q.numerator, q.denominator)
    require(
        op in {'+', '-', '*', '/', '^', 'sign-', 'sign+'},
        'expected a polynomial expression',
    )
    a = polynomial(args[0], module, sp)
    if op == 'sign-':
        return -a
    if op == 'sign+':
        return a
    b = polynomial(args[1], module, sp)
    if op == '/':
        require(
            b.is_Rational and b != 0,
            'polynomial division requires a nonzero constant',
        )
        return a / b
    if op == '^':
        require(
            b.is_Integer and 0 <= b <= 100,
            'exponent must be an integer from 0 to 100',
        )
        return a**b
    if op == '+':
        return a + b
    if op == '-':
        return a - b
    return a * b


def solve(
    tree: tuple[Any, ...],
    variable: tuple[Any, ...],
    module: Module,
    sp: ModuleType,
) -> sp.Set:
    """
    Intersect the solution set with the variable's declared domain.

    Parameters
    ----------
    tree : tuple
        Parsed expression with its operator and operands.
    variable : str
        Unknown to solve for.
    module : Module
        Module whose declarations are in scope.
    sp : module
        Symbolic mathematics library.

    Returns
    -------
    sympy.Expr
        Solutions restricted to the declared domain.

    Raises
    ------
    ValueError
        If the solver leaves a condition unresolved.
    """
    require(
        tree[0] in COMPARISONS and variable[0] == 'symbol',
        'use solve(comparison, symbol)',
    )
    op, left, right = tree
    x = module.symbolic[variable[1]]
    expr = polynomial(left, module, sp) - polynomial(right, module, sp)
    require(expr.free_symbols <= {x}, 'solve requires a univariate problem')
    domain = {
        'Natural': sp.S.Naturals0,
        'Integer': sp.S.Integers,
        'Real': sp.S.Reals,
        'Rational': sp.S.Rationals,
    }[module.symbol_types[variable[1]]]
    if op in ('=', '≠'):
        roots = sp.solveset(expr, x, domain=sp.S.Reals)
        result = roots if op == '=' else sp.Complement(sp.S.Reals, roots)
    else:
        condition = {'<': sp.Lt, '≤': sp.Le, '>': sp.Gt, '≥': sp.Ge}[op](expr, 0)
        if condition == sp.true or condition == sp.false:
            result = sp.S.Reals if condition == sp.true else sp.S.EmptySet
        else:
            result = sp.solve_univariate_inequality(condition, x, relational=False)
    if result.has(sp.ConditionSet):
        raise ValueError('solver returned an unresolved condition')
    return sp.Intersection(result, domain)


def setup(
    module: Module,
    blocks: dict[str, Node],
) -> None:
    """
    Register symbolic variables and algebraic operations.

    Parameters
    ----------
    module : Module
        Module whose declarations are in scope.
    blocks : dict
        Source sections indexed by header.

    Raises
    ------
    ValueError
        If the algebra backend or a declaration is invalid.
    """
    if not {'symbols', 'algebra'} & blocks.keys():
        return
    try:
        import sympy as sp
    except ImportError:
        raise ValueError(
            'symbolic algebra requires sympy. Install requirements.txt',
        ) from None
    module.symbolic = {}
    module.symbol_types = {}
    if 'symbols' in blocks:
        for name, kind, node in blocks['symbols'].mapping():
            kind = DOMAINS.get(kind, kind)
            node.check(kind in TYPES, 'expected Natural, Integer, Rational or Real')
            node.check(
                name not in module.symbols
                and name not in BUILTINS | OPERATIONS | set(TYPES) | set(OPS),
                'reserved or duplicate symbol',
            )
            module.declare(name, 'symbol')
            module.symbol_types[name] = kind
            module.symbolic[name] = sp.Symbol(name, real=True)
    if 'algebra' not in blocks:
        return
    for label, text, node in blocks['algebra'].mapping():
        node.check(re.fullmatch(ID, label) and text, 'expected named algebra operation')
        try:
            tree = Expression(text, module).parse()
            require(
                tree[0] == 'call' and tree[1] in OPERATIONS,
                'expected expand, simplify, factor or solve',
            )
            op = tree[1]
            require(
                len(tree) == (4 if op == 'solve' else 3),
                f'wrong argument count for {op}',
            )
            if op == 'solve':
                value = solve(tree[2], tree[3], module, sp)
            else:
                expression = polynomial(tree[2], module, sp)
                value = {
                    'expand': sp.expand,
                    'simplify': sp.simplify,
                    'factor': sp.factor,
                }[op](expression)
                require(
                    sp.expand(expression - value) == 0,
                    'algebra verification failed',
                )
            answer = str(value).replace('**', '^')
            module.display.append((label, answer))
            module.math_ir[module.namespace + '.' + label + '()'] = {
                'operation': text,
                'result': answer,
            }
        except (ValueError, NotImplementedError, ArithmeticError) as e:
            raise ValueError(f'line {node.line} ({label}): {e}') from None


# !SECTION
