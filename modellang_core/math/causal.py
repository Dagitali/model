"""
:mod:`modellang_core.math.causal` module.

Finite binary causal DAGs with exact intervention and parent adjustment.
"""

from __future__ import annotations

import argparse
import json
import re
from collections.abc import Iterator
from fractions import Fraction
from graphlib import CycleError, TopologicalSorter
from itertools import product
from typing import TYPE_CHECKING, Any, TypedDict

from ..commands import file_operations, run_report
from ..kernel import require
from ..language.source import Node
from ..lexical import ID
from ..numeric_syntax import number

if TYPE_CHECKING:
    from ..logic.horn import Program

# SECTION: PROTECTED CLASSES


class _Variable(TypedDict):
    """Keep parent order aligned with the bits in the probability table."""

    parents: list[str]
    table: dict[str, str]


# !SECTION


# SECTION: FUNCTIONS


def adjust(
    graph: dict[str, Any],
    x: str,
    y: str,
    bit: int,
) -> tuple[Fraction, dict[str, Any]]:
    """
    Standardize over the measured parents of the treatment.

    Parameters
    ----------
    graph : dict
        Causal relationships and conditional probabilities.
    x : str
        Treatment variable.
    y : str
        Outcome variable.
    bit : int
        Treatment value under consideration.

    Returns
    -------
    tuple
        Adjusted probability and treatment metadata.
    """
    parents = graph['variables'][x]['parents']
    require(
        not set(parents).intersection(graph['hidden']),
        'parent adjustment unavailable with hidden treatment parents',
    )
    groups: dict[str, list[Fraction]] = {}
    for row, p in worlds(graph, {}):
        key = ''.join(str(row[v]) for v in parents)
        group = groups.setdefault(key, [Fraction(0) for _ in range(3)])
        group[0] += p
        if row[x] == bit:
            group[1] += p
            if row[y]:
                group[2] += p
    value = Fraction(0)
    strata = []
    for key, (weight, support, joint) in groups.items():
        require(
            support > 0,
            f'no observational support for {x}={bit} in parent stratum {key or 'all'}',
        )
        value += weight * joint / support
        strata.append(
            dict(bits=key, weight=str(weight), conditional=str(joint / support)),
        )
    predicted, _ = distribution(graph, y, {}, {x: bit})
    require(value == predicted, 'adjustment and intervention disagree')
    return value, dict(
        treatment=x,
        level=bit,
        parents=parents,
        strata=strata,
        interventional=str(predicted),
    )


def collect(
    block: Node,
) -> dict[str, dict[str, Any]]:
    """
    Parse binary causal graphs and conditional probabilities.

    Parameters
    ----------
    block : Node
        Root of the indented declarations to read.

    Returns
    -------
    dict
        Conditional probability tables by graph.

    Raises
    ------
    ValueError
        If a declaration, probability table, or dependency is invalid.
    """
    graphs = {}
    for name, _, node in block.mapping():
        node.check(re.fullmatch(ID, name), 'expected graph identifier')
        fields = {k: (v, n) for k, v, n in node.mapping()}
        expected = 'expected variables and optional source and hidden'
        for key, (_, field) in fields.items():
            field.check(
                key in {'variables', 'source', 'hidden'},
                expected,
            )
        node.check('variables' in fields, expected)
        declarations: dict[str, Node] = {}
        variables: dict[str, _Variable] = {}
        for header, value, row in fields['variables'][1].mapping():
            variable, sep, tail = header.partition(' given ')
            parents = [s.strip() for s in tail.split(',')] if sep else []
            row.check(
                re.fullmatch(ID, variable) and variable not in variables,
                'invalid or duplicate variable ' + variable,
            )
            row.check(
                len(set(parents)) == len(parents)
                and all(re.fullmatch(ID, x) for x in parents),
                'invalid or duplicate parent',
            )
            row.check(len(parents) < 12, 'at most 11 parents')

            if parents:
                table = {}
                for bits, v, line in row.mapping():
                    line.check(
                        re.fullmatch('[01]+', bits) and len(bits) == len(parents),
                        'expected one bit per parent',
                    )
                    with line.locate_errors():
                        table[bits] = str(number(v, True))
                row.check(
                    len(table) == 2 ** len(parents),
                    'incomplete conditional table for ' + variable,
                )
            else:
                row.check(value, 'expected root probability')
                with row.locate_errors():
                    table = {'': str(number(value, True))}
            declarations[variable] = row
            variables[variable] = {'parents': parents, 'table': table}
            row.check(len(variables) <= 12, 'at most 12 binary variables per graph')
        dependencies = {k: v['parents'] for k, v in variables.items()}
        for variable, parents in dependencies.items():
            for parent in parents:
                declarations[variable].check(
                    parent in variables,
                    'unknown parent ' + parent,
                )
        try:
            order = list(TopologicalSorter(dependencies).static_order())
        except CycleError as exc:
            cycle = exc.args[1]
            # The last declaration in source order completes this cycle.
            last = max((declarations[key] for key in cycle), key=lambda n: n.line)
            last.fail('causal cycle ' + ' -> '.join(cycle))
        hidden = []
        if 'hidden' in fields:
            text, row = fields['hidden']
            row.check(
                text.startswith('[') and text.endswith(']'),
                'expected hidden: [NAME, ...]',
            )
            hidden = [s.strip() for s in text[1:-1].split(',')]
            row.check(
                len(set(hidden)) == len(hidden) and set(hidden) <= variables.keys(),
                'invalid hidden variables',
            )
        if 'source' in fields:
            source, field = fields['source']
            field.check(source, 'expected inline source')
        graphs[name] = dict(
            variables=variables,
            order=order,
            hidden=hidden,
            source=fields.get('source', ('',))[0],
        )
    return graphs


def command(
    argv: list[str],
) -> int:
    """
    Run the causal command.

    Parameters
    ----------
    argv : list[str]
        Command-line arguments following the command name.

    Returns
    -------
    int
        Process exit status, with zero indicating success.
    """
    from ..language.validation import checked_file

    parser = argparse.ArgumentParser(
        prog='model causal',
        description='Inspect finite causal graphs and compute exact effects.',
    )
    operations = file_operations(
        parser,
        report='list graph edges and evaluations',
        query=(
            'OUTCOME [given CONDITION, ...]. Use NAME, not NAME, do(NAME), '
            'or do(not NAME). Assign each variable at most once.'
        ),
        adjusted='OUTCOME given [not] TREATMENT',
        effect='TREATMENT on OUTCOME',
    )
    for name in ('query', 'adjusted', 'effect'):
        operations[name].add_argument('terms', action='append', metavar='graph')
        operations[name].add_argument(
            'terms',
            action='extend',
            nargs='+',
            metavar='expression',
        )
    return run_report(
        parser,
        argv,
        lambda args: describe(checked_file(args.file), [args.op, *args.terms]),
    )


def describe(
    program: Program,
    args: list[str],
) -> str:
    """
    Present causal graph details or a calculated result.

    Parameters
    ----------
    program : Program
        Parsed ontology, facts, rules, and commands.
    args : list of str
        Operands in the order supplied by the caller.

    Returns
    -------
    str
        Graph inventory or result with evidence.
    """
    schema = getattr(program[1], 'schema', {})
    data = schema.get('probability', {}).get(schema.get('namespace'), {})
    graphs = data.get('causal', {})
    require(graphs, 'load a file with causal graphs')
    if args == ['report']:
        rows = []
        for name, graph in graphs.items():
            rows.append(f'{name} — ' + ', '.join(graph['order']))
            if graph['source']:
                rows.append('  source ' + graph['source'])
            for x, v in graph['variables'].items():
                rows.extend(f'  {parent} → {x}' for parent in v['parents'])
            if graph['hidden']:
                rows.append('  hidden ' + ', '.join(graph['hidden']))
        for label, item in data['evaluations'].items():
            if item['method'] == 'exact causal inference':
                rows.append(f'{label} = {item['value']}')
        return '\n'.join(rows)
    require(
        len(args) >= 3 and args[0] in ('query', 'adjusted', 'effect'),
        'expected report, query, adjusted or effect',
    )
    result, trace = evaluate(
        graphs,
        'causal' if args[0] == 'query' else args[0],
        args[1] + ', ' + ' '.join(args[2:]),
    )
    return str(result) + '\n' + json.dumps(trace, ensure_ascii=False)


def distribution(
    graph: dict[str, Any],
    outcome: str,
    observations: dict[str, int],
    interventions: dict[str, int],
) -> tuple[Fraction, dict[str, Any]]:
    """
    Compute an outcome probability and its conditioning evidence.

    Parameters
    ----------
    graph : dict
        Causal relationships and conditional probabilities.
    outcome : str
        Event whose probability is requested.
    observations : dict
        Observed binary values indexed by variable name.
    interventions : dict
        Values fixed by the intervention.

    Returns
    -------
    tuple
        Conditional probability and supporting calculation.

    Raises
    ------
    ValueError
        If the observed evidence has zero probability.
    """
    total = joint = Fraction(0)
    for row, p in worlds(graph, interventions):
        if all(row[x] == bit for x, bit in observations.items()):
            total += p
            if row[outcome]:
                joint += p
    require(total > 0, 'conditioning event has zero probability')
    return joint / total, dict(
        observed=observations,
        intervened=interventions,
        joint=str(joint),
        evidence=str(total),
    )


def evaluate(
    graphs: dict[str, dict[str, Any]],
    fn: str,
    arg: str,
) -> tuple[Fraction, dict[str, Any]]:
    """
    Evaluate a causal query and collect its calculation trace.

    Parameters
    ----------
    graphs : dict
        Causal models indexed by name.
    fn : str
        Name of the requested calculation.
    arg : str
        Argument following the operation name.

    Returns
    -------
    tuple
        Calculated value and its trace.
    """
    name, sep, expression = arg.partition(',')
    name = name.strip()
    require(
        sep and name in graphs,
        'expected a declared causal graph followed by a comma',
    )
    graph = graphs[name]

    def literal(
        s: str,
    ) -> tuple[str, int]:
        """
        Split a signed observation into its variable and truth value.

        Parameters
        ----------
        s : str
            Source text to interpret.

        Returns
        -------
        tuple
            Variable name and binary value.
        """
        bit = int(not s.startswith('not '))
        return variable(s.removeprefix('not ')), bit

    def variable(
        x: str,
    ) -> str:
        """
        Validate the name of a graph variable.

        Parameters
        ----------
        x : str
            Candidate variable name.

        Returns
        -------
        str
            Validated variable identifier.
        """
        require(x in graph['variables'], 'unknown causal variable ' + x)
        require(x not in graph['hidden'], 'cannot query hidden variable ' + x)
        return x

    trace = dict(graph=name, source=graph['source'], operation=fn)
    if fn == 'effect':
        x, sep, y = expression.strip().partition(' on ')
        require(sep and x != y, 'expected distinct TREATMENT on OUTCOME')
        variable(x)
        variable(y)
        high, one = adjust(graph, x, y, 1)
        low, zero = adjust(graph, x, y, 0)
        trace.update(outcome=y, treated=one, untreated=zero)
        result = high - low
    else:
        y, sep, conditions = expression.strip().partition(' given ')
        y = variable(y)
        observed: dict[str, int] = {}
        forced: dict[str, int] = {}
        if sep:
            for term in conditions.split(','):
                term = term.strip()
                m = re.fullmatch(r'do\((.+)\)', term)
                x, bit = literal(m[1] if m else term)
                require(
                    x not in observed and x not in forced,
                    'repeated assignment to ' + x,
                )
                (forced if m else observed)[x] = bit
        if fn == 'adjusted':
            require(
                len(observed) == 1 and not forced and y not in observed,
                'expected OUTCOME given [not] TREATMENT',
            )
            x, bit = next(iter(observed.items()))
            result, details = adjust(graph, x, y, bit)
        else:
            result, details = distribution(graph, y, observed, forced)
        trace.update(outcome=y, **details)
    trace['value'] = str(result)
    return result, trace


def worlds(
    graph: dict[str, Any],
    interventions: dict[str, int],
) -> Iterator[tuple[dict[str, int], Fraction]]:
    """
    Enumerate assignments and masses after applying interventions.

    Parameters
    ----------
    graph : dict
        Causal relationships and conditional probabilities.
    interventions : dict
        Values fixed by the intervention.

    Yields
    ------
    tuple
        Assignment and exact probability mass.
    """
    names = graph['order']
    factors = []
    for x in names:
        if x in interventions:
            continue
        variable = graph['variables'][x]
        table = {k: Fraction(p) for k, p in variable['table'].items()}
        factors.append((x, variable['parents'], table))
    for bits in product(
        *[(interventions[x],) if x in interventions else (0, 1) for x in names],
    ):
        row = dict(zip(names, bits, strict=False))
        mass = Fraction(1)
        for x, parents, table in factors:
            p = table[''.join(str(row[parent]) for parent in parents)]
            mass *= p if row[x] else 1 - p
            if not mass:
                break
        if mass:
            yield row, mass


# !SECTION
