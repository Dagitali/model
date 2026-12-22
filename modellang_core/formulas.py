"""
Parse closed, first-order formulas into JSON-serializable, resolved trees.
"""

import re

from .logic import ID
from .syntax import REF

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


class Parser:
    def __init__(
        self,
        text,
        module,
        signatures,
    ):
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

    def peek(self):
        return self.tokens[self.pos] if self.pos < len(self.tokens) else ''

    def take(
        self,
        expected=None,
    ):
        t = self.peek()
        if not t or (expected and t != expected):
            raise ValueError(f'expected {expected or 'expression'}, found {t or 'end'}')
        self.pos += 1
        return t

    def term(
        self,
        token,
    ):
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
        self,
        name,
        args,
    ):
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

    def primary(self):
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
        self,
        minimum=1,
    ):
        a = self.primary()
        while True:
            op = ALIASES.get(self.peek(), self.peek())
            prec = PREC.get(op, 0)
            if prec < minimum:
                return a
            self.take()
            a = (op, a, self.expr(prec if op == '⇒' else prec + 1))

    def parse(self):
        result = self.expr()
        if self.peek():
            raise ValueError(f'unexpected token {self.peek()}')
        return result


def prepare(
    module,
    blocks,
):
    """
    A definition introduces a new class. Only preceding definitions are
    visible.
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
    module,
    blocks,
):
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
