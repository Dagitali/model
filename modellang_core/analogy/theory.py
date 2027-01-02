"""
:mod:`modellang_core.analogy.theory` module.

Read first-order theories and render their formulas.
"""

from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Any, Literal, Self

from ..kernel import require
from ..language.records import Facts
from ..language.source import tree
from ..logic.formulas import normalized
from ..logic.horn import Rule

# SECTION: TYPE ALIASES


type Term = str | int | None | tuple[Term, ...]
type Premise = (
    tuple[Literal['signature'], str, tuple[str, str, str, int, int | None]]
    | tuple[Literal['rule'], str, Rule]
    | tuple[Literal['fact', 'axiom', 'definition'], str, tuple[Term, ...]]
)


# !SECTION


# SECTION: CONSTANTS


ALLOWED = set(
    'version ontology namespace classes individuals attributes relations instances instance_of is_a has_a properties facts rules definitions axioms lemmas theorems strategies prove proofs provenance citations base_uri uris'.split(),
)


# !SECTION


# SECTION: FUNCTIONS


def formula(
    t: tuple[Any, ...],
    alias: str = '',
) -> str:
    """
    Render a formula with the requested import qualifier.

    Parameters
    ----------
    t : object
        Term or expression subtree being processed.
    alias : str, optional
        Import prefix used to qualify names.

    Returns
    -------
    str
        Formula in the target namespace.
    """

    def term(
        x: str,
    ) -> str:
        """
        Qualify a mapped term while preserving variables.

        Parameters
        ----------
        x : object
            Left operand or item under consideration.

        Returns
        -------
        str
            Term with the appropriate prefix.
        """
        if '.' in x:
            return alias + local(x)
        return x

    op, *args = t
    if op == 'bool':
        return 'true' if args[0] else 'false'
    if op == 'atom':
        pred, x, y = args
        if pred == 'isa':
            return f'{term(y)}({term(x)})'
        return f'{term(pred)}({term(x)}, {term(y)})'
    if op in ('∀', '∃'):
        return f'({op} {', '.join(args[0])}. {formula(args[1], alias)})'
    if op == '¬':
        return '¬' + formula(args[0], alias)
    if op in ('=', '≠'):
        return f'({term(args[0])} {op} {term(args[1])})'
    require(op in ('⇒', '⇔', '∧', '∨', '⊕'), 'unsupported theorem operator ' + op)
    return f'({formula(args[0], alias)} {op} {formula(args[1], alias)})'


def local(
    name: str,
) -> str:
    """
    Strip the module prefix from a name.

    Parameters
    ----------
    name : str
        Identifier to look up or declare.

    Returns
    -------
    str
        Unqualified identifier.
    """
    return name.rpartition('.')[2]


# !SECTION


# SECTION: CLASSES


class Theory:
    """Index a theory's symbols and formulas for structural comparison."""

    # SECTION: Magic Methods (Object Lifecycle)

    def __init__(
        self: Self,
        path: str | Path,
    ) -> None:
        """
        Load the declarations and features of one theory.

        Parameters
        ----------
        path : Path
            Location of the source or artifact.

        Raises
        ------
        ValueError
            If the ontology lacks a supported first-order theory.
        """
        from ..language.loading import read_buffer
        from ..language.validation import checked

        self.path = Path(path).resolve()
        text = read_buffer(self.path)
        for header, _, node in tree(text).mapping():
            node.check(header in ALLOWED, 'unsupported analogy section ' + header)
        _, facts, rules, commands = checked(text, self.path)
        if (
            not isinstance(facts, Facts)
            or not hasattr(facts, 'module')
            or facts.module.minor < 4
        ):
            raise ValueError('analogy requires a first-order ontology')
        require(
            all(k == 'prove' for k, _ in commands),
            'use named first-order theorems for transfer',
        )
        self.ns = facts.module.namespace
        self.info = dict(
            namespace=self.ns,
            file=self.path.name,
            sha256=hashlib.sha256(text.encode()).hexdigest(),
        )
        from ..logic.proofs.prover import Prover

        self.prover = Prover(facts, rules)
        self.types = {k: 'class' for k in self.prover.classes}
        self.types.update({k: 'individual' for k in self.prover.constants})
        self.types.update({k: s.kind for k, s in facts.signatures.items()})
        require(self.types, 'no object vocabulary to compare')
        if 'attribute' in self.types.values():
            require(
                facts.module.minor >= 17,
                'attribute mappings require typed properties',
            )
        self.features: set[tuple[Term, ...]] = set()
        self.premises: list[Premise] = []
        self.goals: dict[str, tuple[Term, ...]] = {}
        for k, s in sorted(facts.signatures.items()):
            data = (k, s.domain, s.range, s.minimum, s.maximum)
            self.features.add(('signature', *data))
            self.premises.append(('signature', k, data))
        for a in sorted(facts):
            self.features.add(('fact', *a))
            self.premises.append(('fact', facts[a], ('atom', *a)))
        for r in rules:
            self.features.add(normalized(('rule', r.body, r.head)))
            self.premises.append(('rule', r.name, r))
        for kind, name, t in facts.schema['formulas']:
            require(
                t[0] not in ('math', 'symbolic'),
                'only object formulas are supported in analogy plans',
            )
            if kind in ('axiom', 'definition'):
                self.features.add(normalized(('formula', t)))
                self.premises.append((kind, name, t))
            else:
                self.goals[local(name)] = t

    # !SECTION

    # SECTION: Instance Methods

    def qualify(
        self: Self,
        k: str,
    ) -> str:
        """
        Resolve a symbol against the theory's namespace.

        Parameters
        ----------
        k : str
            Identifier in the current namespace.

        Returns
        -------
        str
            Fully qualified identifier.
        """
        full = self.ns + '.' + k
        require(full in self.types, 'unknown symbol ' + full)
        return full

    # !SECTION


# !SECTION
