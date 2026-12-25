"""
:mod:`modellang_core.modules` module.

Link MODEL modules and validate their declarations.

Notes
-----
Imports bind names in the importing module and retain the origin of each
declaration.
"""

from __future__ import annotations

import re
from collections import defaultdict
from collections.abc import Callable, Iterable, Mapping
from contextvars import ContextVar
from dataclasses import asdict, dataclass, field
from pathlib import Path
from types import MappingProxyType
from typing import TYPE_CHECKING, Any, Self, cast

from . import mathematics
from .diagnostics import SourceError
from .formulas import SECTIONS, collect
from .logic import ID, Atom, Command, Program, Proof, Rule
from .syntax import (
    CURRENT_HEADERS,
    SOURCE_VERSION,
    DomainResults,
    Facts,
    Node,
    Selection,
    compile_native,
    serialize,
    source_header,
    source_level,
    tree,
)

if TYPE_CHECKING:
    import sympy as sp

# SECTION: CONSTANTS


# Original parser level of each bundled module for compatibility imports.
STANDARD_LEVELS = {
    f'std.{name}': level
    for level, names in {
        7: 'logic sets numbers algebra geometry',
        10: 'functions relations statistics probability number_theory',
        27: (
            'si physics chemistry biology geology meteorology '
            'astronomy computer_science category'
        ),
    }.items()
    for name in names.split()
}
# Only unconditional sections belong here. Structured goals depend on layout.
SECTION_LEVELS = {
    0: {'namespace', 'imports', 'individuals', 'attributes', 'relations'},
    4: SECTIONS,
    5: mathematics.SECTIONS,
    6: {'algebra', 'symbols', 'strategies'},
    8: {'vocabulary'},
    9: {'base_uri', 'uris', 'equivalent', 'provenance'},
    11: {'uncertain'},
    18: {'constraints', 'goals'},
    19: {'timeline', 'temporal', 'intervals', 'ordering', 'contexts', 'spatial'},
    21: {'random_variables', 'bayesian', 'claims'},
    22: {'discover', 'sequences', 'conjectures'},
    23: {'structures', 'induction'},
    25: {'natural_functions'},
    26: {'citations'},
    27: {
        'analogy',
        'physics',
        'chemistry',
        'biology',
        'geology',
        'meteorology',
        'astronomy',
        'computer_science',
        'categories',
        'causal',
        'fuzzy',
        'joint_distributions',
    },
}
BUFFERS: ContextVar[Mapping[Path, str]] = ContextVar(
    'editor_buffers',
    default=MappingProxyType({}),
)
SCALARS = {'Natural', 'PositiveInteger', 'Boolean'}


# !SECTION


# SECTION: CLASSES


class _ModuleState(DomainResults):
    """
    Describe metadata populated by the loader and domain compilers.

    Only enabled sections supply their optional attributes. Keeping them
    outside the dataclass preserves constructor and equality semantics.
    """

    path: Path | None
    source: str
    graph_blocks: dict[str, Node]
    labels: dict[str, dict[str, list[str]]]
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
        Parsed ontology, facts, rules and commands.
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
    fuzzy_proofs, probability_proofs : list of str
        Claims in source order for the corresponding evaluator.
    """

    namespace: str
    program: tuple
    extensions: str
    version: str = SOURCE_VERSION
    formulas: list[tuple[str, str, tuple[Any, ...]]] = field(default_factory=list)
    imports: dict[str, Module] = field(default_factory=dict)
    symbols: dict[str, str] = field(default_factory=dict)
    signatures: dict[str, Signature] = field(default_factory=dict)
    fuzzy_proofs: list[str] = field(
        default_factory=list,
        repr=False,
        compare=False,
        kw_only=True,
    )
    probability_proofs: list[str] = field(
        default_factory=list,
        repr=False,
        compare=False,
        kw_only=True,
    )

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
        if actual != kind:
            raise ValueError(
                f'{token}: expected {kind}, found {actual or 'undeclared name'}',
            )
        return f'{module.namespace}.{key}'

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
        for key in sorted(facts.declared):
            self.declare(key, 'class')
        if 'individuals' in blocks:
            for node in blocks['individuals'].children:
                node.check(node.leaf().startswith('- '), 'use - Name for individuals')
                self.declare(node.text[2:], 'individual')
        for p, x, _ in facts:
            if p.removeprefix('¬') == 'isa' and '.' not in x:
                self.declare(x, 'individual')
        for section in ('attributes', 'relations'):
            if section not in blocks:
                continue
            for key, _, node in blocks[section].mapping():
                node.check(
                    self.minor < 17 or key != 'instance_of',
                    'reserved membership predicate',
                )
                self.declare(key, 'predicate')
                spec = {k: v for k, v, _ in node.mapping()}
                node.check(
                    {'domain', 'range'}
                    <= spec.keys()
                    <= {'domain', 'range', 'cardinality'},
                    f'{key} requires domain, range and optional cardinality',
                )
                domain = self.resolve(spec['domain'], 'class')
                target = spec['range']
                if section == 'attributes':
                    node.check(target in SCALARS, f'unknown scalar type {target}')
                else:
                    target = self.resolve(target, 'class')
                bounds = spec.get('cardinality', '0..*')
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


# !SECTION


# SECTION: FUNCTIONS


def read_buffer(
    path: Path,
) -> str:
    """
    Prefer unsaved editor text, falling back to the UTF-8 file.

    Parameters
    ----------
    path : Path
        Location of the source or artifact.

    Returns
    -------
    str
        Source text, including an intentionally empty editor buffer.
    """
    text = BUFFERS.get().get(path.resolve())
    return path.read_text(encoding='utf8') if text is None else text


def split(
    source: str,
) -> tuple[Module, dict[str, Node]]:
    """
    Separate declarations from the native program and its extensions.

    Parameters
    ----------
    source : str
        Source text to interpret.

    Returns
    -------
    tuple
        Module and its remaining declaration blocks.

    Raises
    ------
    ValueError
        If the source lacks a valid module header or declaration.
    """
    original = source
    if source_level(source_header(source)) >= 21:
        # Also accept a continuation aligned under the text after a list bullet.
        source = re.sub(r'(?m)^(  - [^\n]*= *)\n      (?=\S)', r'\1\n    ', source)
    lines = source.splitlines()
    blocks: dict[str, Node] = {}
    fuzzy_proofs: list[str] = []
    probability_proofs: list[str] = []
    extensions = []
    root = tree(source)
    entries = list(root.mapping())
    version = next((v for k, v, _ in entries if k == 'version'), '')
    minor = source_level(version)
    extra = {
        key for level, keys in SECTION_LEVELS.items() if minor >= level for key in keys
    }
    if minor >= 21:
        from .fuzzy import relevant as fuzzy_expression
        from .probability import relevant

        has_fuzzy = minor >= 27 and any(k == 'fuzzy' for k, _, _ in entries)

        for header, _, section in entries:
            if header != 'prove' or not all(
                c.text.startswith('- ') for c in section.children
            ):
                continue
            retained = []
            for item in section.children:
                full_text = ' '.join(
                    [item.text, *(child.text for child in item.children)],
                )
                fuzzy_goal = has_fuzzy and fuzzy_expression(full_text)
                if not fuzzy_goal and not relevant(full_text):
                    retained.append(item)
                    continue
                text = item.text[2:]
                lines[item.line - 1] = ''
                if item.children:
                    item.check(
                        len(item.children) == 1 and text.endswith('='),
                        'expected one continuation after =',
                    )
                    text += ' ' + item.children[0].leaf()
                    lines[item.children[0].line - 1] = ''
                proofs = fuzzy_proofs if fuzzy_goal else probability_proofs
                proofs.append(text)
            section.children = retained
            if not retained:
                lines[section.line - 1] = ''
    if minor >= 20:
        from .modal import SECTIONS as MODAL

        extra.update(MODAL)
    nested = {key for key, _, node in entries if any(c.children for c in node.children)}
    if minor >= 19 and 'prove' in nested:
        extra.add('prove')
    if 'theorems' in nested:
        extra.discard('theorems')
    for i, (key, value, node) in enumerate(entries):
        if key != 'version' and key not in extra:
            continue
        if key == 'version':
            node.check(source_level(value) >= 3, 'imports require version: 1')
        elif key == 'base_uri':
            node.check(value, 'expected an absolute URI')
        elif key == 'namespace':
            node.check(re.fullmatch(ID, value), 'expected namespace identifier')
        else:
            node.check(node.children, f'{key} requires an indented block')
        blocks[key] = node
        end = (
            root.children[i + 1].line - 1 if i + 1 < len(root.children) else len(lines)
        )
        start = node.line - 1
        if key != 'version':
            extensions.append('\n'.join(lines[start:end]).rstrip())
        lines[start:end] = [''] * (end - start)
    if 'version' not in blocks:
        raise ValueError('imported module must declare version: 1')
    program = compile_native(
        '\n'.join(lines),
        scripts=minor >= 10,
        concepts=minor >= 17,
    )
    namespace = (
        blocks['namespace'].text.split(':', 1)[1].strip()
        if 'namespace' in blocks
        else program[0]
    )
    module = Module(
        namespace,
        program,
        '\n'.join(extensions),
        version.removesuffix('.0') if version not in CURRENT_HEADERS else version,
        fuzzy_proofs=fuzzy_proofs,
        probability_proofs=probability_proofs,
    )
    module.source = original
    module.graph_blocks = blocks
    return module, blocks


def load(
    source: str,
    path: Path | None,
) -> tuple[Module, list[Module]]:
    """
    Load the entry module and its transitive dependencies.

    Parameters
    ----------
    source : str
        Source text to interpret.
    path : Path
        Location of the source or artifact.

    Returns
    -------
    tuple
        Entry module and all loaded modules.
    """
    cache: dict[Path | None, Module] = {}
    namespaces: dict[str, Path | None] = {}
    active: list[Path | None] = []
    root = path.parent if path else None
    project = None

    def visit(
        text: str,
        file: Path | None,
    ) -> Module:
        """
        Load a dependency once and detect import cycles.

        Parameters
        ----------
        text : str
            Source text to interpret.
        file : Path
            Source file to inspect.

        Returns
        -------
        Module
            Cached or newly parsed dependency.

        Raises
        ------
        ValueError
            If an import is cyclic or the dependency is invalid.
        SourceError
            If a dependency fails validation at its own source location.
        """
        nonlocal project
        if file in active:
            raise ValueError(
                'import cycle: '
                + ' -> '.join(f.name for f in active + [file] if f is not None),
            )
        if file in cache:
            return cache[file]
        if len(active) >= 64:
            raise ValueError('import depth exceeds 64')
        active.append(file)
        try:
            module, blocks = split(text)
            module.path = file
            if 'analogy' in blocks:
                blocks['analogy'].check(
                    len(active) == 1
                    and {k for k, _, _ in tree(text).mapping()}
                    == {'ontology', 'version', 'analogy'},
                    'analogy plans must be standalone',
                )
            ns = module.namespace
            if ns in namespaces:
                raise ValueError(f'duplicate namespace {ns}')
            namespaces[ns] = file
            if 'imports' in blocks:
                if file is None or root is None:
                    raise ValueError('imports require an input file path')
                for alias, rel, node in blocks['imports'].mapping():
                    node.check(
                        re.fullmatch(ID, alias) and rel,
                        'expected alias: relative/path.model',
                    )
                    if rel.startswith('pkg.') and not rel.endswith('.model'):
                        from .packages import installed

                        node.check(
                            module.minor >= 12 and root.name == 'src',
                            'package imports require a typed entry under src/',
                        )
                        if project is None:
                            project = installed(root.parent)
                        dest = project.resolve(file, rel[4:])
                    elif rel.startswith('std.') and not rel.endswith('.model'):
                        node.check(
                            module.minor >= 7 and rel in STANDARD_LEVELS,
                            f'unknown standard module {rel}',
                        )
                        dest = (
                            Path(__file__).resolve().parent
                            / 'stdlib'
                            / (rel[4:] + '.model')
                        )
                    else:
                        node.check(
                            rel.endswith('.model') and not Path(rel).is_absolute(),
                            'expected alias: relative/path.model',
                        )
                        dest = (file.parent / rel).resolve()
                        node.check(
                            file.is_relative_to(root)
                            and dest.is_relative_to(root)
                            and dest.suffix == '.model',
                            'import outside project directory',
                        )
                    editable = not rel.startswith(('std.', 'pkg.')) or rel.endswith(
                        '.model',
                    )
                    buffered = BUFFERS.get().get(dest) if editable else None
                    node.check(
                        buffered is not None or dest.is_file(),
                        f'missing module {rel}',
                    )
                    imported = (
                        buffered
                        if buffered is not None
                        else dest.read_text(encoding='utf8')
                    )
                    # Keep the original standard-library source and proof hashes for
                    # callers using compatibility headers.
                    if (
                        rel.startswith('std.')
                        and not editable
                        and module.version not in CURRENT_HEADERS
                    ):
                        level = STANDARD_LEVELS[rel]
                        imported = imported.replace(
                            'version: 1',
                            f'version: 0.{level}',
                            1,
                        )
                    module.imports[alias] = visit(imported, dest)
            if any(d.minor > module.minor for d in module.imports.values()):
                raise ValueError('cannot import a newer language version')
            if 'categories' in blocks:
                from .category import read_block as read_categories

                module.categories = read_categories(module, blocks['categories'])
            if 'computer_science' in blocks:
                from .computer_science import read_block as read_searches

                module.search_runs = read_searches(module, blocks['computer_science'])
            if 'astronomy' in blocks:
                from .astronomy import read_block as read_astronomy

                module.astronomy = read_astronomy(module, blocks['astronomy'])
            if 'meteorology' in blocks:
                from .meteorology import read_block as read_weather

                module.weather = read_weather(module, blocks['meteorology'])
            if 'geology' in blocks:
                from .geology import read_block as read_geology

                module.geology_results = read_geology(module, blocks['geology'])
            if 'biology' in blocks:
                from .biology import read_block as read_biology

                read_biology(module, blocks['biology'])
            if 'chemistry' in blocks:
                from .chemistry import read_block as read_chemistry

                module.chemistry_results = read_chemistry(module, blocks['chemistry'])
            if 'physics' in blocks:
                from .physics import read_block

                module.physics_symbols, module.physics_results = read_block(
                    blocks['physics'],
                )
            module.read_schema(blocks)
            if module.minor >= 17:
                from . import concepts

                concepts.signatures(module)
            if module.minor >= 19:
                from . import contexts, spatial, temporal

                module.contexts = contexts.collect(blocks)
                module.context_results = contexts.evaluate(module.contexts)
                temporal.install(module, blocks)
                if 'spatial' in blocks:
                    spatial.install(module, blocks['spatial'])
            if module.minor >= 5:
                mathematics.setup(module, blocks)
            if module.minor >= 6:
                from . import algebra

                algebra.setup(module, blocks)
            if module.minor >= 4:
                collect(module, blocks)
                if module.minor >= 17:
                    concepts.exclusions(module)
                if module.minor >= 18:
                    from . import symbolic

                    symbolic.collect(module, blocks)
            if module.minor >= 6:
                from . import strategies

                strategies.collect(module, blocks)
            if module.minor >= 8:
                from .language import read_labels

                module.labels = read_labels(module, blocks.get('vocabulary'))
            cache[file] = module
            return module
        except SourceError:
            raise
        except ValueError as e:
            raise SourceError(file, text, str(e)) from None
        finally:
            active.pop()

    entry = visit(source, path)
    return entry, list(cache.values())


def scalar(
    value: str,
    target: str,
) -> bool:
    """
    Check whether a literal belongs to the requested scalar type.

    Parameters
    ----------
    value : str
        Literal or identifier from the source.
    target : str
        Required type for the term.

    Returns
    -------
    bool
        Whether the literal satisfies the scalar type.
    """
    if target == 'Boolean':
        return value in ('true', 'false')
    return value.isdecimal() and (target != 'PositiveInteger' or value != '0')


def link(
    source: str,
    path: Path | None = None,
) -> Program:
    """
    Resolve imports and assemble a single checked program.

    Parameters
    ----------
    source : str
        Source text to interpret.
    path : Path, optional
        Location of the source or artifact.

    Returns
    -------
    Program
        Combined ontology with validated imports.

    Raises
    ------
    SourceError
        If a dependency fails validation at its own source location.
    """
    entry, modules = load(source, Path(path).resolve() if path else None)
    facts = Facts()
    rules: list[Rule] = []
    commands: list[Command] = []
    facts.module = entry
    facts.categories = getattr(entry, 'categories', {})
    facts.search_runs = getattr(entry, 'search_runs', {})
    facts.astronomy = getattr(entry, 'astronomy', {})
    facts.weather = getattr(entry, 'weather', {})
    facts.geology_results = getattr(entry, 'geology_results', {})
    facts.geology_ages = {
        k: v for m in modules for k, v in getattr(m, 'geology_ages', {}).items()
    }
    from .biology import STANDARD

    facts.has_biology = any(m.path == STANDARD for m in modules)
    facts.chemistry_results = getattr(entry, 'chemistry_results', {})
    facts.physics_results = getattr(entry, 'physics_results', {})
    facts.physics_symbols = getattr(entry, 'physics_symbols', None)
    signatures = {k: v for m in modules for k, v in m.signatures.items()}
    facts.signatures = signatures
    facts.schema = dict(
        version=entry.version,
        namespace=entry.namespace,
        namespaces=sorted(m.namespace for m in modules),
        predicates={k: asdict(v) for k, v in signatures.items()},
        individuals=sorted(
            f'{m.namespace}.{k}'
            for m in modules
            for k, v in m.symbols.items()
            if v == 'individual'
        ),
    )

    for m in modules:
        _, local, clauses, requests = m.program
        facts.declared.update(m.resolve(c, 'class') for c in local.declared)

        def bind(
            group: Iterable[Atom],
            m: Module = m,
        ) -> tuple[Atom, ...]:
            """
            Bind the atoms of a group in the owning namespace.

            Parameters
            ----------
            group : sequence
                Atoms belonging to the same clause.
            m : Module, optional
                Module that owns the declarations.

            Returns
            -------
            tuple
                Resolved atoms in source order.
            """
            sorts: dict[str, str] = {}

            def term(
                value: str,
                target: str | None,
            ) -> str:
                """
                Resolve an individual or validate a scalar literal.

                Parameters
                ----------
                value : str
                    Literal or identifier from the source.
                target : str
                    Required type for the term.

                Returns
                -------
                str
                    Checked scalar or qualified individual.

                Raises
                ------
                ValueError
                    If the term is incompatible with the required type.
                """
                if value.startswith('?'):
                    sort = (
                        'Boolean'
                        if target == 'Boolean'
                        else 'number'
                        if target in SCALARS
                        else 'individual'
                    )
                    if sorts.setdefault(value, sort) != sort:
                        raise ValueError(f'incompatible types for {value}')
                    return value
                if target in SCALARS:
                    if not scalar(value, target):
                        raise ValueError(f'expected {target}, found {value}')
                    return value
                return m.resolve(value, 'individual')

            result = []
            for p, x, y in group:
                sign = '¬' if p.startswith('¬') else ''
                p = p.removeprefix('¬')
                if p == 'isa' or (m.minor >= 17 and p == 'instance_of'):
                    result.append((sign + 'isa', term(x, None), m.resolve(y, 'class')))
                else:
                    role = m.resolve(p, 'predicate')
                    sig = signatures[role]
                    result.append(
                        (sign + role, term(x, sig.domain), term(y, sig.range)),
                    )
            return tuple(result)

        def rule(
            r: Rule,
            m: Module = m,
        ) -> Rule:
            """
            Qualify a rule and its references in the owning module.

            Parameters
            ----------
            r : Rule
                Local rule before qualification.
            m : Module, optional
                Module that owns the declarations.

            Returns
            -------
            Rule
                Qualified rule with its original logical structure.
            """
            *body, head = bind((*r.body, r.head))
            return Rule(f'{m.namespace}.{r.name}', tuple(body), head)

        try:
            for a, label in local.items():
                facts.setdefault(bind([a])[0], f'{m.namespace} {label}')
            rules.extend(rule(r) for r in clauses)
            command: Command
            for kind, arg in requests:
                if kind == 'theorem':
                    command = ('theorem', rule(arg))
                elif kind == 'prove':
                    command = ('prove', bind([arg])[0])
                else:
                    command = ('select', Selection(arg[0], bind(arg[1]), arg.label))
                if m is entry:
                    commands.append(command)
        except ValueError as exc:
            raise SourceError(m.path, m.source, f'{m.namespace}: {exc}') from None
    if entry.minor >= 8:
        facts.schema['vocabulary'] = {
            m.namespace + '.' + k: v
            for m in modules
            for k, v in getattr(m, 'labels', {}).items()
        }
    if entry.minor >= 5:
        facts.math_values = entry.values
        facts.schema['mathematics'] = {
            k: v for m in modules for k, v in getattr(m, 'math_ir', {}).items()
        }
        facts.schema['evaluate'] = entry.display
    if entry.minor >= 6:
        facts.schema['strategies'] = entry.plans
        facts.schema['symbols'] = getattr(entry, 'symbol_types', {})
    if entry.minor >= 4:
        formulas = [
            item
            for m in modules
            for item in m.formulas
            if m is entry or item[0] in ('axiom', 'definition')
        ]
        facts.schema['formulas'] = formulas
        facts.declared.update(
            name for kind, name, _ in formulas if kind == 'definition'
        )
    if entry.minor >= 9:
        from .identity import align

        align(entry, modules, facts, rules)
    if entry.minor >= 10:
        scripts = {
            entry.namespace + '.' + k: v for k, v in entry.program[1].scripts.items()
        }
        facts.schema['scripts'] = scripts
        if scripts:
            from .certificates import derive

            for command in commands:
                if command[0] == 'theorem' and command[1].name in scripts:
                    theorem = command[1]
                    derive(
                        facts,
                        rules,
                        theorem.body,
                        theorem.head,
                        scripts[theorem.name],
                        entry.namespace,
                    )
    if entry.minor >= 11:
        pending = {}
        for m in modules:
            block = m.graph_blocks.get('uncertain')
            if block:
                for k, value, node in block.mapping():
                    match = re.fullmatch(
                        rf'(possible|likely) ({ID}) is_a ({ID})',
                        value,
                    )
                    if not match or not re.fullmatch(ID, k):
                        node.fail(
                            'expected possible or likely followed by a named membership',
                        )
                    pending[m.namespace + '.' + k] = (
                        match[1],
                        m.resolve(match[2], 'individual'),
                        m.resolve(match[3], 'class'),
                    )
        facts.schema['uncertain'] = pending
    check_heads(rules, signatures)
    if entry.minor >= 19:
        from . import temporal

        temporal.link(entry, modules, facts, rules)
    if entry.minor >= 20:
        from . import modal

        frames = {}
        for m in modules:
            if modal.SECTIONS.intersection(m.graph_blocks):
                frame = modal.collect(m, facts)
                frames[m.namespace] = frame
                results = modal.evaluate(frame)
                if m is entry:
                    facts.modal_results = results
        if frames:
            facts.schema['modal'] = frames
        if entry.minor >= 21:
            from .probability import collect as probabilities

            for m in modules:
                if m.minor >= 21:
                    data = probabilities(m, frames.get(m.namespace))
                    if any(data.values()):
                        facts.schema.setdefault('probability', {})[m.namespace] = data
    if entry.minor >= 27:
        from .fuzzy import collect as collect_fuzzy

        for m in modules:
            if 'fuzzy' in m.graph_blocks:
                facts.schema.setdefault('fuzzy', {})[m.namespace] = collect_fuzzy(
                    m.graph_blocks,
                    m.fuzzy_proofs,
                )
    if entry.minor >= 22:
        from .discovery import prepare

        for m in modules:
            if (
                m.minor >= 22
                and {'discover', 'sequences', 'conjectures'} & m.graph_blocks.keys()
            ):
                facts.schema.setdefault('discovery', {})[m.namespace] = prepare(
                    m,
                    facts,
                    rules,
                )
    if entry.minor >= 23:
        from .induction import collect as induct

        for m in modules:
            if m.minor >= 23 and {'structures', 'induction'} & m.graph_blocks.keys():
                plan = facts.schema.get('discovery', {}).get(m.namespace, {})
                facts.schema.setdefault('induction', {})[m.namespace] = induct(
                    m.graph_blocks,
                    plan,
                )
    if entry.minor >= 26:
        from .document import citations

        for m in modules:
            if 'citations' in m.graph_blocks:
                facts.schema.setdefault('citations', {})[m.namespace] = citations(
                    m.source,
                )
    if 'analogy' in entry.graph_blocks:
        from .analogy import evaluate_plan

        facts.schema['analogy'] = evaluate_plan(
            entry.graph_blocks['analogy'],
            entry.path,
        )
    return entry.program[0], facts, rules, commands


def check_heads(
    rules: list[Rule],
    signatures: dict[str, Signature],
) -> None:
    """
    Check rule variables even when the current facts yield no matches.

    Parameters
    ----------
    rules : sequence
        Horn clauses available for inference.
    signatures : dict
        Predicate declarations available to the parser.

    Raises
    ------
    ValueError
        If the premises do not establish the required variable types.
    """
    parents = {'PositiveInteger': {'Natural'}}
    for r in rules:
        p, x, cls = r.head
        if p == 'isa' and len(r.body) == 1 and x.startswith('?'):
            op, subject, child = r.body[0]
            if op == 'isa' and subject == x:
                parents.setdefault(child, set()).add(cls)

    def covered(
        types: set[str],
        expected: str,
    ) -> bool:
        """
        Check whether the available types cover the required type.

        Parameters
        ----------
        types : set of str
            Type declarations in the current scope.
        expected : object
            Value required by the caller.

        Returns
        -------
        bool
            Whether the expected type is established.
        """
        todo = list(types)
        seen = set()
        while todo:
            t = todo.pop()
            if t == expected:
                return True
            if t not in seen:
                seen.add(t)
                todo.extend(parents.get(t, ()))
        return False

    for r in rules:
        p, x, y = r.head
        if p.removeprefix('¬') == 'isa':
            continue
        known: defaultdict[str, set[str]] = defaultdict(set)
        for op, a, b in r.body:
            if op.startswith('¬'):
                continue
            if op == 'isa':
                known[a].add(b)
            else:
                known[a].add(signatures[op].domain)
                known[b].add(signatures[op].range)
        sig = signatures[p.removeprefix('¬')]
        for token, expected in [(x, sig.domain), (y, sig.range)]:
            if token.startswith('?') and not covered(known[token], expected):
                raise ValueError(
                    f'{r.name}: body does not establish {expected} for {token}',
                )


def validate(
    facts: dict[Atom, str],
    proof: Proof,
) -> None:
    """
    Validate cardinality and type constraints after inference.

    Parameters
    ----------
    facts : dict
        Ground assertions and associated schema metadata.
    proof : dict
        Derived atoms and their supporting evidence.

    Raises
    ------
    ValueError
        If the inferred snapshot violates a schema constraint.
    """
    signatures = getattr(facts, 'signatures', {})
    semantic = source_level(getattr(facts, 'schema', {}).get('version')) >= 17
    if semantic:
        from .concepts import check, conflict

        # Linked snapshots carry a schema, while legacy programs use a dict.
        linked = cast(Facts, facts)
        check(linked, proof)
        if linked.schema.get('spatial'):
            from . import spatial

            spatial.check(linked, proof)
    if ages := getattr(facts, 'geology_ages', None):
        from .geology import validate as validate_geology

        validate_geology(ages, proof)
    if getattr(facts, 'has_biology', False):
        from .biology import validate as validate_biology

        validate_biology(proof)
    if not signatures:
        return
    members: defaultdict[str, set[str]] = defaultdict(set)
    values: defaultdict[tuple[str, str], set[str]] = defaultdict(set)
    for p, x, y in proof:
        if p.startswith('¬'):
            continue
        if p == 'isa':
            members[y].add(x)
        else:
            values[p, x].add(y)
    errors = []
    for (p, x), ys in sorted(values.items()):
        sig = signatures[p]
        if x not in members.get(sig.domain, ()):
            errors.append(f'{p}: {x} lacks domain {sig.domain}')
        for y in sorted(ys):
            if not (
                scalar(y, sig.range)
                if sig.range in SCALARS
                else y in members.get(sig.range, ())
            ):
                errors.append(f'{p}: {y} violates range {sig.range} for {x}')
    for p, sig in sorted(signatures.items()):
        for x in sorted(members.get(sig.domain, ())):
            n = len(values.get((p, x), ()))
            if n < sig.minimum or (sig.maximum is not None and n > sig.maximum):
                if semantic and sig.maximum == 1 and n > 1:
                    goals = [(p, x, v) for v in sorted(values[p, x])]
                    raise ValueError(
                        conflict(
                            proof,
                            goals,
                            f'{x} has incompatible values of {p}: '
                            + ', '.join(a[2] for a in goals),
                        ),
                    )
                upper = sig.maximum if sig.maximum is not None else '*'
                errors.append(f'{x} {p}: cardinality {sig.minimum}..{upper}, found {n}')
    if errors:
        raise ValueError('schema violations:\n' + '\n'.join(errors))


# !SECTION
