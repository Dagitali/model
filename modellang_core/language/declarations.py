"""
:mod:`modellang_core.language.declarations` module.

Register local symbols and validate declarations against linked imports.
"""

from __future__ import annotations

import re
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import TYPE_CHECKING, Any, Self

from ..lexical import ID
from ..logic.formulas import OPERATORS, collect
from ..logic.horn import Program
from ..math import symbolic
from ..ontology.vocabulary import TermMetadata, dictionary_terms, read_labels
from ..ontology.vocabulary import key as label_key
from .source import SOURCE_VERSION, Node, source_level
from .syntax import DomainResults, serialize, typed_facts

if TYPE_CHECKING:
    import sympy as sp  # type: ignore[import-untyped]

# SECTION: CONSTANTS


SCALARS = {'Natural', 'PositiveInteger', 'Boolean'}


# !SECTION


# SECTION: PROTECTED CLASSES


class _ModuleState(DomainResults):
    """
    Describe metadata populated by the loader and domain compilers.

    Only enabled sections supply their optional attributes. Keeping them
    outside the dataclass preserves constructor and equality semantics.
    """

    path: Path | None
    package_record: dict[str, Any]
    source: str
    graph_blocks: dict[str, Node]
    namespace_line: int
    declaration_lines: dict[str, int]
    labels: dict[str, dict[str, list[str]]]
    term_metadata: dict[str, TermMetadata]
    plans: dict[str, dict[str, Any]]
    values: dict[str, Any]
    display: list[tuple[str, str]]
    math_ir: dict[str, dict[str, Any]]
    nat_functions: set[str]
    symbolic: dict[str, sp.Symbol]
    symbol_types: dict[str, str]
    events: dict[str, tuple[int, int] | None]
    periods: dict[str, tuple[int, int]]
    interval_goal: Callable[[str, str, str], tuple[str, list[str]]]
    contexts: dict[str, dict[str, Any]]
    context_results: list[tuple[str, str, list[str]]]


# !SECTION


# SECTION: DATA CLASSES


@dataclass(frozen=True)
class Signature:
    """
    Describe the types and cardinality bounds of a predicate.

    Attributes
    ----------
    kind : str
        Classification of the declared predicate.
    domain : str
        Type required for the first argument.
    range : str
        Type required for the second argument.
    minimum : int
        Minimum number of distinct values per subject.
    maximum : int or None
        Maximum number of values, or None for no upper bound.
    """

    kind: str
    domain: str
    range: str
    minimum: int = 0
    maximum: int | None = None


@dataclass
class Module(_ModuleState):
    """
    Hold an ontology's local program and linked declarations.

    Attributes
    ----------
    namespace : str
        Prefix used to qualify imported symbols.
    program : tuple
        Parsed ontology, facts, rules, and commands.
    extensions : str
        Source blocks retained alongside the native program.
    version : str
        Source format declared by the module.
    formulas : list
        Logical expressions attached to this module.
    imports : dict
        Imported modules indexed by local alias.
    symbols : dict
        Declaration kind for each local name.
    signatures : dict
        Type and cardinality requirements by predicate.
    predicate_types : dict
        Ordered argument types of first-order predicates by qualified name.
    fuzzy_proofs, probability_proofs : list of Node
        Normalized claims in source order with their original bullet lines.
    """

    namespace: str
    program: Program
    extensions: str
    version: str = SOURCE_VERSION
    formulas: list[tuple[str, str, tuple[Any, ...]]] = field(default_factory=list)
    imports: dict[str, Module] = field(default_factory=dict)
    symbols: dict[str, str] = field(default_factory=dict)
    signatures: dict[str, Signature] = field(default_factory=dict)
    predicate_types: dict[str, tuple[str, ...]] = field(
        default_factory=dict,
        kw_only=True,
    )
    fuzzy_proofs: list[Node] = field(
        default_factory=list,
        repr=False,
        compare=False,
        kw_only=True,
    )
    probability_proofs: list[Node] = field(
        default_factory=list,
        repr=False,
        compare=False,
        kw_only=True,
    )

    def declare(
        self: Self,
        key: str,
        kind: str,
    ) -> None:
        """
        Reserve a symbol and reject conflicting declarations.

        Parameters
        ----------
        key : str
            Lookup key in the current scope.
        kind : str
            Category of declaration or operation.

        Raises
        ------
        ValueError
            If the identifier is reserved or conflicts with another
            declaration.
        """
        if not re.fullmatch(ID, key) or key in SCALARS | {'true', 'false', 'isa'}:
            raise ValueError(f'invalid or reserved {kind} name {key}')
        previous = self.symbols.setdefault(key, kind)
        if previous != kind:
            raise ValueError(
                f'{key} already denotes a {previous}, cannot declare {kind}',
            )

    def format(
        self: Self,
        table: bool,
    ) -> str:
        """
        Serialize this module with its extension blocks.

        Parameters
        ----------
        table : bool
            Whether to use tabular serialization where available.

        Returns
        -------
        str
            Formatted source including retained extensions.
        """
        if self.minor >= 17:
            return self.source.rstrip()
        source = serialize(
            self.program,
            table,
            structured=self.minor >= 4,
            implicit=False,
        )
        header, _, body = source.partition('\n')
        return header + f'\nversion: {self.version}\n' + self.extensions + body

    def import_prefix(
        self: Self,
        standard: Path,
        block: Node,
    ) -> str:
        """
        Resolve the local prefix for a required standard module.

        Parameters
        ----------
        standard : Path
            Bundled source that must be imported directly.
        block : Node
            Section requiring the import.

        Returns
        -------
        str
            Local alias with its trailing dot.
        """
        for alias, dependency in self.imports.items():
            if dependency.path == standard and alias:
                return alias + '.'
        section = block.text.partition(':')[0]
        block.fail(f'{section} requires a direct import of std.{standard.stem}')

    @property
    def minor(self: Self) -> int:
        """
        Map the declared header to its parser feature level.

        Returns
        -------
        int
            Internal feature level for this source.
        """
        return source_level(self.version)

    def read_schema(
        self: Self,
        blocks: dict[str, Node],
    ) -> None:
        """
        Register the types and predicates in the schema blocks.

        Parameters
        ----------
        blocks : dict
            Source sections indexed by header.
        """
        _, facts, _, _ = self.program
        schema = typed_facts(facts, 'expected declared classes', 'declared')
        self.declaration_lines = schema.class_lines.copy()

        def register(
            key: str,
            kind: str,
            node: Node,
        ) -> None:
            """
            Reject repeated declarations while allowing repeated fact uses.

            Parameters
            ----------
            key, kind : str
                Local name and declaration category.
            node : Node
                Explicit declaration in this module.
            """
            with node.locate_errors():
                if key in self.declaration_lines:
                    previous = self.symbols[key]
                    reason = ''
                    if {previous, kind} <= {'formula predicate', 'predicate'}:
                        reason = ': incompatible signatures'
                    elif previous != kind:
                        article = 'an' if previous == 'individual' else 'a'
                        reason = f': already denotes {article} {previous}, cannot declare {kind}'
                    node.fail(
                        f'duplicate declaration {key}{reason}'
                        f' (first declared on line {self.declaration_lines[key]})',
                    )
                self.declare(key, kind)
                self.declaration_lines[key] = node.line

        for key in sorted(schema.declared):
            self.declare(key, 'class')
        if 'propositions' in blocks:
            for node in blocks['propositions'].children:
                node.check(node.leaf().startswith('- '), 'use - Name for propositions')
                name = node.text[2:]
                node.check(name not in self.symbols, f'duplicate declaration {name}')
                node.check(name not in OPERATORS, f'reserved proposition name {name}')
                try:
                    self.declare(name, 'proposition')
                except ValueError as error:
                    node.fail(str(error))
        if 'individuals' in blocks:
            for node in blocks['individuals'].children:
                node.check(node.leaf().startswith('- '), 'use - Name for individuals')
                register(node.text[2:], 'individual', node)
        for p, x, _ in facts:
            if p.removeprefix('¬') == 'isa' and '.' not in x:
                self.declare(x, 'individual')
        if 'predicates' in blocks:
            for key, value, node in blocks['predicates'].mapping():
                with node.locate_errors():
                    node.check(
                        key not in OPERATORS and key != 'instance_of',
                        f'reserved predicate name {key}',
                    )
                    register(key, 'formula predicate', node)
                    node.leaf()
                    types = [part.strip() for part in value[1:-1].split(',')]
                    node.check(
                        value.startswith('[') and value.endswith(']') and all(types),
                        f'{key} requires a nonempty list of argument types',
                    )
                    self.predicate_types[f'{self.namespace}.{key}'] = tuple(
                        t if t in SCALARS else self.resolve(t, 'class') for t in types
                    )
        for section in ('attributes', 'relations'):
            if section not in blocks:
                continue
            for key, _, node in blocks[section].mapping():
                node.check(
                    self.minor < 17 or key != 'instance_of',
                    'reserved membership predicate',
                )
                register(key, 'predicate', node)
                fields = {
                    k: (v, child) for k, v, child in node.mapping() if child.leaf()
                }
                node.check(
                    {'domain', 'range'}
                    <= fields.keys()
                    <= {'domain', 'range', 'cardinality'},
                    f'{key} requires domain, range and optional cardinality',
                )
                domain, location = fields['domain']
                with location.locate_errors():
                    domain = self.resolve(domain, 'class')
                target, location = fields['range']
                if section == 'attributes':
                    location.check(target in SCALARS, f'unknown scalar type {target}')
                else:
                    with location.locate_errors():
                        target = self.resolve(target, 'class')
                bounds, _ = fields.get('cardinality', ('0..*', node))
                m = re.fullmatch(r'([0-9]+)(?:\.\.([0-9]+|\*))?', bounds)
                if not m:
                    node.fail(f'invalid cardinality {bounds}')
                lo = int(m[1])
                hi = None if m[2] == '*' else int(m[2] or m[1])
                node.check(hi is None or hi >= lo, f'reversed cardinality {bounds}')
                self.signatures[f'{self.namespace}.{key}'] = Signature(
                    section[:-1],
                    domain,
                    target,
                    lo,
                    hi,
                )

    def resolve(
        self: Self,
        token: str,
        kind: str,
    ) -> str:
        """
        Qualify a symbol after checking its declaration kind.

        Parameters
        ----------
        token : str
            Source token to interpret.
        kind : str
            Category of declaration or operation.

        Returns
        -------
        str
            Fully qualified identifier.

        Raises
        ------
        ValueError
            If the name is unknown or has the wrong kind.
        """
        module: Module = self
        if '.' in token:
            alias, key = token.split('.', 1)
            if alias not in self.imports:
                raise ValueError(f'unknown import alias {alias}')
            module = self.imports[alias]
        else:
            key = token
        actual = module.symbols.get(key)
        if actual is None and '.' not in token and self.imports:
            spelling = label_key(token, 'en', kind)
            matches = sorted(
                {
                    reference
                    for category, word, reference in dictionary_terms(self.imports)
                    if category == kind and word == spelling
                },
            )
            if matches:
                reason = 'ambiguous' if len(matches) > 1 else 'unqualified'
                raise ValueError(
                    f"{reason} {kind} '{token}'; use {' or '.join(matches)}",
                )
        if actual != kind:
            raise ValueError(
                f'{token}: expected {kind}, found {actual or 'undeclared name'}',
            )
        return f'{module.namespace}.{key}'


# !SECTION


# SECTION: PROTECTED FUNCTIONS


def _bind_constraints(
    module: Module,
    blocks: dict[str, Node],
) -> None:
    """
    Collect symbolic declarations and validate their constraints.

    Parameters
    ----------
    module : Module
        Module whose declarations are in scope.
    blocks : dict
        Source sections indexed by header.

    Raises
    ------
    ValueError
        If a constraint is unsupported or ill-typed.
    """
    types: dict[str, str] = {}
    labels = {r[1] for r in module.formulas} | {
        module.namespace + '.' + r.name for r in module.program[2]
    }
    for section, kind in (('constraints', 'axiom'), ('goals', 'theorem')):
        if section not in blocks:
            continue
        for key, expr, node in blocks[section].mapping():
            label = module.namespace + '.' + key
            node.check(
                re.fullmatch(ID, key) and label not in labels,
                'invalid or duplicate formula name',
            )
            labels.add(label)
            for op, (pattern, sorts) in symbolic.PATTERNS.items():
                if m := re.fullmatch(pattern, expr):
                    terms = []
                    for t, sort in zip(m.groups(), sorts, strict=True):
                        if re.fullmatch(ID, t):
                            node.check(
                                t not in module.symbols
                                and types.setdefault(t, sort) == sort,
                                f'conflicting type for {t}',
                            )
                            t = module.namespace + '.' + t
                        terms.append(t)
                    module.formulas.append((kind, label, ('symbolic', op, *terms)))
                    break
            else:
                raise ValueError(f'line {node.line}: unsupported constraint {expr}')


# !SECTION


# SECTION: FUNCTIONS


def bind(
    module: Module,
    blocks: dict[str, Node],
) -> None:
    """
    Bind declarations after the module's dependencies have been loaded.

    Parameters
    ----------
    module : Module
        Parsed module with resolved direct imports.
    blocks : dict
        Original section nodes used for declaration diagnostics.

    Notes
    -----
    Domain sections can introduce symbols before schema checks. Resolve
    vocabulary labels last so they see the completed symbol table.
    """
    if 'categories' in blocks:
        from ..math.category import read_block as read_categories

        module.categories = read_categories(module, blocks['categories'])
    if 'computer_science' in blocks:
        from ..tech.computer_science import read_block as read_searches

        module.search_runs = read_searches(module, blocks['computer_science'])
    if 'astronomy' in blocks:
        from ..science.astronomy import read_block as read_astronomy

        module.astronomy = read_astronomy(module, blocks['astronomy'])
    if 'meteorology' in blocks:
        from ..science.meteorology import read_block as read_weather

        module.weather = read_weather(module, blocks['meteorology'])
    if 'geology' in blocks:
        from ..science.geology import read_block as read_geology

        module.geology_results = read_geology(module, blocks['geology'])
    if 'biology' in blocks:
        from ..science.biology import read_block as read_biology

        read_biology(module, blocks['biology'])
    if 'chemistry' in blocks:
        from ..science.chemistry import read_block as read_chemistry

        module.chemistry_results = read_chemistry(module, blocks['chemistry'])
    if 'physics' in blocks:
        from ..science.physics import read_block

        module.physics_symbols, module.physics_results = read_block(
            blocks['physics'],
        )
    module.read_schema(blocks)
    if module.minor >= 17:
        from .. import concepts

        concepts.signatures(module)
    if module.minor >= 19:
        from .. import spatial, temporal
        from ..logic import contexts

        locations: dict[tuple[str, str], Node] = {}
        module.contexts = contexts.collect(blocks, locations=locations)
        module.context_results = contexts.evaluate(module.contexts, locations=locations)
        temporal.install(module, blocks)
        if 'spatial' in blocks:
            spatial.install(module, blocks['spatial'])
    if module.minor >= 5:
        from ..math.expressions.validation import setup as setup_expressions

        setup_expressions(module, blocks)
    if module.minor >= 6:
        from ..math import algebra

        algebra.setup(module, blocks)
    if module.minor >= 4:
        collect(module, blocks)
        if module.minor >= 17:
            concepts.exclusions(module)
        if module.minor >= 18:
            _bind_constraints(module, blocks)
    if module.minor >= 6:
        from ..logic.proofs import strategies

        strategies.collect(module, blocks)
    if module.minor >= 8:
        module.labels = read_labels(module, blocks.get('vocabulary'))


# !SECTION
