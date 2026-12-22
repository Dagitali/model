"""Consumer example executed outside the source checkout after installation."""

from importlib.metadata import version
from importlib.resources import files
from sys import argv

from modellang_core import v1
from modellang_core.contracts import AskResult, CheckResult, InferResult, SelectResult

assert version('modellang-core') == argv[1]
assert files('modellang_core').joinpath('py.typed').is_file()
assert v1.API_VERSION == 1
source = 'ontology: Sample\nversion: 0.2\nclasses:\n  - Shape\ninstances:\n  A: Shape\n'
check: CheckResult = v1.check(source)
answer: AskResult = v1.ask('A is_a Shape', source=source)
rows: SelectResult = v1.select('?x where ?x is_a Shape', source=source)
result: InferResult = v1.infer('prove', 'A is_a Shape', source=source)
assert check['valid'] and answer['status'] == result['status'] == 'PROVED'
assert rows['rows'] == [['A']]
