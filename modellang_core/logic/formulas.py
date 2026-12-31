"""
:mod:`modellang_core.logic.formulas` module.

Resolve propositional and first-order formulas into serializable trees.
"""

from __future__ import annotations

import re
from typing import TYPE_CHECKING, Any, Self

from ..language.source import Node
from ..lexical import ID, REF, SOURCE_TERM, VARIABLE
from ..parsing import LOGICAL_ALIASES, TreeParser

if TYPE_CHECKING:
    from ..language.resolution import Module, Signature

# SECTION: CONSTANTS


OPERATORS = {**LOGICAL_ALIASES, 'exists!': '∃!', 'xor': '⊕', 'XOR': '⊕'}
SECTIONS = {'predicates', 'propositions', 'axioms', 'definitions', 'lemmas', 'theorems'}
TOKEN = re.compile(rf'exists!|∃!|<=>|<->|=>|->|!=|[≡∀∃¬∧∨⊕⇒⇔↔→≠=(),.:∈]|{SOURCE_TERM}')


# !SECTION


# SECTION: CLASSES


class Parser(TreeParser):
    """Parse first-order formulas against a module's typed vocabulary."""

    pattern = TOKEN
    invalid_token = 'unexpected text {rest!r}'
    operand = 'expression'
    operators = OPERATORS
    precedence = {**TreeParser.precedence, '⊕': 4, '∧': 5}

    # SECTION: Magic Methods (Object Lifecycle)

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
        self.prefer_logic_error = False
        self.proposition_names: dict[str, str] = {}
        self.module = module
        self.signatures = signatures
        self.bound: set[str] = set()
        super().__init__(text)

    # !SECTION

    # SECTION: Static Methods

    @staticmethod
    def check_arity(
        name: str,
        args: list[str],
        expected: int,
    ) -> None:
        """
        Compare the supplied argument count with the signature.

        Parameters
        ----------
        name : str
            Predicate spelling at the call site.
        args : list of str
            Supplied argument tokens.
        expected : int
            Declared arity.

        Raises
        ------
        ValueError
            If the call has too few or too many arguments.
        """
        if len(args) != expected:
            noun = 'argument' if expected == 1 else 'arguments'
            raise ValueError(f'{name} expects {expected} {noun}, got {len(args)}')

    # !SECTION

    # SECTION: Instance Methods

    def checked_term(
        self: Self,
        token: str,
        target: str,
    ) -> str:
        """
        Resolve a term and check its sort and numeric bounds.

        Parameters
        ----------
        token : str
            Argument as written in the formula.
        target : str
            Scalar type or qualified class at this position.

        Returns
        -------
        str
            Qualified individual, bound variable, or literal.

        Raises
        ------
        ValueError
            If the term is undeclared, free, or incompatible with the type.
        """
        y, kind = self.term(token)
        expected = (
            'Boolean'
            if target == 'Boolean'
            else 'number'
            if target in ('Natural', 'PositiveInteger')
            else 'individual'
        )
        if kind != expected or (target == 'PositiveInteger' and not y.strip('0')):
            raise ValueError(f'expected {target}, found {y}')
        return y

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
        alias, dot, key = name.rpartition('.')
        owner = self.module.imports.get(alias) if dot else self.module
        kind = owner.symbols.get(key) if owner else None
        if owner and kind == 'formula predicate':
            qualified = self.module.resolve(name, kind)
            types = owner.predicate_types[qualified]
            self.check_arity(name, args, len(types))
            terms = []
            for index, (token, target) in enumerate(zip(args, types, strict=True), 1):
                try:
                    terms.append(self.checked_term(token, target))
                except ValueError as error:
                    raise ValueError(f'{name} argument {index}: {error}') from None
            return ('predicate', qualified, *terms)
        if kind == 'predicate':
            self.check_arity(name, args, 2)
        elif len(args) not in (1, 2):
            self.module.resolve(name, 'class')
            self.check_arity(name, args, 1)
        x, kind = self.term(args[0])
        if kind != 'individual':
            raise ValueError('expected individual subject')
        if len(args) == 1:
            return ('atom', 'isa', x, self.module.resolve(name, 'class'))
        p = self.module.resolve(name, 'predicate')
        return ('atom', p, x, self.checked_term(args[1], self.signatures[p].range))

    def primary(self: Self) -> tuple[Any, ...]:
        """
        Parse an atomic formula, binder, or parenthesized expression.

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
        op = self.operators.get(t, t)
        if t == '(':
            a = self.expr()
            self.take(')')
            return a
        if op == '¬':
            return ('¬', self.primary())
        if op in ('∀', '∃', '∃!'):
            return self.quantified(op)
        if self.peek() == '(':
            self.take()
            args = []
            if self.peek() != ')':
                args.append(self.take())
                while self.peek() == ',':
                    self.take()
                    args.append(self.take())
            self.take(')')
            return self.predicate(t, args)
        following = self.peek()
        if (
            following in ('', ')')
            or self.operators.get(following, following) in self.precedence
        ):
            if t in ('true', 'false'):
                return ('bool', t == 'true')
            if not re.fullmatch(REF, t):
                raise ValueError(f'expected proposition, found {t}')
            self.prefer_logic_error = True
            name = self.module.resolve(t, 'proposition')
            self.proposition_names[name] = min(t, self.proposition_names.get(name, t))
            return ('proposition', name)
        p = self.take()
        if p in ('=', '≠', '!='):
            x, left_sort = self.term(t)
            y, right_sort = self.term(self.take())
            if left_sort != right_sort:
                raise ValueError('equality requires matching sorts')
            return ('=' if p == '=' else '≠', x, y)
        if p == 'is_a':
            name = self.take()
            self.module.resolve(name, 'class')
            return self.predicate(name, [t])
        if p == 'has_a':
            p = self.take()
            self.module.resolve(p, 'predicate')
        return self.predicate(p, [t, self.take()])

    def quantified(
        self: Self,
        op: str,
    ) -> tuple[Any, ...]:
        """
        Lower class restrictions and unique existence to ordinary logic.

        Parameters
        ----------
        op : str
            Universal, existential, or unique-existence operator.

        Returns
        -------
        tuple
            Formula using individual binders, connectives, and equality.

        Raises
        ------
        ValueError
            If a binder, class restriction, or body is invalid.
        """
        if op == '∃!' or self.peek(1) in ('.', ','):
            self.prefer_logic_error = True
        names: list[str] = []
        while True:
            name = self.take()
            if not name.startswith('?') or name in self.bound or name in names:
                raise ValueError(f'expected fresh bound variable, found {name}')
            names.append(name)
            if self.peek() != ',':
                break
            if op == '∃!':
                raise ValueError('unique existence requires exactly one variable')
            self.take()
        domain = None
        if self.peek() in (':', '∈', 'in', 'element_of'):
            self.take()
            target = self.take()
            if (
                target not in ('Natural', 'Integer', 'Rational', 'Real')
                and self.module.symbols.get(target) != 'math'
            ):
                self.prefer_logic_error = True
            domain = self.module.resolve(target, 'class')
        self.take('.')
        binder_position = self.pos
        self.bound.update(names)
        try:
            body = self.expr()
        finally:
            self.bound.difference_update(names)
        if domain:
            connective = '⇒' if op == '∀' else '∧'
            for name in reversed(names):
                body = (connective, ('atom', 'isa', name, domain), body)
        if op == '∃!':
            # Exactly one match means ∃w. ∀x. F(x) ⇔ x = w. Keep F intact
            # so nested binders retain their scope and occur only once.
            witness = f'?witness{binder_position}'
            while witness in self.tokens:
                witness += '_'
            exact = ('⇔', body, ('=', names[0], witness))
            return ('∃', (witness,), ('∀', tuple(names), exact))
        return (op, tuple(names), body)

    def references_logic(self: Self) -> bool:
        """
        Identify logical declarations in an ambiguous statement.

        Returns
        -------
        bool
            Whether the tokens refer to local or imported logical symbols.
        """
        for token in self.tokens:
            alias, dot, key = token.rpartition('.')
            owner = self.module.imports.get(alias) if dot else self.module
            if owner and owner.symbols.get(key) in (
                'class',
                'individual',
                'predicate',
                'formula predicate',
            ):
                return True
        return False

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

    # !SECTION


# !SECTION


# SECTION: FUNCTIONS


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
                expr = parse_statement(value, module, signatures)
            except ValueError as error:
                node.fail(str(error))
            module.formulas.append((section[:-1], module.namespace + '.' + key, expr))


def normalized(
    t: tuple[Any, ...],
) -> tuple[Any, ...]:
    """
    Normalize variable names for structural comparison of formulas and rules.

    Parameters
    ----------
    t : tuple
        Parsed formula or rule, optionally wrapped in a feature tuple.

    Returns
    -------
    tuple
        Tree with variables numbered in binding or first occurrence order.
    """

    def walk(
        term: object,
        names: dict[str, str],
    ) -> object:
        """
        Rename variables within the current scope.

        Parameters
        ----------
        term : object
            Nested tuple or leaf to visit.
        names : dict
            Variable names visible at this point in the tree.

        Returns
        -------
        object
            Renamed term with the original structure.
        """
        if isinstance(term, tuple):
            if term and term[0] in ('∀', '∃'):
                # Sibling quantifiers may independently reuse a variable name.
                names = names.copy()
            return tuple(walk(item, names) for item in term)
        if isinstance(term, str) and term.startswith('?'):
            return names.setdefault(term, '?' + str(len(names)))
        return term

    names: dict[str, str] = {}
    return tuple(walk(item, names) for item in t)


def parse_statement(
    value: str,
    module: Module,
    signatures: dict[str, Signature],
) -> tuple[Any, ...]:
    """
    Try closed logic before math, retaining errors for logical statements.

    Parameters
    ----------
    value : str
        Single-line statement body.
    module : Module
        Local and imported names.
    signatures : dict
        Predicate signatures visible in this module.

    Returns
    -------
    tuple
        Resolved logical or mathematical expression.

    Raises
    ------
    ValueError
        If neither grammar accepts the statement.
    """
    parser = None
    try:
        parser = Parser(value, module, signatures)
        return parser.parse()
    except ValueError as error:
        if module.minor < 5:
            raise
        from ..math.expressions import Expression

        try:
            return ('math', Expression(value, module).parse())
        except ValueError:
            if parser and (parser.prefer_logic_error or parser.references_logic()):
                raise error from None
            raise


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
        match = re.fullmatch(rf'({ID})\(({VARIABLE})\)', key)
        if not match or not value:
            node.fail('expected NewClass(?x): formula')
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


# !SECTION
