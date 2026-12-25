"""
:mod:`modellang_core.mathematics` module.

Mathematical expression grammar and finite structures for MODEL.
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from dataclasses import dataclass
from fractions import Fraction
from itertools import product
from types import ModuleType
from typing import TYPE_CHECKING, Any, Self

from . import integers
from .formulas import ALIASES, PREC
from .kernel import require
from .logic import ID
from .syntax import Node

if TYPE_CHECKING:
    from .modules import Module

# SECTION: CONSTANTS (1 of 2)


SECTIONS = {'numbers', 'sets', 'tuples', 'functions', 'binary_relations', 'evaluate'}
DOMAINS = {'ℕ': 'Natural', 'ℤ': 'Integer', 'ℚ': 'Rational', 'ℝ': 'Real'}
TYPES = tuple(DOMAINS.values())
OPS = {
    **ALIASES,
    'element_of': '∈',
    'subset_of': '⊆',
    'intersection': '∩',
    'divides': '∣',
    'equivalent': '⇔',
    '<=': '≤',
    '>=': '≥',
    'in': '∈',
    'subset': '⊆',
    'union': '∪',
    'intersect': '∩',
    '**': '^',
    '−': '-',
    '÷': '/',
}
LEVEL = {
    **PREC,
    **dict.fromkeys(('∣', '=', '≠', '∈', '∉', '⊂', '⊆', '<', '≤', '>', '≥'), 5),
    '∪': 6,
    '∖': 6,
    '∩': 7,
    '×': 8,
    '+': 9,
    '-': 9,
    '*': 10,
    '/': 10,
    '^': 12,
}
TOKEN = re.compile(
    rf'<=>|<->|=>|->|!=|<=|>=|\*\*|[∣≡∀∃¬∧∨⇒⇔↔→≠=(),.:{{}}ℕℤℚℝ∅∈∉⊂⊆∪∩∖×≤≥<>+*/^−÷-]|\?{ID}|{ID}|(?:0|[1-9][0-9]*)(?:\.[0-9]+)?',
)
LIMIT = 10000


# !SECTION


# SECTION: CLASSES


class Expression:
    """Parse mathematical expressions with precedence and scoped names."""

    def __init__(
        self: Self,
        text: str,
        module: Module,
        variables: Sequence[str] = (),
    ) -> None:
        """
        Tokenize a mathematical expression and record its scope.

        Parameters
        ----------
        text : str
            Source text to interpret.
        module : Module
            Module whose declarations are in scope.
        variables : sequence, optional
            Variables visible while parsing the expression.

        Raises
        ------
        ValueError
            If the text contains an invalid token.
        """
        self.module = module
        self.bound = set(variables)
        self.stream = []
        i = 0
        while i < len(text):
            if text[i].isspace():
                i += 1
                continue
            match = TOKEN.match(text, i)
            if not match:
                raise ValueError(f'invalid mathematical expression at {text[i:]!r}')
            self.stream.append(match[0])
            i = match.end()
        self.i = 0

    def peek(self: Self) -> str:
        """
        Inspect the current token without consuming it.

        Returns
        -------
        str or None
            Token under the cursor, or None at the end.
        """
        return self.stream[self.i] if self.i < len(self.stream) else ''

    def pop(
        self: Self,
        expected: str | None = None,
    ) -> str:
        """
        Consume one token and check its expected value.

        Parameters
        ----------
        expected : str, optional
            Expected token spelling.

        Returns
        -------
        str
            Token consumed by the parser.

        Raises
        ------
        ValueError
            If the expected operand or delimiter is absent.
        """
        t = self.peek()
        if not t or expected and expected != t:
            raise ValueError(f'expected {expected or 'term'}, found {t or 'end'}')
        self.i += 1
        return t

    def arguments(
        self: Self,
        end: str,
    ) -> list[tuple[Any, ...]]:
        """
        Parse a delimited list of arguments.

        Parameters
        ----------
        end : str
            Closing token for the argument list.

        Returns
        -------
        list
            Parsed arguments in input order.
        """
        args = []
        if self.peek() != end:
            args.append(self.expr())
            while self.peek() == ',':
                self.pop()
                args.append(self.expr())
        self.pop(end)
        return args

    def primary(self: Self) -> tuple[Any, ...]:
        """
        Parse a literal, reference, call or binding expression.

        Returns
        -------
        tuple
            Expression tree for one operand.

        Raises
        ------
        ValueError
            If an operand or bound variable is invalid.
        """
        t = self.pop()
        op = OPS.get(t, t)
        if op in ('∀', '∃'):
            v = self.pop()
            if not v.startswith('?') or v in self.bound:
                raise ValueError('expected a fresh quantified variable')
            if self.pop() not in (':', '∈', 'in', 'element_of'):
                raise ValueError('specify a numeric type or finite domain')
            domain = self.primary()
            self.pop('.')
            self.bound.add(v)
            body = self.expr()
            self.bound.remove(v)
            return (op, v, domain, body)
        if op == '¬':
            return (op, self.expr(5))
        if op in ('-', '+'):
            return ('sign' + op, self.expr(11))
        if t == '(':
            args = self.arguments(')')
            if not args:
                raise ValueError('empty parentheses')
            return args[0] if len(args) == 1 else ('tuple', *args)
        if t == '{':
            return ('set', *self.arguments('}'))
        if t == '∅':
            return ('set',)
        if t[0].isdigit():
            return ('literal', t)
        if t.startswith('?'):
            if t not in self.bound:
                raise ValueError(f'free variable {t}')
            return ('var', t)
        if t in DOMAINS or t in TYPES:
            return ('type', DOMAINS.get(t, t))
        if t in ('true', 'false'):
            return ('bool', t == 'true')
        if not re.fullmatch(ID, t):
            raise ValueError(f'unexpected token {t}')
        if (
            self.peek() == '.'
            and t in self.module.imports
            and self.i + 1 < len(self.stream)
            and re.fullmatch(ID, self.stream[self.i + 1])
        ):
            self.pop()
            t += '.' + self.pop()
        if self.peek() == '(':
            self.pop()
            args = self.arguments(')')
            if (
                t in BUILTINS
                or (self.module.minor >= 10 and t in NEW)
                or (
                    self.module.minor >= 6
                    and t in integers.NAMES | {'expand', 'simplify', 'solve', 'factor'}
                )
            ):
                return ('call', t, *args)
            return ('apply', self.module.resolve(t, 'math'), *args)
        if self.module.symbols.get(t) == 'symbol':
            return ('symbol', t)
        return ('name', self.module.resolve(t, 'math'))

    def expr(
        self: Self,
        minimum: int = 1,
    ) -> tuple[Any, ...]:
        """
        Parse operators at or above the minimum precedence.

        Parameters
        ----------
        minimum : int, optional
            Lowest operator precedence accepted here.

        Returns
        -------
        tuple
            Subtree with operator precedence applied.
        """
        a = self.primary()
        while True:
            op = OPS.get(self.peek(), self.peek())
            level = LEVEL.get(op, 0)
            if level < minimum:
                return a
            self.pop()
            a = (op, a, self.expr(level if op in ('^', '⇒') else level + 1))

    def parse(self: Self) -> tuple[Any, ...]:
        """
        Parse the complete expression and reject unused tokens.

        Returns
        -------
        tuple
            Complete mathematical expression tree.

        Raises
        ------
        ValueError
            If the expression leaves unconsumed tokens.
        """
        result = self.expr()
        if self.peek():
            raise ValueError(f'unexpected token {self.peek()}')
        if getattr(self.module, 'nat_functions', None):
            validate_calls(result, self.module.nat_functions, set())
        return result


# !SECTION


# SECTION: DATA CLASSES (1 of 2)


@dataclass(frozen=True)
class NaturalFunction:
    """
    Represent a natural-number function by its argument and expression.

    Attributes
    ----------
    parameter : str
        Name bound to the function argument.
    body : tuple
        Parsed expression evaluated for the supplied argument.
    """

    parameter: str
    body: tuple


# !SECTION


# SECTION: FUNCTIONS (1 of 3)


def natural_term(
    tree: tuple[Any, ...],
    names: set[str],
    bound: set[str],
) -> bool:
    """
    Recognize natural-number terms with the permitted variables.

    Parameters
    ----------
    tree : tuple
        Parsed expression with its operator and operands.
    names : sequence
        Names available for lookup.
    bound : object
        Variables bound in the enclosing expression.

    Returns
    -------
    bool
        Whether the term uses only permitted natural operations.
    """
    op, *args = tree
    if op == 'var':
        return args[0] in bound
    if op == 'literal':
        return args[0].isdigit()
    if op == 'apply':
        return (
            args[0] in names and len(args) == 2 and natural_term(args[1], names, bound)
        )
    if op in ('+', '*'):
        return all(natural_term(x, names, bound) for x in args)
    if op == '^':
        return (
            natural_term(args[0], names, bound)
            and args[1][0] == 'literal'
            and args[1][1].isdigit()
            and int(args[1][1]) <= 1000
        )
    return False


def validate_calls(
    tree: tuple[Any, ...],
    names: set[str],
    bound: set[str],
) -> None:
    """
    Validate calls and their bound arguments.

    Parameters
    ----------
    tree : tuple
        Parsed expression with its operator and operands.
    names : sequence
        Names available for lookup.
    bound : object
        Variables bound in the enclosing expression.

    Raises
    ------
    ValueError
        If a natural function is called with invalid arguments.
    """
    op, *args = tree
    if op == 'name' and args[0] in names:
        raise ValueError('natural function requires an argument')
    if op == 'apply' and args[0] in names:
        require(
            natural_term(tree, names, bound),
            'expected one natural number expression',
        )
    if op in ('∀', '∃') and args[1] == ('type', 'Natural'):
        bound = bound | {args[0]}
    for child in args:
        if isinstance(child, tuple):
            validate_calls(child, names, bound)


# !SECTION


# SECTION: DATA CLASSES (2 of 2)


@dataclass(frozen=True)
class Table:
    """
    Represent a finite relation or function as ordered pairs.

    Attributes
    ----------
    domain : frozenset
        Permitted input values.
    codomain : frozenset
        Permitted output values.
    graph : frozenset
        Ordered pairs belonging to the relation.
    function : bool
        Whether the relation must define a total function.
    """

    domain: frozenset
    codomain: frozenset
    graph: frozenset
    function: bool


# !SECTION


# SECTION: FUNCTIONS (2 of 3)


def finite(
    value: object,
) -> bool:
    """
    Check whether a value belongs to the finite calculation domain.

    Parameters
    ----------
    value : object
        Value to check or convert.

    Returns
    -------
    bool
        Whether the value is a supported finite operand.
    """
    return isinstance(value, Fraction) or (
        isinstance(value, (tuple, frozenset)) and all(map(finite, value))
    )


def show(
    x: object,
) -> str:
    """
    Format a mathematical value deterministically.

    Parameters
    ----------
    x : object
        Left operand or item under consideration.

    Returns
    -------
    str
        Canonical text for a value.
    """
    if isinstance(x, frozenset):
        return '{' + ', '.join(show(v) for v in sorted(x, key=order)) + '}'
    if isinstance(x, tuple):
        return '(' + ', '.join(map(show, x)) + ')'
    if isinstance(x, Table):
        return show(x.graph)
    return str(x).lower() if isinstance(x, bool) else str(x)


def order(
    v: object,
) -> tuple[int, Any]:
    """
    Construct a stable sorting key for heterogeneous values.

    Parameters
    ----------
    v : object
        Current value to inspect.

    Returns
    -------
    tuple
        Type rank and comparable representation.
    """
    if isinstance(v, Fraction):
        return (0, v)
    if isinstance(v, tuple):
        return (1, tuple(map(order, v)))
    return (2, show(v))


def as_set(
    x: object,
) -> frozenset[Any]:
    """
    Require a finite set operand.

    Parameters
    ----------
    x : object
        Left operand or item under consideration.

    Returns
    -------
    frozenset
        Validated set operand.

    Raises
    ------
    ValueError
        If the operand is not a finite set.
    """
    require(isinstance(x, frozenset), 'expected a finite set')
    return x


def table(
    domain: frozenset[Any],
    codomain: frozenset[Any],
    graph: frozenset[Any],
    function: bool,
) -> Table:
    """
    Check a relation or function against its domain and codomain.

    Parameters
    ----------
    domain : set
        Allowed input elements.
    codomain : set
        Allowed output elements.
    graph : set
        Ordered pairs defining the relation.
    function : bool
        Whether to require exactly one output per input.

    Returns
    -------
    Table
        Checked relation or total function.
    """
    as_set(domain)
    as_set(codomain)
    as_set(graph)
    for pair in graph:
        require(isinstance(pair, tuple) and len(pair) == 2, 'expected ordered pairs')
        require(
            pair[0] in domain and pair[1] in codomain,
            f'{show(pair)} outside domain × codomain',
        )
    if function:
        require(len(dict(graph)) == len(graph), 'multiple outputs for one input')
        require(set(dict(graph)) == domain, 'missing function output')
    return Table(domain, codomain, graph, function)


# !SECTION


# SECTION: CONSTANTS (2 of 2)


PROPERTIES = {'reflexive', 'symmetric', 'antisymmetric', 'transitive'}
NEW = {
    'compose',
    'inverse',
    'probability',
    'expectation',
    'variance',
    'mean',
    'population_variance',
}
BUILTINS = PROPERTIES | {
    'domain',
    'range',
    'codomain',
    'graph',
    'card',
    'complement',
    'image',
    'product',
    'abs',
}


# !SECTION


# SECTION: FUNCTIONS (3 of 3)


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
    successors = {}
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

    def symbolic(
        x: object,
    ) -> bool:
        """
        Check whether the active solver recognizes the operand.

        Parameters
        ----------
        x : object
            Left operand or item under consideration.

        Returns
        -------
        bool
            Whether the operand is a solver expression.
        """
        return z is not None and z.is_expr(x)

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
        return isinstance(x, Fraction) or symbolic(x) and z.is_arith(x)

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
        return isinstance(x, bool) or symbolic(x) and z.is_bool(x)

    if op in PREC:
        require(boolean(a) and boolean(b), 'expected logical operands')
        if symbolic(a) or symbolic(b):
            return {'∧': z.And, '∨': z.Or, '⇒': z.Implies, '⇔': lambda x, y: x == y}[
                op
            ](a, b)
        return {'∧': a and b, '∨': a or b, '⇒': not a or b, '⇔': a == b}[op]
    if op in ('∈', '∉'):
        if isinstance(b, str) and b in TYPES:
            require(number(a), 'numeric membership requires a number')
            if symbolic(a):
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
            if symbolic(a):
                require(all(isinstance(x, Fraction) for x in b), 'expected numeric set')
                ok = z.Or(*[binary('=', a, x, z) for x in b])
            else:
                require(finite(a), 'expected finite member')
                ok = a in b
        return ok if op == '∈' else (z.Not(ok) if symbolic(ok) else not ok)
    if op in ('⊆', '⊂') and isinstance(b, str) and b in TYPES:
        if isinstance(a, str) and a in TYPES:
            return (
                TYPES.index(a) < TYPES.index(b)
                if op == '⊂'
                else TYPES.index(a) <= TYPES.index(b)
            )
        return all(binary('∈', x, b) for x in as_set(a))
    if op in ('∪', '∩', '∖', '⊆', '⊂', '×'):
        as_set(a)
        as_set(b)
        if op == '×':
            require(len(a) * len(b) <= LIMIT, 'Cartesian product too large')
            return frozenset(product(a, b))
        return {'∪': a | b, '∩': a & b, '∖': a - b, '⊆': a <= b, '⊂': a < b}[op]
    if op in ('=', '≠') and not (number(a) and number(b)):
        require(
            (boolean(a) and boolean(b))
            or (finite(a) and finite(b))
            or (type(a) is type(b) and isinstance(a, (Table, str))),
            'incompatible equality',
        )
        return a == b if op == '=' else a != b
    require(number(a) and number(b), 'expected numbers')
    if op == '/':
        require(
            isinstance(b, Fraction) and b != 0,
            'divisor must be a nonzero constant',
        )
        if symbolic(a):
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
        if symbolic(a) and a.is_int():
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
    if symbolic(a) or symbolic(b):
        if not symbolic(a):
            a = z.IntVal(a.numerator) if a.denominator == 1 else z.RealVal(str(a))
        if not symbolic(b):
            b = z.IntVal(b.numerator) if b.denominator == 1 else z.RealVal(str(b))
    import operator

    return {
        '+': operator.add,
        '-': operator.sub,
        '*': operator.mul,
        '<': operator.lt,
        '≤': operator.le,
        '>': operator.gt,
        '≥': operator.ge,
        '=': operator.eq,
        '≠': operator.ne,
    }[op](a, b)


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
        inputs = tuple(map(ev, args[1:]))
        require(all(map(finite, inputs)), 'table arguments must be finite')
        if obj.function:
            require(
                len(inputs) == 1 and inputs[0] in obj.domain,
                'function argument outside domain',
            )
            return dict(obj.graph)[inputs[0]]
        require(
            len(inputs) == 2 and inputs[0] in obj.domain and inputs[1] in obj.codomain,
            'invalid relation arguments',
        )
        return inputs in obj.graph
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
            if any(not isinstance(r, bool) for r in results):
                return (z.And if op == '∀' else z.Or)(*results)
            return (all if op == '∀' else any)(results)
        require(
            z is not None and domain in TYPES,
            'expected a numeric type or finite domain',
        )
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


def setup(
    module: Module,
    blocks: dict[str, Node],
) -> None:
    """
    Register named mathematical declarations and check their definitions.

    Parameters
    ----------
    module : Module
        Module whose declarations are in scope.
    blocks : dict
        Source sections indexed by header.

    Raises
    ------
    ValueError
        If a mathematical declaration fails validation.
    """
    module.values = {}
    module.display = []
    module.math_ir = {}
    for dep in module.imports.values():
        module.values.update(getattr(dep, 'values', {}))
    module.nat_functions = {
        k for k, v in module.values.items() if isinstance(v, NaturalFunction)
    }
    if 'natural_functions' in blocks:
        for key, text, node in blocks['natural_functions'].mapping():
            match = re.fullmatch(rf'({ID})\((\?{ID})\)', key)
            node.check(match and text, 'expected function(?n): expression')
            name, var = match.groups()
            node.check(
                name not in module.symbols
                and name not in BUILTINS | NEW | integers.NAMES
                and name not in TYPES
                and name not in OPS
                and name
                not in {'expand', 'simplify', 'solve', 'factor', 'true', 'false'},
                'duplicate or reserved function name',
            )
            body = Expression(text, module, [var]).parse()
            node.check(
                natural_term(body, set(), {var}),
                'expected polynomial in a natural variable',
            )
            full = module.namespace + '.' + name
            module.declare(name, 'math')
            module.nat_functions.add(full)
            module.values[full] = NaturalFunction(var, body)
            module.math_ir[full] = dict(
                section='natural_functions',
                parameter=var,
                body=body,
            )
    for section, block in blocks.items():
        if section not in SECTIONS:
            continue
        for key, text, node in block.mapping():
            if module.minor >= 21 and section == 'evaluate':
                from .fuzzy import relevant as fuzzy_expression
                from .probability import relevant

                if 'fuzzy' in blocks and fuzzy_expression(text):
                    node.check(
                        not relevant(text),
                        'membership and probability require separate expressions',
                    )
                    continue

                if relevant(text):
                    node.check(re.fullmatch(ID, key), 'invalid probability label')
                    continue
            node.check(
                re.fullmatch(ID, key)
                and key not in BUILTINS
                and (module.minor < 10 or key not in NEW)
                and key not in TYPES
                and key not in OPS,
                'invalid or reserved mathematical name',
            )
            full = module.namespace + '.' + key

            def read(
                s: str,
                variables: Sequence[str] = (),
            ) -> tuple[Any, ...]:
                """
                Parse an expression with the specified free variables.

                Parameters
                ----------
                s : str
                    Source text to interpret.
                variables : sequence, optional
                    Variables visible while parsing the expression.

                Returns
                -------
                tuple
                    Resolved tree for the supplied text.
                """
                return Expression(s, module, variables).parse()

            try:
                if section in ('functions', 'binary_relations'):
                    config = {k: v for k, v, _ in node.mapping()}
                    function = section == 'functions'
                    if not function and 'on' in config:
                        require(
                            'domain' not in config and 'codomain' not in config,
                            'choose on or domain and codomain',
                        )
                        config['domain'] = config['codomain'] = config.pop('on')
                    require(
                        set(config)
                        in (
                            {'domain', 'codomain', 'graph'},
                            {'domain', 'codomain', 'rule'},
                        ),
                        'expected domain, codomain and graph or rule',
                    )
                    dom = as_set(evaluate(read(config['domain']), module.values))
                    cod = as_set(evaluate(read(config['codomain']), module.values))
                    if 'rule' in config and not function:
                        match = re.fullmatch(
                            rf'\((\?{ID}),\s*(\?{ID})\)\s*(?:->|↦)\s*(.+)',
                            config['rule'],
                        )
                        require(
                            match and match[1] != match[2],
                            'expected (?x, ?y) ↦ condition',
                        )
                        expression = read(match[3], [match[1], match[2]])
                        pairs = []
                        for x, y in binary('×', dom, cod):
                            truth = evaluate(
                                expression,
                                module.values,
                                {match[1]: x, match[2]: y},
                            )
                            require(
                                isinstance(truth, bool),
                                'relation rule must be Boolean',
                            )
                            if truth:
                                pairs.append((x, y))
                        graph = frozenset(pairs)
                    elif 'rule' in config:
                        match = re.fullmatch(
                            rf'(\?{ID})\s*(?:->|↦)\s*(.+)',
                            config['rule'],
                        )
                        require(match, 'expected ?x ↦ expression')
                        expression = read(match[2], [match[1]])
                        pairs = []
                        for x in dom:
                            y = evaluate(expression, module.values, {match[1]: x})
                            require(finite(y), 'expected finite function value')
                            pairs.append((x, y))
                        graph = frozenset(pairs)
                    else:
                        graph = evaluate(read(config['graph']), module.values)
                    value = table(dom, cod, graph, function)
                else:
                    node.check(text, 'expected expression')
                    value = evaluate(read(text), module.values)
                    if section == 'evaluate':
                        module.display.append((key, show(value)))
                        continue
                    require(
                        isinstance(
                            value,
                            {'numbers': Fraction, 'sets': frozenset, 'tuples': tuple}[
                                section
                            ],
                        ),
                        f'incorrect value for {section}',
                    )
                require(key not in module.symbols, 'duplicate mathematical name')
                module.declare(key, 'math')
                module.values[full] = value
                item = {'section': section, 'value': show(value)}
                if isinstance(value, Table):
                    item.update(
                        domain=show(value.domain),
                        codomain=show(value.codomain),
                    )
                module.math_ir[full] = item
            except ValueError as e:
                raise ValueError(f'line {node.line} ({key}): {e}') from None


# !SECTION
