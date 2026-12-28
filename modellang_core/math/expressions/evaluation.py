"""
:mod:`modellang_core.math.expressions.evaluation` module.

Evaluate expression trees using exact values or symbolic solver terms.
"""

from __future__ import annotations

import operator
from fractions import Fraction
from itertools import product
from types import ModuleType
from typing import Any

from ...kernel import require
from ...parsing import COMPARISONS, LOGICAL_PRECEDENCE
from .. import integers
from .parser import BUILTINS, NEW, TYPES
from .structures import NaturalFunction, Table, as_set, finite, table

# SECTION: CONSTANTS


NUMERIC_OPERATORS = {
    **COMPARISONS,
    '+': operator.add,
    '-': operator.sub,
    '*': operator.mul,
}
SET_OPERATORS = {
    '∪': operator.or_,
    '∩': operator.and_,
    '∖': operator.sub,
    '⊆': operator.le,
    '⊂': operator.lt,
}
LIMIT = 10000


# !SECTION


# SECTION: FUNCTIONS


def builtin(
    name: str,
    args: list[Any],
) -> Any:
    """
    Evaluate a named mathematical operation.

    Parameters
    ----------
    name : str
        Identifier to look up or declare.
    args : sequence
        Operands in the order supplied by the caller.

    Returns
    -------
    object
        Exact value of the named operation.
    """
    require(
        len(args)
        == (
            2
            if name in ('compose', 'probability', 'complement', 'image', 'product')
            else 1
        ),
        f'wrong argument count for {name}',
    )
    a = args[0]
    if name in ('mean', 'population_variance'):
        require(
            isinstance(a, tuple) and a and all(isinstance(v, Fraction) for v in a),
            'expected a nonempty numeric tuple',
        )
        avg = sum(a) / len(a)
        return avg if name == 'mean' else sum((v - avg) ** 2 for v in a) / len(a)
    if name in NEW:
        require(isinstance(a, Table) and a.function, 'expected a finite function')
        if name == 'inverse':
            return table(
                a.codomain,
                a.domain,
                frozenset((y, x) for x, y in a.graph),
                True,
            )
        if name == 'compose':
            b = args[1]
            require(
                isinstance(b, Table) and b.function and b.codomain <= a.domain,
                'incompatible function domains',
            )
            f = dict(a.graph)
            return table(
                b.domain,
                a.codomain,
                frozenset((x, f[y]) for x, y in b.graph),
                True,
            )
        require(
            all(isinstance(p, Fraction) and p >= 0 for _, p in a.graph)
            and sum(p for _, p in a.graph) == 1,
            'probabilities must be nonnegative and sum to one',
        )
        if name == 'probability':
            event = as_set(args[1])
            require(event <= a.domain, 'event outside sample space')
            return sum((p for x, p in a.graph if x in event), Fraction(0))
        require(
            all(isinstance(x, Fraction) for x in a.domain),
            'expected numeric outcomes',
        )
        mu = sum(x * p for x, p in a.graph)
        return (
            mu if name == 'expectation' else sum(p * (x - mu) ** 2 for x, p in a.graph)
        )
    if name == 'abs':
        require(isinstance(a, Fraction), 'abs expects a constant number')
        return abs(a)
    if name == 'card':
        return Fraction(len(as_set(a)))
    if name == 'product':
        return binary('×', a, args[1])
    if name == 'complement':
        universe = as_set(args[1])
        require(as_set(a) <= universe, 'set outside complement universe')
        return universe - a
    require(isinstance(a, Table), f'{name} requires a function or relation')
    g = a.graph
    if name == 'domain':
        return a.domain
    if name == 'codomain':
        return a.codomain
    if name == 'graph':
        return g
    if name == 'range':
        return frozenset(y for x, y in g)
    if name == 'image':
        subset = as_set(args[1])
        require(subset <= a.domain, 'image input outside domain')
        return frozenset(y for x, y in g if x in subset)
    require(
        a.domain == a.codomain,
        'relation property requires the same carrier on both sides',
    )
    if name == 'reflexive':
        return all((x, x) in g for x in a.domain)
    if name == 'symmetric':
        return all((y, x) in g for x, y in g)
    if name == 'antisymmetric':
        return all(x == y or (y, x) not in g for x, y in g)
    successors: dict[Any, set[Any]] = {}
    for x, y in g:
        successors.setdefault(x, set()).add(y)
    return all(successors.get(y, set()) <= successors[x] for x, y in g)


def binary(
    op: str,
    a: Any,
    b: Any,
    z: ModuleType | None = None,
) -> Any:
    """
    Apply a binary operator to exact or symbolic operands.

    Parameters
    ----------
    op : str
        Operation or operator to apply.
    a : object
        Left operand or item under consideration.
    b : object
        Right operand in the operation.
    z : module, optional
        Solver bindings for symbolic operations.

    Returns
    -------
    object
        Combined value in the active arithmetic domain.
    """
    if op == '∣':
        return integers.compute('divides', [a, b], z)

    def number(
        x: object,
    ) -> bool:
        """
        Recognize a numeric value or arithmetic solver expression.

        Parameters
        ----------
        x : object
            Left operand or item under consideration.

        Returns
        -------
        bool
            Whether the operand represents a number.
        """
        return isinstance(x, Fraction) or z is not None and z.is_arith(x)

    def boolean(
        x: object,
    ) -> bool:
        """
        Recognize a truth value or Boolean solver expression.

        Parameters
        ----------
        x : object
            Left operand or item under consideration.

        Returns
        -------
        bool
            Whether the operand represents a truth value.
        """
        return isinstance(x, bool) or z is not None and z.is_bool(x)

    if op in LOGICAL_PRECEDENCE:
        require(boolean(a) and boolean(b), 'expected logical operands')
        if z is not None and (z.is_expr(a) or z.is_expr(b)):
            return {'∧': z.And, '∨': z.Or, '⇒': z.Implies, '⇔': operator.eq}[op](a, b)
        return {'∧': a and b, '∨': a or b, '⇒': not a or b, '⇔': a == b}[op]
    if op in ('∈', '∉'):
        if isinstance(b, str) and b in TYPES:
            require(number(a), 'numeric membership requires a number')
            if z is not None and z.is_expr(a):
                integral = True if a.is_int() else z.IsInt(a)
                if b == 'Rational':
                    if a.is_int():
                        ok = True
                    else:
                        d = z.FreshInt('denominator')
                        ok = z.Exists([d], z.And(d > 0, z.IsInt(a * d)))
                else:
                    ok = {
                        'Real': True,
                        'Natural': z.And(integral, a >= 0),
                        'Integer': integral,
                    }[b]
            else:
                ok = b in ('Rational', 'Real') or (
                    a.denominator == 1 and (b != 'Natural' or a >= 0)
                )
        else:
            as_set(b)
            if z is not None and z.is_expr(a):
                require(all(isinstance(x, Fraction) for x in b), 'expected numeric set')
                ok = z.Or(*[binary('=', a, x, z) for x in b])
            else:
                require(finite(a), 'expected finite member')
                ok = a in b
        return (
            ok
            if op == '∈'
            else (z.Not(ok) if z is not None and z.is_expr(ok) else not ok)
        )
    if op in ('⊆', '⊂') and isinstance(b, str) and b in TYPES:
        if isinstance(a, str) and a in TYPES:
            return SET_OPERATORS[op](TYPES.index(a), TYPES.index(b))
        return all(binary('∈', x, b) for x in as_set(a))
    if op == '×' or op in SET_OPERATORS:
        as_set(a)
        as_set(b)
        if op == '×':
            require(len(a) * len(b) <= LIMIT, 'Cartesian product too large')
            return frozenset(product(a, b))
        return SET_OPERATORS[op](a, b)
    numeric = number(a) and number(b)
    if op in ('=', '≠') and not numeric:
        require(
            (boolean(a) and boolean(b))
            or (finite(a) and finite(b))
            or (type(a) is type(b) and isinstance(a, (Table, str))),
            'incompatible equality',
        )
        return COMPARISONS[op](a, b)
    require(numeric, 'expected numbers')
    if op == '/':
        require(
            isinstance(b, Fraction) and b != 0,
            'divisor must be a nonzero constant',
        )
        if z is not None and z.is_expr(a):
            return a / z.RealVal(str(b))
        return a / b
    if op == '^':
        require(
            isinstance(b, Fraction) and b.denominator == 1 and 0 <= b <= 1000,
            'expected integer exponent 0..1000',
        )
        if b == 0:
            return Fraction(1)
        if isinstance(a, Fraction):
            require(
                max(a.numerator.bit_length(), a.denominator.bit_length()) * int(b)
                <= 12000,
                'power too large',
            )
        if z is not None and z.is_expr(a) and a.is_int():
            result = None
            base = a
            power = int(b)
            while power:
                if power % 2:
                    result = base if result is None else result * base
                base = base * base
                power //= 2
            return result
        return a ** int(b)
    if z is not None and (z.is_expr(a) or z.is_expr(b)):
        if isinstance(a, Fraction):
            a = z.IntVal(a.numerator) if a.denominator == 1 else z.RealVal(str(a))
        if isinstance(b, Fraction):
            b = z.IntVal(b.numerator) if b.denominator == 1 else z.RealVal(str(b))
    return NUMERIC_OPERATORS[op](a, b)


def evaluate(
    tree: tuple[Any, ...],
    values: dict[str, Any],
    env: dict[str, Any] | None = None,
    z: ModuleType | None = None,
) -> Any:
    """
    Evaluate an expression in its current variable environment.

    Parameters
    ----------
    tree : tuple
        Parsed expression with its operator and operands.
    values : dict
        Values assigned to mathematical names.
    env : dict, optional
        Current bindings for variables.
    z : module, optional
        Solver bindings for symbolic operations.

    Returns
    -------
    object
        Value of the expression in the given scope.

    Raises
    ------
    ValueError
        If the expression requires an unsupported symbolic operation.
    """
    env = {} if env is None else env
    op, *args = tree

    def ev(
        t: tuple[Any, ...],
    ) -> Any:
        """
        Evaluate a subtree in the current environment.

        Parameters
        ----------
        t : object
            Term or expression subtree being processed.

        Returns
        -------
        object
            Value computed for this subtree.
        """
        return evaluate(t, values, env, z)

    if op == 'symbol':
        raise ValueError(
            'free algebra symbols are only supported in algebra operations',
        )
    if op == 'literal':
        return Fraction(args[0])
    if op in ('type', 'bool'):
        return args[0]
    if op == 'var':
        return env[args[0]]
    if op == 'name':
        return values[args[0]]
    if op in ('set', 'tuple'):
        items = tuple(map(ev, args))
        require(all(map(finite, items)), 'expected finite numbers, sets or tuples')
        return frozenset(items) if op == 'set' else items
    if op == 'call':
        if args[0] in integers.NAMES:
            return integers.compute(args[0], list(map(ev, args[1:])), z)
        require(args[0] in BUILTINS | NEW, 'use symbolic operations under algebra')
        return builtin(args[0], list(map(ev, args[1:])))
    if op == 'apply':
        obj = values[args[0]]
        if isinstance(obj, NaturalFunction):
            require(len(args) == 2, 'expected one natural argument')
            return evaluate(obj.body, values, {obj.parameter: ev(args[1])}, z)
        require(isinstance(obj, Table), 'expected function or relation')
        return obj.lookup(tuple(map(ev, args[1:])))
    if op in ('sign-', 'sign+', '¬'):
        v = ev(args[0])
        if op == '¬':
            if z and z.is_bool(v):
                return z.Not(v)
            require(isinstance(v, bool), 'expected a truth value')
            return not v
        require(isinstance(v, Fraction) or z and z.is_arith(v), 'expected a number')
        return -v if op == 'sign-' else v
    if op in ('∀', '∃'):
        v, domain, body = args
        domain = ev(domain)
        if isinstance(domain, frozenset):
            results = [evaluate(body, values, env | {v: item}, z) for item in domain]
            require(
                all(isinstance(r, bool) or z and z.is_bool(r) for r in results),
                'quantified body must be a formula',
            )
            if z is not None and any(z.is_bool(r) for r in results):
                return (z.And if op == '∀' else z.Or)(*results)
            return (all if op == '∀' else any)(results)
        if z is None or domain not in TYPES:
            raise ValueError('expected a numeric type or finite domain')
        x = z.Real(v) if domain == 'Real' else z.Int(v)
        binders = [x]
        guard = True
        value = x
        if domain == 'Natural':
            guard = x >= 0
        if domain == 'Rational':
            d = z.Int(v + ':denominator')
            binders.append(d)
            value = z.ToReal(x) / z.ToReal(d)
            guard = d > 0
        result = evaluate(body, values, env | {v: value}, z)
        require(
            isinstance(result, bool) or z.is_bool(result),
            'quantified body must be a formula',
        )
        return (
            z.ForAll(binders, z.Implies(guard, result))
            if op == '∀'
            else z.Exists(binders, z.And(guard, result))
        )
    return binary(op, ev(args[0]), ev(args[1]), z)


# !SECTION
