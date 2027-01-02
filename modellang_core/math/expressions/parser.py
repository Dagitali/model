"""
:mod:`modellang_core.math.expressions.parser` module.

Parse mathematical expressions and check natural-function call syntax.
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from typing import TYPE_CHECKING, Any, Self

from ...kernel import require
from ...lexical import ID, NATURAL, VARIABLE
from ...parsing import LOGICAL_ALIASES, LOGICAL_PRECEDENCE, TreeParser
from .. import integers

if TYPE_CHECKING:
    from ...language.records import Module

# SECTION: CONSTANTS


SECTIONS = {'numbers', 'sets', 'tuples', 'functions', 'binary_relations', 'evaluate'}
DOMAINS = {'ℕ': 'Natural', 'ℤ': 'Integer', 'ℚ': 'Rational', 'ℝ': 'Real'}
TYPES = tuple(DOMAINS.values())
OPS = {
    **LOGICAL_ALIASES,
    'element_of': '∈',
    'subset_of': '⊆',
    'intersection': '∩',
    'divides': '∣',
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
    **LOGICAL_PRECEDENCE,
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
    r'<=>|<->|=>|->|!=|<=|>=|\*\*|[∣≡∀∃¬∧∨⇒⇔↔→≠=(),.:{}ℕℤℚℝ∅∈∉⊂⊆∪∩∖×≤≥<>+*/^−÷-]|'
    rf'{VARIABLE}|{ID}|{NATURAL}(?:\.[0-9]+)?',
)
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


# SECTION: CLASSES


class Expression(TreeParser):
    """Parse mathematical expressions with precedence and scoped names."""

    pattern = TOKEN
    invalid_token = 'invalid mathematical expression at {rest!r}'
    operators = OPS
    precedence = LEVEL
    right_associative = frozenset({'^', '⇒'})

    pop = TreeParser.take

    # SECTION: Magic Methods (Object Lifecycle)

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
        super().__init__(text)

    # !SECTION

    # SECTION: Instance Methods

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
                self.take()
                args.append(self.expr())
        self.take(end)
        return args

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
        result = super().parse()
        if getattr(self.module, 'nat_functions', None):
            validate_calls(result, self.module.nat_functions, set())
        return result

    def primary(self: Self) -> tuple[Any, ...]:
        """
        Parse a literal, reference, call, or binding expression.

        Returns
        -------
        tuple
            Expression tree for one operand.

        Raises
        ------
        ValueError
            If an operand or bound variable is invalid.
        """
        t = self.take()
        op = OPS.get(t, t)
        if op in ('∀', '∃'):
            v = self.take()
            if not v.startswith('?') or v in self.bound:
                raise ValueError('expected a fresh quantified variable')
            if self.take() not in (':', '∈', 'in', 'element_of'):
                raise ValueError('specify a numeric type or finite domain')
            domain = self.primary()
            self.take('.')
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
            and re.fullmatch(ID, self.peek(1))
        ):
            self.take()
            t += '.' + self.take()
        if self.peek() == '(':
            self.take()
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

    # !SECTION


# !SECTION


# SECTION: FUNCTIONS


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
    names : set of str
        Names available for lookup.
    bound : set of str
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
        return isinstance(args[0], str) and args[0].isdigit()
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
    names : set of str
        Names available for lookup.
    bound : set of str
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
