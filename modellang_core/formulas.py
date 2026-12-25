"""
:mod:`modellang_core.formulas` module.

Parse closed, first-order formulas into JSON-serializable, resolved trees.
"""

from __future__ import annotations

import re
from typing import TYPE_CHECKING, Any, Self

from .logic import ID
from .syntax import REF, Node

if TYPE_CHECKING:
    from .modules import Module, Signature

# SECTION: CONSTANTS


SECTIONS = {'axioms', 'definitions', 'lemmas', 'theorems'}
TOKEN = re.compile(rf'<=>|<->|=>|->|!=|[≡∀∃¬∧∨⇒⇔↔→≠=(),.]|\?{ID}|{REF}|0|[1-9][0-9]*')
ALIASES = {
    'forall': '∀',
    'exists': '∃',
    'not': '¬',
    'and': '∧',
    'or': '∨',
    'implies': '⇒',
    '=>': '⇒',
    '->': '⇒',
    '→': '⇒',
    'iff': '⇔',
    'equivalent': '⇔',
    '≡': '⇔',
    '<=>': '⇔',
    '<->': '⇔',
    '↔': '⇔',
    '!=': '≠',
}
PREC = {'⇔': 1, '⇒': 2, '∨': 3, '∧': 4}


# !SECTION


# SECTION: CLASSES


class Parser:
    """Parse first-order formulas against a module's typed vocabulary."""

    def __init__(
        self: Self,
        text: str,
        module: Module,
        signatures: dict[str, Signature],
    ) -> None:
        """
        Tokenize the formula and initialize its binding environment.

        Parameters
        ----------
        text : str
            Source text to interpret.
        module : Module
            Module whose declarations are in scope.
        signatures : dict
            Predicate declarations available to the parser.

        Raises
        ------
        ValueError
            If the text contains an unexpected token.
        """
        self.module = module
        self.signatures = signatures
        self.tokens = []
        self.bound = set()
        i = 0
        while i < len(text):
            if text[i].isspace():
                i += 1
                continue
            m = TOKEN.match(text, i)
            if not m:
                raise ValueError(f'unexpected text {text[i:]!r}')
            self.tokens.append(m[0])
            i = m.end()
        self.pos = 0

    def peek(self: Self) -> str:
        """
        Inspect the next token without consuming it.

        Returns
        -------
        str or None
            Current token, or None at the end.
        """
        return self.tokens[self.pos] if self.pos < len(self.tokens) else ''

    def take(
        self: Self,
        expected: str | None = None,
    ) -> str:
        """
        Consume a token and check the expected spelling.

        Parameters
        ----------
        expected : str, optional
            Expected token spelling.

        Returns
        -------
        str
            Consumed token.

        Raises
        ------
        ValueError
            If the expected token is absent.
        """
        t = self.peek()
        if not t or (expected and t != expected):
            raise ValueError(f'expected {expected or 'expression'}, found {t or 'end'}')
        self.pos += 1
        return t

    def term(
        self: Self,
        token: str,
    ) -> tuple[str, str]:
        """
        Resolve a term and its type.

        Parameters
        ----------
        token : str
            Source token to interpret.

        Returns
        -------
        tuple
            Resolved term and its type.

        Raises
        ------
        ValueError
            If a variable is free or the token has no valid type.
        """
        if token.startswith('?'):
            if token not in self.bound:
                raise ValueError(f'free variable {token}')
            return token, 'individual'
        if token.isdecimal():
            return token, 'number'
        if token in ('true', 'false'):
            return token, 'Boolean'
        return self.module.resolve(token, 'individual'), 'individual'

    def predicate(
        self: Self,
        name: str,
        args: list[str],
    ) -> tuple[Any, ...]:
        """
        Check argument types and construct a predicate application.

        Parameters
        ----------
        name : str
            Identifier to look up or declare.
        args : sequence
            Operands in the order supplied by the caller.

        Returns
        -------
        tuple
            Typed atom with checked arguments.

        Raises
        ------
        ValueError
            If the arguments violate the predicate signature.
        """
        x, kind = self.term(args[0])
        if kind != 'individual':
            raise ValueError('expected individual subject')
        if len(args) == 1:
            return ('atom', 'isa', x, self.module.resolve(name, 'class'))
        p = self.module.resolve(name, 'predicate')
        y, kind = self.term(args[1])
        target = self.signatures[p].range
        expected = (
            'Boolean'
            if target == 'Boolean'
            else 'number'
            if target in ('Natural', 'PositiveInteger')
            else 'individual'
        )
        if kind != expected or (target == 'PositiveInteger' and y == '0'):
            raise ValueError(f'expected {target}, found {y}')
        return ('atom', p, x, y)

    def primary(self: Self) -> tuple[Any, ...]:
        """
        Parse an atomic formula, binder or parenthesized expression.

        Returns
        -------
        tuple
            Expression tree for one operand.

        Raises
        ------
        ValueError
            If a binder or operand is invalid.
        """
        t = self.take()
        op = ALIASES.get(t, t)
        if t == '(':
            a = self.expr()
            self.take(')')
            return a
        if op == '¬':
            return ('¬', self.primary())
        if op in ('∀', '∃'):
            names = []
            while True:
                v = self.take()
                if not v.startswith('?') or v in self.bound:
                    raise ValueError(f'expected fresh bound variable, found {v}')
                self.bound.add(v)
                names.append(v)
                if self.peek() != ',':
                    break
                self.take()
            self.take('.')
            body = self.expr()
            self.bound.difference_update(names)
            return (op, tuple(names), body)
        if self.peek() == '(':
            self.take()
            args = [self.take()]
            if self.peek() == ',':
                self.take()
                args.append(self.take())
            self.take(')')
            return self.predicate(t, args)
        p = self.take()
        if p in ('=', '≠', '!='):
            x, left_sort = self.term(t)
            y, right_sort = self.term(self.take())
            if left_sort != right_sort:
                raise ValueError('equality requires matching sorts')
            return ('=' if p == '=' else '≠', x, y)
        if p == 'is_a':
            return self.predicate(self.take(), [t])
        if p == 'has_a':
            p = self.take()
        return self.predicate(p, [t, self.take()])

    def expr(
        self: Self,
        minimum: int = 1,
    ) -> tuple[Any, ...]:
        """
        Parse a formula subject to a minimum operator precedence.

        Parameters
        ----------
        minimum : int, optional
            Lowest operator precedence accepted here.

        Returns
        -------
        tuple
            Tree with precedence and associativity applied.
        """
        a = self.primary()
        while True:
            op = ALIASES.get(self.peek(), self.peek())
            prec = PREC.get(op, 0)
            if prec < minimum:
                return a
            self.take()
            a = (op, a, self.expr(prec if op == '⇒' else prec + 1))

    def parse(self: Self) -> tuple[Any, ...]:
        """
        Parse a complete formula and reject trailing tokens.

        Returns
        -------
        tuple
            Resolved tree for the complete formula.

        Raises
        ------
        ValueError
            If tokens remain after the formula.
        """
        result = self.expr()
        if self.peek():
            raise ValueError(f'unexpected token {self.peek()}')
        return result


# !SECTION


# SECTION: FUNCTIONS


def prepare(
    module: Module,
    blocks: dict[str, Node],
) -> None:
    """
    Register class definitions in order so each sees only earlier definitions.

    Parameters
    ----------
    module : Module
        Module whose declarations are in scope.
    blocks : dict
        Source sections indexed by header.

    Raises
    ------
    ValueError
        If a class definition is invalid or refers to a later definition.
    """
    module.formulas = []
    if 'definitions' not in blocks:
        return
    for key, value, node in blocks['definitions'].mapping():
        match = re.fullmatch(rf'({ID})\((\?{ID})\)', key)
        node.check(match and value, 'expected NewClass(?x): formula')
        name, var = match.groups()
        node.check(
            name not in module.symbols,
            'definition must introduce a fresh class',
        )
        parser = Parser(
            value,
            module,
            module.signatures
            | {
                k: v
                for dep in module.imports.values()
                for k, v in dep.signatures.items()
            },
        )
        parser.bound.add(var)
        try:
            body = parser.parse()
        except ValueError as e:
            raise ValueError(f'line {node.line}: {e}') from None
        module.declare(name, 'class')
        full = module.namespace + '.' + name
        module.formulas.append(
            (
                'definition',
                full,
                ('∀', (var,), ('⇔', ('atom', 'isa', var, full), body)),
            ),
        )


def collect(
    module: Module,
    blocks: dict[str, Node],
) -> None:
    """
    Collect and type-check named formulas in a module.

    Parameters
    ----------
    module : Module
        Module whose declarations are in scope.
    blocks : dict
        Source sections indexed by header.

    Raises
    ------
    ValueError
        If a formula fails parsing or type checking.
    """
    prepare(module, blocks)
    signatures = {
        k: v for dep in module.imports.values() for k, v in dep.signatures.items()
    }
    signatures.update(module.signatures)
    labels = {r.name for r in module.program[2]} | {
        r.name for k, r in module.program[3] if k == 'theorem'
    }
    for section in ('axioms', 'lemmas', 'theorems'):
        if section not in blocks:
            continue
        for key, value, node in blocks[section].mapping():
            node.check(
                re.fullmatch(ID, key) and key not in labels,
                'invalid or duplicate formula label',
            )
            labels.add(key)
            node.check(value, 'expected a single-line closed formula')
            try:
                try:
                    expr = Parser(value, module, signatures).parse()
                except ValueError:
                    if module.minor < 5:
                        raise
                    from .mathematics import Expression

                    expr = ('math', Expression(value, module).parse())
            except ValueError as e:
                raise ValueError(f'line {node.line}: {e}') from None
            module.formulas.append((section[:-1], module.namespace + '.' + key, expr))


# !SECTION
