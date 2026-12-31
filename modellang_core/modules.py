"""
:mod:`modellang_core.modules` module.

Link resolved declarations and check program-wide constraints.

Notes
-----
Imports bind names in the importing module and retain the origin of each
declaration.
"""

from __future__ import annotations

import re
from collections import defaultdict
from collections.abc import Generator, Iterable
from contextlib import contextmanager
from dataclasses import asdict
from pathlib import Path
from typing import cast

from .declarations import SCALARS as SCALARS
from .declarations import Module as Module
from .declarations import Signature as Signature
from .declarations import _ModuleState as _ModuleState
from .diagnostics import SourceError
from .lexical import ID
from .logic.formulas import SECTIONS as SECTIONS
from .logic.formulas import collect as collect
from .logic.horn import Atom, Command, Program, Proof, Rule
from .module_loading import BUFFERS as BUFFERS
from .module_loading import STANDARD_LEVELS as STANDARD_LEVELS
from .module_loading import load as load
from .module_loading import read_buffer as read_buffer
from .module_syntax import SECTION_LEVELS as SECTION_LEVELS
from .module_syntax import split as split
from .source_syntax import CURRENT_HEADERS as CURRENT_HEADERS
from .source_syntax import SOURCE_VERSION as SOURCE_VERSION
from .source_syntax import Node as Node
from .source_syntax import source_header as source_header
from .source_syntax import source_level as source_level
from .source_syntax import tree as tree
from .syntax import DomainResults as DomainResults
from .syntax import Facts, Selection
from .syntax import compile_native as compile_native
from .syntax import serialize as serialize

# SECTION: PROTECTED FUNCTIONS


@contextmanager
def _module_errors(
    module: Module,
) -> Generator[None]:
    """
    Keep diagnostics attached to the module that declares the input.

    Parameters
    ----------
    module : Module
        Source being linked, including its path and original text.

    Yields
    ------
    None
        Control while the module's declarations are checked.

    Raises
    ------
    SourceError
        If a declaration fails validation.
    """
    try:
        yield
    except SourceError:
        raise
    except ValueError as exc:
        raise SourceError(module.path, module.source, str(exc)) from None


# !SECTION


# SECTION: FUNCTIONS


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
    from .science.biology import STANDARD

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

    predicate_types = {k: v for m in modules for k, v in m.predicate_types.items()}
    if predicate_types:
        facts.schema['predicate_types'] = predicate_types

    propositions = sorted(
        f'{m.namespace}.{key}'
        for m in modules
        for key, kind in m.symbols.items()
        if kind == 'proposition'
    )
    if propositions:
        facts.schema['propositions'] = propositions

    for m in modules:
        _, local, clauses, requests = m.program
        assert isinstance(local, Facts)
        facts.declared.update(m.resolve(c, 'class') for c in local.declared)
        origin = str(m.path or '<stdin>')
        if hasattr(m, 'package_record'):
            origin = f'pkg.{m.package_record['name']}/src/main.model'
        for label, line in local.premise_lines.items():
            facts.premise_locations[f'{m.namespace}.{label}'] = f'{origin}:{line}'
        for section in ('axioms', 'definitions'):
            if block := m.graph_blocks.get(section):
                for key, _, node in block.mapping():
                    label = key.partition('(')[0].strip()
                    facts.premise_locations[f'{m.namespace}.{label}'] = (
                        f'{origin}:{node.line}'
                    )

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
                reason = f'{m.namespace} {label}'
                facts.setdefault(bind([a])[0], reason)
                facts.premise_locations[reason] = origin
            rules.extend(rule(r) for r in clauses)
            command: Command
            for request in requests:
                if request[0] == 'theorem':
                    command = ('theorem', rule(request[1]))
                elif request[0] == 'prove':
                    command = ('prove', bind([request[1]])[0])
                else:
                    selection = request[1]
                    assert isinstance(selection, Selection)
                    command = (
                        'select',
                        Selection(selection[0], bind(selection[1]), selection.label),
                    )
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
        metadata = {
            f'{m.namespace}.{symbol}': record
            for m in modules
            for symbol, record in getattr(m, 'term_metadata', {}).items()
        }
        if metadata:
            facts.schema['term_metadata'] = metadata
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
        from .ontology.identity import align

        align(entry, modules, facts, rules)
    if entry.minor >= 10:
        assert isinstance(entry.program[1], Facts)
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
                with _module_errors(m):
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
        from .logic import frames as modal_frames

        frames = {}
        for m in modules:
            if modal_frames.SECTIONS.intersection(m.graph_blocks):
                from .logic.modal import evaluate

                with _module_errors(m):
                    frame, locations = modal_frames.collect(m, facts)
                    results = evaluate(frame, locations=locations)
                frames[m.namespace] = frame
                if m is entry:
                    facts.modal_results = results
        if frames:
            facts.schema['modal'] = frames
        if entry.minor >= 21:
            from .math.probability import collect as probabilities

            for m in modules:
                if m.minor >= 21:
                    with _module_errors(m):
                        claims = None
                        if 'claims' in m.graph_blocks:
                            from .natural_language.probability import collect_claims

                            claims = collect_claims(m.graph_blocks['claims'])
                        data = probabilities(m, frames.get(m.namespace))
                        if claims is not None:
                            data['claims'] = claims
                    if any(data.values()):
                        facts.schema.setdefault('probability', {})[m.namespace] = data
    if entry.minor >= 27:
        from .logic.fuzzy import collect as collect_fuzzy

        for m in modules:
            if 'fuzzy' in m.graph_blocks:
                with _module_errors(m):
                    facts.schema.setdefault('fuzzy', {})[m.namespace] = collect_fuzzy(
                        m.graph_blocks,
                        m.fuzzy_proofs,
                    )
    if entry.minor >= 22:
        for m in modules:
            if (
                m.minor >= 22
                and {'discover', 'sequences', 'conjectures'} & m.graph_blocks.keys()
            ):
                from .discovery import prepare

                with _module_errors(m):
                    facts.schema.setdefault('discovery', {})[m.namespace] = prepare(
                        m,
                        facts,
                        rules,
                    )
    if entry.minor >= 23:
        from .math.induction import collect as induct

        for m in modules:
            if m.minor >= 23 and {'structures', 'induction'} & m.graph_blocks.keys():
                plan = facts.schema.get('discovery', {}).get(m.namespace, {})
                with _module_errors(m):
                    facts.schema.setdefault('induction', {})[m.namespace] = induct(
                        m.graph_blocks,
                        plan,
                    )
    if entry.minor >= 26:
        from .documents.citation import citations

        for m in modules:
            if 'citations' in m.graph_blocks:
                with _module_errors(m):
                    facts.schema.setdefault('citations', {})[m.namespace] = citations(
                        m.source,
                    )
    if 'analogy' in entry.graph_blocks:
        from .analogy.verification import evaluate_plan

        facts.schema['analogy'] = evaluate_plan(
            entry.graph_blocks['analogy'],
            entry.path,
        )
    return entry.program[0], facts, rules, commands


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
        from .science.geology import validate as validate_geology

        validate_geology(ages, proof)
    if getattr(facts, 'has_biology', False):
        from .science.biology import validate as validate_biology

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
