"""
:mod:`modellang_core.cli.inspection` module.

Inspect checked declarations, references, and proof inputs offline.
"""

import argparse
import json
import sys
from dataclasses import asdict
from fractions import Fraction
from importlib.util import find_spec
from pathlib import Path
from typing import Any

from ..editor.workspace import Workspace
from ..language.introspection import grammar, operators
from ..language.records import Facts, Module
from ..language.source import SOURCE_VERSION
from ..language.validation import prepare
from ..logic.formulas import Parser
from ..logic.truth_tables import DEFAULT_MAX_ROWS
from ..math.expressions.structures import Table, show
from ..ontology.standard_library import STANDARD_LEVELS, search
from ..reasoning.routing import ENGINES
from ..science.si import dimension
from ..verification.certificates import certificate
from .arguments import parse_arguments

# SECTION: PROTECTED FUNCTIONS


def _declarations(
    workspace: Workspace,
    root: Module,
) -> list[dict[str, Any]]:
    """
    Read editor declarations and checked signatures in direct scope.

    Parameters
    ----------
    workspace : Workspace
        Editor index including the entry file and its direct imports.
    root : Module
        Validated entry module.

    Returns
    -------
    list
        Symbols with qualified names, source locations, and label forms.
    """
    rows = []
    for alias, module in [('', root), *root.imports.items()]:
        if module.path is None:
            continue
        doc = workspace.doc(module.path)
        for name, (kind, line, _, _) in doc.symbols.items():
            if kind == 'imports':
                continue
            full = f'{module.namespace}.{name}'
            labels = getattr(module, 'labels', {}).get(name, {})
            row: dict[str, Any] = dict(
                name=full,
                reference=f'{alias}.{name}' if alias else name,
                kind=module.symbols.get(name, kind),
                labels=labels,
                path=str(module.path),
                line=line + 1,
                declaration=_definition(doc.lines, line),
            )
            value = getattr(module, 'values', {}).get(full)
            if isinstance(value, Table) and value.function:
                row.update(
                    inputs=[show(value.domain)],
                    output=show(value.codomain),
                    constraints=dict(total=True),
                )
            elif full in module.predicate_types:
                row.update(inputs=module.predicate_types[full], output='Boolean')
            elif full in module.signatures:
                sig = module.signatures[full]
                row.update(
                    inputs=[sig.domain, sig.range],
                    output='Boolean',
                    constraints=asdict(sig),
                )
            elif row['kind'] == 'class':
                row.update(inputs=['Individual'], output='Boolean')
            rows.append(row)
    return rows


def _definition(
    lines: list[str],
    start: int,
) -> str:
    """
    Include the indented body of a declaration.

    Parameters
    ----------
    lines : list
        Editor document lines.
    start : int
        Zero-based declaration line.

    Returns
    -------
    str
        Declaration through its last child.
    """
    line = lines[start]
    depth = len(line) - len(line.lstrip())
    end = start + 1
    while end < len(lines):
        child = lines[end]
        if child.strip() and len(child) - len(child.lstrip()) <= depth:
            break
        end += 1
    return '\n'.join(item[depth:] for item in lines[start:end]).rstrip()


def _lookup(
    action: str,
    query: str,
    root: Module,
) -> object:
    """
    Resolve one spelling or list all matching declarations.

    Parameters
    ----------
    action : str
        Requested symbol operation.
    query : str
        Qualified identifier, name, or vocabulary label.
    root : Module
        Validated entry module.

    Returns
    -------
    object
        Matching declarations or editor reference locations.

    Raises
    ------
    ValueError
        If a single declaration cannot be selected.
    """
    workspace = Workspace()
    for module in [root, *root.imports.values()]:
        if module.path:
            workspace.buffers[module.path] = module.source
    needle = query.casefold()
    matches = {}
    for row in _declarations(workspace, root):
        name = row['name']
        forms = [
            name,
            row['reference'],
            name.rsplit('.', 1)[-1],
            *(v for group in row['labels'].values() for v in group),
        ]
        if action == 'find':
            hit = any(needle in x.casefold() for x in [*forms, row['declaration']])
        else:
            hit = any(needle == x.casefold() for x in forms)
        if hit:
            matches[name] = row
    if action == 'find':
        return list(matches.values())
    if not matches:
        raise ValueError(f'unknown symbol {query!r}')
    if len(matches) > 1:
        raise ValueError(
            f'ambiguous symbol {query!r}; qualify with ' + ', '.join(sorted(matches)),
        )
    row = next(iter(matches.values()))
    if action == 'references':
        owner = workspace.doc(Path(row['path']))
        row['references'] = list(
            workspace.occurrences(owner, row['name'].rsplit('.', 1)[-1], include=False),
        )
    if action == 'signature' and 'inputs' not in row:
        raise ValueError(f'no supported signature for {query!r}')
    return row


def _query(
    args: argparse.Namespace,
) -> object:
    """
    Dispatch a read-only query against installed metadata or a source.

    Parameters
    ----------
    args : argparse.Namespace
        Validated command options.

    Returns
    -------
    object
        Serializable query result or the requested grammar.

    Raises
    ------
    ValueError
        If a query exceeds the supported fragment.
    """
    action = args.action
    if action == 'grammar':
        return grammar(args.header)
    if action == 'capabilities':
        return dict(
            engines=ENGINES,
            max_rows=DEFAULT_MAX_ROWS,
            z3=find_spec('z3') is not None,
            sympy=find_spec('sympy') is not None,
        )
    if action == 'operators':
        return operators(args.query)
    if action == 'map' and not args.file:
        return dict(
            modules=sorted(STANDARD_LEVELS),
            namespaces={term.module: term.namespace for term in search('')},
        )
    query = args.query
    if not args.file:
        if action == 'signature':
            return operators(query)[0]
        if action == 'type':
            dims = dimension(query)
            return dict(
                expression=query,
                dimension=dims,
                type={'m': 'Length', 'm^2': 'Area', 'm^3': 'Volume'}.get(
                    dims,
                    'Quantity',
                ),
            )
        if action == 'show':
            return asdict(search(query, define=True)[0])
        return [asdict(t) for t in search(query)]
    path = Path(args.file).resolve()
    prepared = prepare(path.read_text(encoding='utf8'), path)
    ontology, facts, _, _ = prepared.program
    root = getattr(facts, 'module', None)
    if action == 'dependencies':
        payload = certificate(prepared.program)['payload']
        if query:
            claims = [
                c
                for c in payload['claims']
                if c['name'] == query or c['name'].endswith('.' + query)
            ]
            if len(claims) != 1:
                raise ValueError(f'expected one certificate claim for {query!r}')
            payload['claims'] = claims
        for claim in payload['claims']:
            claim['support'] = _support(payload, claim)
        return payload
    if root is None or not isinstance(facts, Facts):
        raise ValueError('symbol inspection requires explicit declarations')
    if action == 'map':
        return dict(
            ontology=ontology,
            namespace=root.namespace,
            modules=[
                dict(alias=a, namespace=m.namespace, path=str(m.path))
                for a, m in root.imports.items()
            ],
        )
    if action == 'type':
        try:
            Parser(query, root, facts.signatures).parse()
        except ValueError:
            if root.symbols.get(query.partition('(')[0].strip()) in {
                'formula predicate',
                'predicate',
                'class',
                'proposition',
            }:
                raise
            from ..math.expressions import Expression
            from ..math.expressions.evaluation import evaluate

            value = evaluate(Expression(query, root).parse(), facts.math_values)
            kind = {
                Fraction: 'Rational',
                bool: 'Boolean',
                frozenset: 'Set',
                tuple: 'Tuple',
            }.get(type(value))
            if kind is None:
                raise ValueError('unsupported expression type') from None
            return dict(expression=query, type=kind)
        return dict(expression=query, type='Boolean')
    return _lookup(action, query, root)


def _support(
    payload: dict[str, Any],
    claim: dict[str, Any],
) -> dict[str, Any]:
    """
    Walk verified parent indices back to the premises of one conclusion.

    Parameters
    ----------
    payload : dict
        Replayed Horn or deduction payload.
    claim : dict
        One goal and its derivation.

    Returns
    -------
    dict
        Used premises and rule labels in certificate order.
    """
    if 'axioms' in payload:
        premises = payload['axioms']
        formulas = [formula for _, formula in premises]
    else:
        premises = [*payload['facts'], *claim['given']]
        formulas = premises.copy()
    steps = claim['steps']
    formulas.extend(step[2] for step in steps)
    needed = {formulas.index(claim['goal'])}
    for index in reversed(range(len(steps))):
        if len(premises) + index in needed:
            needed.update(steps[index][1])
    return dict(
        premises=[item for i, item in enumerate(premises) if i in needed],
        rules=[step[0] for i, step in enumerate(steps, len(premises)) if i in needed],
    )


# !SECTION


# SECTION: FUNCTIONS


def command(
    argv: list[str],
) -> int:
    """
    Parse an offline inspection command and print its result.

    Parameters
    ----------
    argv : list
        Command name and arguments.

    Returns
    -------
    int
        Zero on success or two for a rejected request.
    """
    action = argv[0]
    parser = argparse.ArgumentParser(prog='model ' + action)
    parser.set_defaults(action=action, file=None, query=None)
    parser.add_argument('--json', action='store_true')
    if action == 'grammar':
        parser.add_argument('--header', '--version', default=SOURCE_VERSION)
    elif action in {'map', 'dependencies'}:
        parser.add_argument('file', nargs='?' if action == 'map' else None)
        if action == 'dependencies':
            parser.add_argument('query', nargs='?', metavar='CLAIM')
    elif action == 'operators':
        parser.add_argument('query', nargs='?')
    elif action != 'capabilities':
        parser.add_argument('file', nargs=None if action == 'references' else '?')
        parser.add_argument('query')
    tokens = argv[1:]
    if action in {'signature', 'operators'} and '->' in tokens and '--' not in tokens:
        tokens = [token for token in tokens if token != '->'] + ['--', '->']
    args = parse_arguments(parser, tokens)
    if isinstance(args, int):
        return args
    try:
        result = _query(args)
    except (ValueError, OSError, ArithmeticError) as exc:
        if args.json:
            print(json.dumps(dict(status='ERROR', message=str(exc))))
        else:
            print(str(exc), file=sys.stderr)
        return 2
    if action == 'grammar':
        if not args.json:
            print(result, end='')
            return 0
        result = dict(header=args.header, format='EBNF', grammar=result)
    print(json.dumps(result, ensure_ascii=False, indent=None if args.json else 2))
    return 0


# !SECTION
