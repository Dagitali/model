"""
:mod:`modellang_core.language.records` module.

Keep parsed programs, symbols, and linked facts independent of parsing.
"""

from __future__ import annotations

import re
from collections.abc import Callable
from dataclasses import dataclass, field
from difflib import get_close_matches
from pathlib import Path
from typing import TYPE_CHECKING, Any, Self

from ..lexical import ID
from ..logic.horn import Atom, Program
from ..ontology.labels import TermMetadata, dictionary_terms
from ..ontology.labels import key as label_key
from .results import DomainResults
from .serialization import render
from .source import SOURCE_VERSION, Node, source_level

if TYPE_CHECKING:
    import sympy as sp  # type: ignore[import-untyped]

# SECTION: CONSTANTS


SCALARS = {'Natural', 'PositiveInteger', 'Boolean'}


# !SECTION


# SECTION: ERRORS


class ResolutionError(ValueError):
    """Retain review choices without changing the public error message."""

    candidates: list[str]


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

    # SECTION: Properties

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

    # !SECTION

    # SECTION: Instance Methods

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
        source = render(
            self.program,
            table,
            structured=self.minor >= 4,
            implicit=False,
        )
        return self.with_extensions(source)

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
            failure = ResolutionError(
                f'{token}: expected {kind}, found {actual or 'undeclared name'}',
            )
            exact = sorted(
                f'{alias}.{key}'
                for alias, dependency in self.imports.items()
                if '.' not in token and dependency.symbols.get(key) == kind
            )
            prefix = token.removesuffix(key)
            failure.candidates = exact or [
                prefix + name
                for name in get_close_matches(
                    key,
                    sorted(
                        name
                        for name, category in module.symbols.items()
                        if category == kind
                    ),
                    cutoff=0.7,
                )
            ]
            raise failure
        return f'{module.namespace}.{key}'

    def with_extensions(
        self: Self,
        source: str,
    ) -> str:
        """
        Restore the version header and extension blocks of an older module.

        Parameters
        ----------
        source : str
            Native body with the ontology header.

        Returns
        -------
        str
            Complete module source.
        """
        header, _, body = source.partition('\n')
        return header + f'\nversion: {self.version}\n' + self.extensions + body

    # !SECTION


# !SECTION


# SECTION: CLASSES


class Facts(dict[Atom, str], DomainResults):
    """
    Keep declarations alongside the ground facts without asserting existence.
    """

    original: str
    module: Module
    schema: dict[str, Any]
    signatures: dict[str, Signature]
    scripts: dict[str, list[str]]
    slots: dict[str, tuple[str, str]]
    fixed: list[tuple[str, str, str]]
    exclusions: list[tuple[str, str, int]]
    has_biology: bool
    math_values: dict[str, Any]
    temporal_results: list[tuple[str, str, list[str]]]
    modal_results: list[dict[str, Any]]

    # SECTION: Magic Methods (Object Lifecycle)

    def __init__(self: Self) -> None:
        """Initialize the fact mapping and its source metadata."""
        super().__init__()
        self.declared: set[str] = set()
        self.class_lines: dict[str, int] = {}
        self.premise_lines: dict[str, int] = {}
        self.premise_locations: dict[str, str] = {}

    # !SECTION


class Selection(tuple[tuple[str, ...], tuple[Atom, ...]]):
    """Pair a projected query with its optional source label."""

    label: str

    # SECTION: Magic Methods (Object Lifecycle)

    def __new__(
        cls: type[Self],
        cols: tuple[str, ...],
        body: tuple[Atom, ...],
        label: str,
    ) -> Self:
        """
        Attach a query label to the projected columns and body.

        Parameters
        ----------
        cols : sequence
            Variables in projection order.
        body : object
            Premises or expression forming the body.
        label : str
            Name used to identify the statement in reports.

        Returns
        -------
        Selection
            Tuple of columns and body with its attached label.
        """
        obj = super().__new__(cls, (cols, body))
        obj.label = label
        return obj

    # !SECTION


# !SECTION


# SECTION: FUNCTIONS


def typed_facts(
    facts: dict[Atom, str],
    message: str,
    attribute: str = 'module',
) -> Facts:
    """
    Require parsed facts with the metadata needed by a command.

    Parameters
    ----------
    facts : dict
        Ground facts from a parsed program.
    message : str
        Diagnostic for a program missing the required metadata.
    attribute : str, optional
        Metadata field required by the caller.

    Returns
    -------
    Facts
        Original facts with the required field.

    Raises
    ------
    ValueError
        If the program lacks the required metadata.
    """
    if not isinstance(facts, Facts) or not hasattr(facts, attribute):
        raise ValueError(message)
    return facts


# !SECTION
