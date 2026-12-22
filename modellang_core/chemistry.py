"""Neutral formulas, element conservation and SI stoichiometry."""

import argparse
import csv
import re
import sys
from collections import Counter
from fractions import Fraction
from math import gcd, lcm
from pathlib import Path

from . import si

with Path(__file__).with_name('elements.csv').open(encoding='utf8') as stream:
    ELEMENTS = {
        row['symbol']: (
            int(row['number']),
            row['name'],
            Fraction(row['weight']) if row['weight'] else None,
        )
        for row in csv.DictReader(stream)
    }

SUBSCRIPTS = str.maketrans('₀₁₂₃₄₅₆₇₈₉', '0123456789')


def _integer(
    text,
):
    if not text:
        return 1
    if not re.fullmatch('[1-9][0-9]{0,5}', text):
        raise ValueError('counts must be positive integers with at most six digits')
    return int(text)


def composition(
    formula,
):
    """Count atoms in nested groups and dot-separated hydrate components."""
    if not 1 <= len(formula) <= 256:
        raise ValueError('expected a formula of 1 to 256 characters')
    total = Counter()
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
        stack = []
        counts = Counter()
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
                group = {token: 1}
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
    formula,
):
    counts = composition(formula)
    missing = [s for s in counts if ELEMENTS[s][2] is None]
    if missing:
        raise ValueError('no standard atomic weight for ' + ', '.join(missing))
    return sum(ELEMENTS[s][2] * n for s, n in counts.items())


def _unit(
    unit,
):
    if unit not in ('g', 'kg', 'mol') and not any(
        unit == p + base for p in si.PREFIX for base in ('g', 'mol')
    ):
        raise ValueError(
            'expected an SI mass or amount unit such as g, kg, mg, mol or mmol',
        )
    return 'mol' if unit.endswith('mol') else 'g'


def _moles(
    value,
    unit,
    formula,
):
    composition(formula)
    base = _unit(unit)
    n = si.convert(value, unit, base)
    if n < 0:
        raise ValueError('mass and amount cannot be negative')
    return n if base == 'mol' else n / molar_mass(formula)


def _output(
    n,
    unit,
    formula,
):
    base = _unit(unit)
    return si.convert(n if base == 'mol' else n * molar_mass(formula), base, unit)


def convert(
    value,
    unit,
    formula,
    target,
):
    composition(formula)
    if _unit(unit) == _unit(target):
        if si._number(value) < 0:
            raise ValueError('mass and amount cannot be negative')
        return si.convert(value, unit, target)
    return _output(_moles(value, unit, formula), target, formula)


def _equation(
    text,
    *,
    solve=False,
):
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
    side,
):
    totals = Counter()
    for k, counts in side.values():
        for s, n in counts.items():
            totals[s] += k * n
    return totals


def _checked(
    text,
):
    left, right = _equation(text)
    a, b = _totals(left), _totals(right)
    diff = [f'{s} {a[s]} → {b[s]}' for s in sorted(a.keys() | b.keys()) if a[s] != b[s]]
    if diff:
        raise ValueError('unbalanced equation · ' + ', '.join(diff))
    return left, right, a


def balance(
    text,
):
    """Return the unique positive coefficient ratio in lowest terms."""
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
        formula,
    ):
        n = next(coeff)
        return (f'{n} ' if n != 1 else '') + formula

    equation = ' -> '.join(' + '.join(map(term, side)) for side in (left, right))
    _checked(equation)
    return equation


def stoich(
    value,
    unit,
    reactant,
    target,
    product,
    equation,
):
    left, right, _ = _checked(equation)
    reactant = reactant.translate(SUBSCRIPTS)
    product = product.translate(SUBSCRIPTS)
    if reactant not in left or product not in right:
        raise ValueError('expected a reactant on the left and a product on the right')
    ratio = Fraction(right[product][0], left[reactant][0])
    return _output(_moles(value, unit, reactant) * ratio, target, product)


def describe(
    counts,
):
    return ', '.join(f'{symbol}={n}' for symbol, n in counts.items())


USAGE = {
    'count': 'FORMULA',
    'molar-mass': 'FORMULA',
    'convert': 'VALUE UNIT of FORMULA to UNIT',
    'check': 'EQUATION',
    'balance': 'EQUATION',
    'stoich': 'VALUE UNIT of REACTANT to UNIT of PRODUCT in EQUATION',
}


def evaluate(
    op,
    line,
):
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
    argv,
):
    parser = argparse.ArgumentParser(
        prog='model chemistry',
        description='Count atoms, check conservation and calculate molar quantities.',
    )
    commands = parser.add_subparsers(dest='operation', required=True)
    for name, usage in USAGE.items():
        sub = commands.add_parser(name, help=usage, usage='%(prog)s [-h] ' + usage)
        sub.add_argument('terms', nargs='+', metavar='ARG', help=usage)
    try:
        ns = parser.parse_args(argv)
        print(evaluate(ns.operation, ' '.join(ns.terms)))
    except SystemExit as exc:
        return exc.code
    except ValueError as exc:
        print(f'model chemistry: {exc}', file=sys.stderr)
        return 1
    return 0


def read_block(
    module,
    node,
):
    """
    Check the file and expose named formulas through the imported ontology.
    """
    results = {}
    standard = Path(__file__).resolve().parent / 'stdlib' / 'chemistry.model'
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
                re.fullmatch('[A-Za-z_][A-Za-z_0-9]*', label) and value,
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
                row.check(False, f'{label}: {exc}')
    return results
