"""
:mod:`modellang_core.parsing` module.

Scan expressions and apply precedence rules shared by MODEL and Lean.
"""

import operator
from abc import ABC, abstractmethod
from collections.abc import Mapping
from re import Pattern
from typing import Any, Self

# SECTION: CONSTANTS

COMPARISONS = {
    '=': operator.eq,
    '≠': operator.ne,
    '<': operator.lt,
    '>': operator.gt,
    '≤': operator.le,
    '≥': operator.ge,
}
CONNECTIVES = {
    'not': '¬',
    'and': '∧',
    'or': '∨',
    'implies': '⇒',
    '=>': '⇒',
    '->': '⇒',
    'iff': '⇔',
    '<=>': '⇔',
    '<->': '⇔',
}
MODAL_ALIASES = {
    **CONNECTIVES,
    'necessarily': '□',
    'possibly': '◇',
    'impossibly': 'impossible',
    'contingently': 'contingent',
    'actually': '@',
    '[]': '□',
    '<>': '◇',
    '!': '¬',
    '&': '∧',
    '|': '∨',
    'subset_of': '⊆',
}
MODAL_PREFIX = {'□', '◇', 'impossible', 'contingent', '@', '¬'}
LOGICAL_ALIASES = {
    **CONNECTIVES,
    'forall': '∀',
    'exists': '∃',
    '→': '⇒',
    'equivalent': '⇔',
    '≡': '⇔',
    '↔': '⇔',
    '!=': '≠',
}
LOGICAL_PRECEDENCE = {'⇔': 1, '⇒': 2, '∨': 3, '∧': 4}

# !SECTION


# SECTION: CLASSES


class ExpressionParser[T](ABC):
    """Parse infix expressions with grammar-specific operands and results."""

    pattern: Pattern[str]
    invalid_token: str
    trailing_token = 'unexpected token {token}'
    operand = 'term'
    missing_token: str | None = None
    token_aliases: Mapping[str, str] = {}
    operators: Mapping[str, str] = {}
    precedence: Mapping[str, int] = LOGICAL_PRECEDENCE
    right_associative = frozenset({'⇒'})

    # SECTION: Magic Methods (Object Lifecycle)

    def __init__(
        self: Self,
        text: str,
    ) -> None:
        """
        Scan the entire input before resolving any names.

        Parameters
        ----------
        text : str
            Expression in the selected grammar.

        Raises
        ------
        ValueError
            If the scanner cannot consume the next non-space character.
        """
        self.text = text
        self.tokens: list[str] = []
        self.pos = 0
        start = 0
        while start < len(text):
            if text[start].isspace():
                start += 1
                continue
            match = self.pattern.match(text, start)
            if not match or match.end() == start:
                raise ValueError(
                    self.invalid_token.format(rest=text[start:], text=text),
                )
            token = match[0]
            self.tokens.append(self.token_aliases.get(token, token))
            start = match.end()

    # !SECTION

    # SECTION: Instance Methods

    def expr(
        self: Self,
        minimum: int = 1,
    ) -> T:
        """
        Parse operators at or above the requested precedence.

        Parameters
        ----------
        minimum : int, optional
            Lowest precedence allowed in this subexpression.

        Returns
        -------
        T
            Expression grouped according to operator associativity.
        """
        left = self.primary()
        while token := self.peek():
            op = self.operators.get(token, token)
            level = self.precedence.get(op)
            if level is None or level < minimum:
                break
            self.take()
            right = self.expr(
                level if op in self.right_associative else level + 1,
            )
            left = self.combine(op, left, right)
        return left

    def parse(self: Self) -> T:
        """
        Parse a complete expression.

        Returns
        -------
        T
            Complete expression in the target representation.

        Raises
        ------
        ValueError
            If a token remains after the expression.
        """
        result = self.expr()
        if token := self.peek():
            raise ValueError(
                self.trailing_token.format(token=token, text=self.text),
            )
        return result

    def peek(
        self: Self,
        offset: int = 0,
    ) -> str:
        """
        Inspect a token without advancing.

        Parameters
        ----------
        offset : int, optional
            Distance from the current token.

        Returns
        -------
        str
            Token spelling, or an empty string outside the input.
        """
        index = self.pos + offset
        return self.tokens[index] if 0 <= index < len(self.tokens) else ''

    def take(
        self: Self,
        expected: str | None = None,
    ) -> str:
        """
        Consume a token only if it matches the requested spelling.

        Parameters
        ----------
        expected : str, optional
            Required token spelling.

        Returns
        -------
        str
            Consumed token.

        Raises
        ------
        ValueError
            If the token is missing or unexpected.
        """
        token = self.peek()
        if not token and self.missing_token:
            raise ValueError(self.missing_token.format(text=self.text))
        if not token or (expected and token != expected):
            raise ValueError(
                f'expected {expected or self.operand}, found {token or 'end'}',
            )
        self.pos += 1
        return token

    # !SECTION

    # SECTION: Abstract Instance Methods

    @abstractmethod
    def combine(
        self: Self,
        op: str,
        left: T,
        right: T,
    ) -> T:
        """
        Construct the grammar's representation of a binary expression.

        Parameters
        ----------
        op : str
            Canonical operator.
        left, right : T
            Operands in source order.
        """

    @abstractmethod
    def primary(self: Self) -> T:
        """Read one operand, including any prefix operators or grouping."""

    # !SECTION


class TreeParser(ExpressionParser[tuple[Any, ...]]):
    """Build MODEL expression trees with the operator in the first slot."""

    def combine(
        self: Self,
        op: str,
        left: tuple[Any, ...],
        right: tuple[Any, ...],
    ) -> tuple[Any, ...]:
        """
        Join two expression trees.

        Parameters
        ----------
        op : str
            Canonical operator.
        left, right : tuple
            Operand trees.

        Returns
        -------
        tuple
            Binary operator and its two operands.
        """
        return op, left, right

    def primary(self: Self) -> tuple[Any, ...]:
        """
        Read one token as an operand tree.

        Returns
        -------
        tuple
            A leaf containing the consumed token.
        """
        return (self.take(),)


# !SECTION
