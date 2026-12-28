"""
:mod:`modellang_core.science.chemistry` module.

Check neutral formulas, element conservation, and SI stoichiometry.
"""

from __future__ import annotations

import argparse
import csv
import re
from collections import Counter
from fractions import Fraction
from math import gcd, lcm
from pathlib import Path
from typing import TYPE_CHECKING

from .. import si
from ..commands import run_report
from ..lexical import ID
from ..source_syntax import Node

if TYPE_CHECKING:
    from ..modules import Module

# SECTION: CONSTANTS (1 of 2)


with (Path(__file__).resolve().parents[1] / 'elements.csv').open(
    encoding='utf8',
) as stream:
    ELEMENTS = {
        row['symbol']: (
            int(row['number']),
            row['name'],
            Fraction(row['weight']) if row['weight'] else None,
        )
        for row in csv.DictReader(stream)
    }

SUBSCRIPTS = str.maketrans('₀₁₂₃₄₅₆₇₈₉', '0123456789')


# !SECTION


# SECTION: PROTECTED FUNCTIONS (1 of 3)


def _integer(
    text: str,
) -> int:
    """
    Parse a positive multiplier, defaulting to one.

    Parameters
    ----------
    text : str
        Source text to interpret.

    Returns
    -------
    int
        Multiplier, with an empty suffix counting once.

    Raises
    ------
    ValueError
        If the multiplier is not a positive integer of at most six digits.
    """
    if not text:
        return 1
    if not re.fullmatch('[1-9][0-9]{0,5}', text):
        raise ValueError('counts must be positive integers with at most six digits')
    return int(text)


# !SECTION


# SECTION: FUNCTIONS (1 of 4)


def composition(
    formula: str,
) -> Counter[str]:
    """
    Count atoms across nested groups and hydrated components.

    Parameters
    ----------
    formula : str
        Chemical formula of the compound.

    Returns
    -------
    Counter
        Number of atoms per element.

    Raises
    ------
    ValueError
        If the formula contains invalid groups, symbols, or counts.
    """
    if not 1 <= len(formula) <= 256:
        raise ValueError('expected a formula of 1 to 256 characters')
    total: Counter[str] = Counter()
    for i, component in enumerate(formula.split('·')):
        multiplier = 1
        if i and (prefix := re.match('[0-9]+', component)):
            multiplier = _integer(prefix[0])
            component = component[prefix.end() :]
        tokens = re.findall(
            r'[A-Z][a-z]?|[0-9]+|.',
            component.translate(SUBSCRIPTS),
            re.S,
        )
        stack: list[tuple[Counter[str], str]] = []
        counts: Counter[str] = Counter()
        pos = 0
        while pos < len(tokens):
            token = tokens[pos]
            pos += 1
            if token in ('(', '['):
                if len(stack) >= 12:
                    raise ValueError('too many nested groups')
                stack.append((counts, ')' if token == '(' else ']'))
                counts = Counter()
                continue
            if token in (')', ']'):
                if not stack or token != stack[-1][1] or not counts:
                    raise ValueError('empty or mismatched formula group')
                group = counts
                counts, _ = stack.pop()
            elif token in ELEMENTS:
                group = Counter({token: 1})
            else:
                raise ValueError(f'unknown element or invalid formula token {token!r}')
            n = 1
            if pos < len(tokens) and tokens[pos].isdigit():
                n = _integer(tokens[pos])
                pos += 1
            for symbol, amount in group.items():
                counts[symbol] += amount * n
                if counts[symbol] > 10**9:
                    raise ValueError('atom count too large')
        if stack or not counts:
            raise ValueError('unclosed group or empty formula component')
        for symbol, amount in counts.items():
            total[symbol] += amount * multiplier
    return total


def molar_mass(
    formula: str,
) -> Fraction:
    """
    Calculate the formula mass in grams per mole.

    Parameters
    ----------
    formula : str
        Chemical formula of the compound.

    Returns
    -------
    Fraction
        Mass of one mole in grams.

    Raises
    ------
    ValueError
        If an element lacks a standard atomic weight.
    """
    counts = composition(formula)
    mass = Fraction()
    missing = []
    for symbol, count in counts.items():
        weight = ELEMENTS[symbol][2]
        if weight is None:
            missing.append(symbol)
        else:
            mass += weight * count
    if missing:
        raise ValueError('no standard atomic weight for ' + ', '.join(missing))
    return mass


# !SECTION


# SECTION: PROTECTED FUNCTIONS (2 of 3)


def _unit(
    unit: str,
) -> str:
    """
    Identify the base mass or amount unit.

    Parameters
    ----------
    unit : str
        Symbol or compound unit of measurement.

    Returns
    -------
    str
        Base symbol for mass or amount.

    Raises
    ------
    ValueError
        If the unit measures neither mass nor amount.
    """
    if unit not in ('g', 'kg', 'mol') and not any(
        unit == p + base for p in si.PREFIX for base in ('g', 'mol')
    ):
        raise ValueError(
            'expected an SI mass or amount unit such as g, kg, mg, mol or mmol',
        )
    return 'mol' if unit.endswith('mol') else 'g'


def _moles(
    value: str,
    unit: str,
    formula: str,
) -> Fraction:
    """
    Convert the input quantity to moles of the specified compound.

    Parameters
    ----------
    value : object
        Amount expressed in the input unit.
    unit : str
        Symbol or compound unit of measurement.
    formula : str
        Chemical formula of the compound.

    Returns
    -------
    Fraction
        Amount in moles.

    Raises
    ------
    ValueError
        If the quantity is negative.
    """
    composition(formula)
    base = _unit(unit)
    n = si.convert(value, unit, base)
    if n < 0:
        raise ValueError('mass and amount cannot be negative')
    return n if base == 'mol' else n / molar_mass(formula)


def _output(
    n: Fraction,
    unit: str,
    formula: str,
) -> Fraction:
    """
    Express a molar amount in the requested output unit.

    Parameters
    ----------
    n : Fraction
        Amount of the compound in moles.
    unit : str
        Requested output unit.
    formula : str
        Chemical formula of the compound.

    Returns
    -------
    Fraction
        Quantity in the requested unit.

    Raises
    ------
    ValueError
        If the unit or compound cannot be converted.
    """
    base = _unit(unit)
    return si.convert(n if base == 'mol' else n * molar_mass(formula), base, unit)


# !SECTION


# SECTION: FUNCTIONS (2 of 4)


def convert(
    value: str,
    unit: str,
    formula: str,
    target: str,
) -> Fraction:
    """
    Convert mass or amount using the compound's molar mass.

    Parameters
    ----------
    value : object
        Amount expressed in the input unit.
    unit : str
        Symbol or compound unit of measurement.
    formula : str
        Chemical formula of the compound.
    target : str
        Requested output unit.

    Returns
    -------
    Fraction
        Converted mass or substance amount.

    Raises
    ------
    ValueError
        If the amount is negative or the units cannot be converted.
    """
    composition(formula)
    if _unit(unit) == _unit(target):
        if si._number(value) < 0:
            raise ValueError('mass and amount cannot be negative')
        return si.convert(value, unit, target)
    return _output(_moles(value, unit, formula), target, formula)


# !SECTION


# SECTION: PROTECTED FUNCTIONS (3 of 3)


def _equation(
    text: str,
    *,
    solve: bool = False,
) -> list[dict[str, tuple[int, Counter[str]]]]:
    """
    Parse the two sides and their stoichiometric coefficients.

    Parameters
    ----------
    text : str
        Source text to interpret.
    solve : bool, optional
        Whether the coefficients are to be solved for.

    Returns
    -------
    list
        Reactant and product entries with coefficients.

    Raises
    ------
    ValueError
        If the reaction syntax or a coefficient is invalid.
    """
    if len(text) > 2048:
        raise ValueError('equation too long')
    sides = text.replace('→', '->').split('->')
    if len(sides) != 2:
        raise ValueError('expected one reaction arrow -> or →')
    result = []
    seen = set()
    for side in sides:
        species = {}
        for raw in side.split('+'):
            match = re.fullmatch(r'([0-9]*)\s*([^\s]+)', raw.strip())
            if not match:
                raise ValueError('expected a chemical formula on each side of + and ->')
            coefficient, formula = match.groups()
            if solve and coefficient:
                raise ValueError('omit coefficients when balancing')
            formula = formula.translate(SUBSCRIPTS)
            if formula in seen:
                raise ValueError(
                    f'repeated species {formula}, use a single net equation',
                )
            seen.add(formula)
            if len(seen) > 32:
                raise ValueError('too many species')
            species[formula] = (_integer(coefficient), composition(formula))
        result.append(species)
    return result


def _totals(
    side: dict[str, tuple[int, Counter[str]]],
) -> Counter[str]:
    """
    Sum element counts across one side of a reaction.

    Parameters
    ----------
    side : sequence
        Compounds and coefficients on one side of the reaction.

    Returns
    -------
    dict
        Total count for each element.
    """
    totals: Counter[str] = Counter()
    for k, counts in side.values():
        for s, n in counts.items():
            totals[s] += k * n
    return totals


def _checked(
    text: str,
) -> tuple[
    dict[str, tuple[int, Counter[str]]],
    dict[str, tuple[int, Counter[str]]],
    Counter[str],
]:
    """
    Check conservation and return both sides with their totals.

    Parameters
    ----------
    text : str
        Source text to interpret.

    Returns
    -------
    tuple
        Reactants, products, and conserved element totals.

    Raises
    ------
    ValueError
        If the two sides have different element counts.
    """
    left, right = _equation(text)
    a, b = _totals(left), _totals(right)
    diff = [f'{s} {a[s]} → {b[s]}' for s in sorted(a.keys() | b.keys()) if a[s] != b[s]]
    if diff:
        raise ValueError('unbalanced equation · ' + ', '.join(diff))
    return left, right, a


# !SECTION


# SECTION: FUNCTIONS (3 of 4)


def balance(
    text: str,
) -> str:
    """
    Balance a reaction with the smallest positive integer ratio.

    Parameters
    ----------
    text : str
        Source text to interpret.

    Returns
    -------
    str
        Balanced equation with integral coefficients.

    Raises
    ------
    ValueError
        If no unique positive balance exists.
    """
    from sympy import Matrix

    left, right = _equation(text, solve=True)
    elements = sorted(_totals(left).keys() | _totals(right).keys())
    rows = [
        [
            counts[s] * sign
            for side, sign in ((left, 1), (right, -1))
            for _, counts in side.values()
        ]
        for s in elements
    ]
    basis = Matrix(rows).nullspace()
    if not basis:
        raise ValueError('no nonzero balance exists')
    if len(basis) > 1:
        raise ValueError('no unique coefficient ratio')
    vector = basis[0]
    scale = lcm(*(int(v.q) for v in vector))
    nums = [int(v * scale) for v in vector]
    if min(nums) <= 0:
        raise ValueError('no strictly positive balance exists')
    divisor = gcd(*nums)
    coeff = iter(n // divisor for n in nums)

    def term(
        formula: str,
    ) -> str:
        """
        Format a compound with its balanced coefficient.

        Parameters
        ----------
        formula : str
            Chemical formula of the compound.

        Returns
        -------
        str
            Formula prefixed by its coefficient when greater than one.
        """
        n = next(coeff)
        return (f'{n} ' if n != 1 else '') + formula

    equation = ' -> '.join(' + '.join(map(term, side)) for side in (left, right))
    _checked(equation)
    return equation


def stoich(
    value: str,
    unit: str,
    reactant: str,
    target: str,
    product: str,
    equation: str,
) -> Fraction:
    """
    Calculate the product quantity from the reactant amount.

    Parameters
    ----------
    value : object
        Amount expressed in the input unit.
    unit : str
        Symbol or compound unit of measurement.
    reactant : str
        Formula of the starting material.
    target : str
        Requested output unit.
    product : str
        Formula of the resulting compound.
    equation : str
        Reaction or equation to check.

    Returns
    -------
    Fraction
        Product amount in the target unit.

    Raises
    ------
    ValueError
        If the compounds do not occur on the required sides.
    """
    left, right, _ = _checked(equation)
    reactant = reactant.translate(SUBSCRIPTS)
    product = product.translate(SUBSCRIPTS)
    if reactant not in left or product not in right:
        raise ValueError('expected a reactant on the left and a product on the right')
    ratio = Fraction(right[product][0], left[reactant][0])
    return _output(_moles(value, unit, reactant) * ratio, target, product)


def describe(
    counts: Counter[str],
) -> str:
    """
    Format elemental counts in symbol order.

    Parameters
    ----------
    counts : dict
        Atom counts by element symbol.

    Returns
    -------
    str
        Comma-separated element counts.
    """
    return ', '.join(f'{symbol}={n}' for symbol, n in counts.items())


# !SECTION


# SECTION: CONSTANTS (2 of 2)


USAGE = {
    'count': 'FORMULA',
    'molar-mass': 'FORMULA',
    'convert': 'VALUE UNIT of FORMULA to UNIT',
    'check': 'EQUATION',
    'balance': 'EQUATION',
    'stoich': 'VALUE UNIT of REACTANT to UNIT of PRODUCT in EQUATION',
}


# !SECTION


# SECTION: FUNCTIONS (4 of 4)


def evaluate(
    op: str,
    line: str,
) -> str:
    """
    Evaluate a chemistry operation and format its result.

    Parameters
    ----------
    op : str
        Operation or operator to apply.
    line : str
        Input line to interpret.

    Returns
    -------
    str
        Formatted result with units when applicable.

    Raises
    ------
    ValueError
        If the arguments do not match the requested operation.
    """
    parts = line.split()
    if op == 'count' and len(parts) == 1:
        return describe(composition(parts[0]))
    if op == 'molar-mass' and len(parts) == 1:
        return '≈ ' + si.display(molar_mass(parts[0])) + ' g/mol'
    if op == 'check':
        return 'BALANCED · ' + describe(_checked(line)[2])
    if op == 'balance':
        return balance(line)
    if op == 'convert' and len(parts) == 6 and parts[2] == 'of' and parts[4] == 'to':
        value, unit, _, formula, _, target = parts
        result = convert(value, unit, formula, target)
        sign = '≈ ' if _unit(unit) != _unit(target) else ''
        return sign + si.display(result) + ' ' + target
    if op == 'stoich' and len(parts) >= 10 and parts[2:9:2] == ['of', 'to', 'of', 'in']:
        value, unit, _, reactant, _, target, _, product, _, equation = line.split(
            maxsplit=9,
        )
        result = stoich(value, unit, reactant, target, product, equation)
        sign = '≈ ' if 'g' in (_unit(unit), _unit(target)) else ''
        return sign + si.display(result) + ' ' + target + ' of ' + product
    if op in USAGE:
        raise ValueError('expected ' + op + ' ' + USAGE[op])
    raise ValueError('use count, molar-mass, convert, check, balance or stoich')


def command(
    argv: list[str],
) -> int:
    """
    Run the chemistry command.

    Parameters
    ----------
    argv : list[str]
        Command-line arguments following the command name.

    Returns
    -------
    int
        Process exit status, with zero indicating success.
    """
    parser = argparse.ArgumentParser(
        prog='model chemistry',
        description='Count atoms, check conservation and calculate molar quantities.',
    )
    commands = parser.add_subparsers(dest='operation', required=True)
    for name, usage in USAGE.items():
        sub = commands.add_parser(name, help=usage, usage='%(prog)s [-h] ' + usage)
        sub.add_argument('terms', nargs='+', metavar='ARG', help=usage)
    return run_report(
        parser,
        argv,
        lambda args: evaluate(args.operation, ' '.join(args.terms)),
        error_status=1,
    )


def read_block(
    module: Module,
    node: Node,
) -> dict[str, str]:
    """
    Validate named compounds and expose them through the imported ontology.

    Parameters
    ----------
    module : Module
        Module whose declarations are in scope.
    node : Node
        Parsed declaration with its source location.

    Returns
    -------
    dict
        Named formulas and calculation records.
    """
    results = {}
    standard = Path(__file__).resolve().parents[1] / 'stdlib' / 'chemistry.model'
    alias = next(
        (name for name, dep in module.imports.items() if dep.path == standard),
        None,
    )
    facts = module.program[1]
    sections = list(node.mapping())
    equations = {
        k: v
        for section, _, part in sections
        if section == 'equations'
        for k, v, _ in part.mapping()
    }
    for section, _, part in sections:
        part.check(
            section in ('formulas', 'equations', 'calculations'),
            'expected formulas, equations or calculations',
        )
        for label, value, row in part.mapping():
            row.check(
                re.fullmatch(ID, label) and value,
                'expected NAME: value',
            )
            row.check(label not in results, 'duplicate chemistry label')
            try:
                if section == 'formulas':
                    counts = composition(value)
                    results[label] = value + ' · ' + describe(counts)
                    if alias:
                        kind = 'Compound' if len(counts) > 1 else 'ElementalSubstance'
                        source = f'formula line {row.line}'
                        facts['isa', label, alias + '.' + kind] = source
                        facts[
                            alias + '.atomCount',
                            label,
                            str(sum(counts.values())),
                        ] = source
                        for symbol in counts:
                            facts[
                                alias + '.containsElement',
                                label,
                                alias + '.' + ELEMENTS[symbol][1],
                            ] = source
                elif section == 'equations':
                    results[label] = evaluate('check', value)
                else:
                    op, _, args = value.partition(' ')
                    if op == 'stoich':
                        terms, sep, ref = args.rpartition(' in ')
                        if sep and ref in equations:
                            args = terms + sep + equations[ref]
                    results[label] = evaluate(op, args)
            except ValueError as exc:
                row.fail(f'{label}: {exc}')
    return results


# !SECTION
