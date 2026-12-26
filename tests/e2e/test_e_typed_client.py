"""
:mod:`tests.e2e.test_e_typed_client` module.

Exercise the installed SDK from a typed client.

Notes
-----
The distribution checks run this example outside the source checkout.
"""

from importlib.metadata import version
from importlib.resources import files
from importlib.util import find_spec
from sys import argv

from modellang_core import v1
from modellang_core.contracts import AskResult, CheckResult, InferResult, SelectResult
from modellang_core.math import algebra, category, expressions
from modellang_core.science import (
    astronomy,
    biology,
    chemistry,
    geology,
    meteorology,
    physics,
)
from modellang_core.tech import computer_science

# SECTION: TESTS


assert version('modellang-core') == argv[1]
assert files('modellang_core').joinpath('py.typed').is_file()
for domain in (
    'astronomy',
    'biology',
    'chemistry',
    'computer_science',
    'geology',
    'meteorology',
    'physics',
    'mathematics',
    'category',
    'algebra',
    'physical_sciences',
):
    assert find_spec(f'modellang_core.{domain}') is None
for standard in (
    astronomy.STANDARD,
    biology.STANDARD,
    category.STANDARD,
    computer_science.STANDARD,
    geology.STANDARD,
    meteorology.STANDARD,
):
    assert standard.is_file()
assert computer_science.search([2, 3, 5], 3, 'BinarySearch', 'Primes').result == 1
assert callable(algebra.polynomial)
assert callable(expressions.Expression)
assert astronomy.meters('au') == 149597870700
assert chemistry.ELEMENTS['O'][0] == 8
assert isinstance(physics.check('F = m*a'), physics.Quantity)
assert v1.API_VERSION == 1
source = 'ontology: Sample\nclasses:\n  - Shape\ninstances:\n  A: Shape\n'
check: CheckResult = v1.check(source)
answer: AskResult = v1.ask('A is_a Shape', source=source)
rows: SelectResult = v1.select('?x where ?x is_a Shape', source=source)
result: InferResult = v1.infer('prove', 'A is_a Shape', source=source)
assert check['valid'] and answer['status'] == result['status'] == 'PROVED'
assert rows['rows'] == [['A']]


# !SECTION
