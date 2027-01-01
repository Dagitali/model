"""
:mod:`tests.e2e.test_e_typed_client` module.

Exercise the installed SDK from a typed client.

Notes
-----
The distribution checks run this example outside the source checkout.
"""

import json
import subprocess
import sys
from contextlib import redirect_stdout
from importlib import import_module
from importlib.metadata import distribution, version
from importlib.resources import files
from importlib.util import find_spec
from io import StringIO
from pathlib import Path

from modellang_core import (
    Database,
    ProofSession,
    Repl,
    close,
    compile_passage,
    decode_concepts,
    decode_modal,
    discover,
    dump_ir,
    encode_concepts,
    encode_modal,
    explore,
    explorer_html,
    parse,
    run,
    search_proofs,
    serialize,
    v1,
    verify,
)
from modellang_core.contracts import AskResult, CheckResult, InferResult, SelectResult
from modellang_core.discovery.analysis import analyze
from modellang_core.editor.server import Server
from modellang_core.interactive import construct, explorer, repl
from modellang_core.language import syntax
from modellang_core.language.validation import checked_file
from modellang_core.logic import (
    arguments,
    contexts,
    formulas,
    frames,
    fuzzy,
    horn,
    inference,
    learning,
    modal,
    revision,
    spatial,
    temporal,
    truth_tables,
)
from modellang_core.logic.proofs import (
    prover,
    solver,
    strategies,
)
from modellang_core.logic.proofs import (
    search as proof_search,
)
from modellang_core.logic.truth_tables import truth_table
from modellang_core.math import (
    algebra,
    category,
    causal,
    distributions,
    expressions,
    induction,
    information,
    integers,
    measures,
    probability,
    sequences,
    symbolic,
)
from modellang_core.math.expressions import (
    Expression,
    evaluation,
    parser,
    structures,
    validation,
)
from modellang_core.natural_language import lexicon, passages, translation
from modellang_core.natural_language import modal as modal_language
from modellang_core.ontology import DEFAULT_VOCABULARY, STD, concepts, standard_library
from modellang_core.reasoning import execution, routing
from modellang_core.runtime.execution import run as run_program
from modellang_core.science import (
    astronomy,
    biology,
    chemistry,
    geology,
    meteorology,
    physics,
    si,
)
from modellang_core.science.physics import Quantity
from modellang_core.sdk import contracts as sdk_contracts
from modellang_core.sdk import protocol as sdk_protocol
from modellang_core.tech import computer_science
from modellang_core.tech.computer_science import search
from modellang_core.verification.certificates import certificate as assemble

# SECTION: TESTS


assert version('modellang-core') == sys.argv[1]
server = Server(lambda _: None)
response = server.handle('initialize', {})
assert isinstance(response, dict)
assert response['serverInfo'] == {'name': 'MODEL', 'version': sys.argv[2]}
package = Path(str(files('modellang_core'))).resolve()
assert package.is_relative_to(Path(sys.prefix).resolve())
for resource in ('py.typed', 'elements.csv', 'explorer.html', 'vocabulary.model'):
    assert (package / resource).is_file(), resource
assert STD == package / 'stdlib'
assert DEFAULT_VOCABULARY == package / 'vocabulary.model'
assert run is run_program
program_path = Path('examples/negation.model')
with redirect_stdout(StringIO()) as transcript:
    assert run(program_path.read_text(encoding='utf8'), program_path)
assert transcript.getvalue().endswith('noncircles\n?x\nTile\n(1 rows)\n')
program_path = Path('examples/legacy/unknown.model')
with redirect_stdout(StringIO()) as transcript:
    assert not run(program_path.read_text(encoding='utf8'), program_path)
assert 'UNKNOWN R is a Square' in transcript.getvalue()
assert parse is v1.parse is syntax.parse
assert serialize is v1.serialize is syntax.serialize
assert dump_ir is v1.dump_ir is syntax.dump_ir
assert explore is explorer.explore and explorer_html is explorer.explorer_html
assert Repl is repl.Repl
assert ProofSession is construct.ProofSession
assert discover is analyze
relations = Path('examples/discovery/relations.model').read_text(encoding='utf8')
candidates = discover(relations, prove=True)
assert [row['status'] for row in candidates] == ['PROVED', 'PROVED']
with Database(':memory:') as db:
    db.load(relations)
    assert db.query('DISCOVER ALL FROM Connections')['rows'] == json.loads(
        json.dumps(candidates),
    )
assert compile_passage is passages.compile_passage
passage = compile_passage('All mice are small. Jerry is a mouse. Is Jerry small?')
assert isinstance(passage['model'], str)
assert 'Jerry instance_of Small' in passage['model']
assert lexicon.DEFAULT == DEFAULT_VOCABULARY
assert translation.compare('S is a square.', 'S es un cuadrado.', to='es')['equivalent']
for term, filename in (
    ('StdGeometry.Square', 'geometry.model'),
    ('StdSI.Meter', 'si.model'),
):
    (definition,) = standard_library.search(term, define=True)
    declaration_file = STD / filename
    assert Path(definition.path) == declaration_file
    lines = declaration_file.read_text(encoding='utf8').splitlines()
    assert lines[definition.line - 1] == definition.declaration
ambiguous = subprocess.run(
    [sys.executable, '-I', '-m', 'modellang_core', 'dictionary', '--define', 'square'],
    capture_output=True,
    encoding='utf8',
)
assert ambiguous.returncode == 2
assert (
    'StdGeometry.Square' in ambiguous.stderr and 'StdAlgebra.square' in ambiguous.stderr
)
assert close is horn.close and verify is horn.verify
assert callable(arguments.explain_arguments)
assert callable(formulas.Parser) and callable(prover.Prover)
assert callable(inference.extend) and callable(strategies.build)
frames.validate_frame({'system': 'K', 'edges': {'Here': []}})
assert callable(contexts.evaluate) and callable(fuzzy.grade) and callable(modal.Checker)
assert find_spec('modellang_core.logic.modal_language') is None
assert encode_modal('Alice might be a teacher.') == '◇Teacher(Alice)'
assert encode_modal(decode_modal('◇Teacher(Alice)')) == '◇Teacher(Alice)'
assert encode_modal is modal_language.encode and decode_modal is modal_language.decode
assert search_proofs is proof_search.search_proofs
assert callable(solver.check_claim)
for stem in ('prover', 'search', 'solver', 'strategies'):
    assert find_spec(f'modellang_core.logic.{stem}') is None
assert truth_table is truth_tables.truth_table
assert Expression is expressions.Expression is parser.Expression
assert callable(evaluation.evaluate) and callable(validation.setup)
assert callable(structures.Table.lookup)
assert Quantity is physics.Quantity
assert search is computer_science.search
for domain in (
    'astronomy',
    'biology',
    'causal',
    'certificates',
    'si',
    'chemistry',
    'computer_science',
    'concepts',
    'diagnostics',
    'execution',
    'provenance',
    'rendering',
    'explorer',
    'geology',
    'meteorology',
    'physics',
    'mathematics',
    'induction',
    'information',
    'integers',
    'probability',
    'revision',
    'learning',
    'spatial',
    'temporal',
    'sequences',
    'symbolic',
    'category',
    'algebra',
    'physical_sciences',
    'arguments',
    'contexts',
    'fuzzy',
    'modal',
    'search',
    'formulas',
    'inference',
    'prover',
    'strategies',
    'truth_tables',
    'server',
    'workbench',
    'package_storage',
    'packages',
    'resolver',
    'identity',
    'standard_library',
    'vocabulary',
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
assert callable(concepts.definition) and callable(concepts.exclusions)
assert callable(concepts.signatures)
assert 'Every Square is a Rectangle.' in decode_concepts(
    encode_concepts('Every Square is a Rectangle.'),
)
assert callable(causal.evaluate)
assert si.convert('1', 'km', 'm') == 1000
assert callable(revision.Snapshot) and callable(learning.propose)
assert callable(spatial.check)
assert temporal.iso(temporal.day('2024-02-29')) == '2024-02-29'
assert information.entropy is measures.entropy
assert issubclass(probability.Engine, distributions.Distribution)
assert callable(induction.collect) and callable(integers.compute)
assert callable(sequences.patterns) and callable(symbolic.formula)
assert astronomy.meters('au') == 149597870700
assert chemistry.ELEMENTS['O'][0] == 8
assert isinstance(physics.check('F = m*a'), physics.Quantity)
assert v1.API_VERSION == 1
assert sdk_contracts.SDKError is v1.SDKError
assert sdk_contracts.AskResult is AskResult
assert sdk_contracts.CheckResult is CheckResult
assert sdk_contracts.InferResult is InferResult
assert sdk_contracts.SelectResult is SelectResult
assert sdk_protocol.METHODS['infer'][0] is v1.infer
assert 'modellang_core.cli' not in sys.modules

propositions = Path('examples/logic/propositions.model')
assert v1.ask('P and Q', file=propositions)['status'] == 'PROVED'
assert v1.ask('P xor Q', file=propositions)['status'] == 'DISPROVED'

# Render the same graph through all installed clients outside the checkout.
cli = Path(sys.argv[3])
report = subprocess.check_output(
    [cli, 'discover', 'examples/discovery/relations.model', '--prove', '--json'],
    encoding='utf8',
)
assert json.loads(report) == json.loads(json.dumps(candidates))
html = explorer_html(explore(propositions))
assert 'ModusPonens' in html and '/*DATA*/' not in html
output = subprocess.check_output([cli, 'explore', propositions], encoding='utf-8')
assert output == html + '\n'
subprocess.run(
    [cli, 'repl', propositions],
    input=':graph shell.html\n:quit\n',
    encoding='utf-8',
    check=True,
)
assert Path('shell.html').read_text(encoding='utf-8') == html

# The default shell must find the registered engine outside the checkout.
transcript_text = subprocess.check_output(
    [cli],
    input=':astronomy convert 1 au to km\n:quit\n',
    encoding='utf-8',
)
assert transcript_text.strip() == '149597870.7 km'

# The editor preview must reflect unsaved changes.
document = {'uri': propositions.resolve().as_uri(), 'version': 1}
buffer = propositions.read_text(encoding='utf-8').replace('ModusPonens', 'PreviewOnly')
server.handle('textDocument/didOpen', {'textDocument': {**document, 'text': buffer}})
preview = server.handle('model/graph', {'textDocument': document})
assert preview == explorer_html(explore(propositions, source=buffer))
assert isinstance(preview, str) and 'PreviewOnly' in preview and preview != html

lesson = v1.check(file=Path('examples/sciences/chemistry.model'))
assert lesson['valid'] and lesson['ontology'] == 'ChemistryLesson'

source = 'ontology: Sample\nclasses:\n  - Shape\ninstances:\n  A: Shape\n'
check: CheckResult = v1.check(source)
answer: AskResult = v1.ask('A is_a Shape', source=source)
rows: SelectResult = v1.select('?x where ?x is_a Shape', source=source)
result: InferResult = v1.infer('prove', 'A is_a Shape', source=source)
request = routing.Request('prove', 'A is_a Shape')
assert execution.execute(request, source).export() == result
assert check['valid'] and answer['status'] == result['status'] == 'PROVED'
assert rows['rows'] == [['A']]

# SDK calls must leave command adapters unloaded in both installations.
assert 'modellang_core.cli' not in sys.modules
scripts = {
    entry.name: entry
    for entry in distribution('modellang-core').entry_points
    if entry.group == 'console_scripts'
}
assert scripts['model'].value == 'modellang_core.cli:main'
assert scripts['model'].load() is import_module('modellang_core.cli.main').main
assert scripts['model-lsp'].value == 'modellang_core.editor.server:serve'
assert (
    scripts['model-lsp'].load() is import_module('modellang_core.editor.server').serve
)

# Exercise the actual server executable with a framed initialization request.
initialize = b'{"jsonrpc":"2.0","id":1,"method":"initialize","params":{}}'
frame = subprocess.check_output(
    [cli.with_name('model-lsp' + cli.suffix)],
    input=f'Content-Length: {len(initialize)}\r\n\r\n'.encode() + initialize,
    timeout=30,
)
header, body = frame.split(b'\r\n\r\n', 1)
assert header == f'Content-Length: {len(body)}'.encode()
assert json.loads(body) == {'jsonrpc': '2.0', 'id': 1, 'result': response}

# Check help in a cold interpreter, before importing any SDK or editor code.
startup = """
import sys
from modellang_core.cli import main

assert main(['--help']) == 0
allowed = {'main', 'arguments', 'help', 'registry'}
loaded = {n for n in sys.modules if n.startswith('modellang_core.cli.')}
assert not loaded - {'modellang_core.cli.' + name for name in allowed}, loaded
for name in ('sdk', 'v1', 'editor', 'interactive.repl'):
    assert 'modellang_core.' + name not in sys.modules, name
"""
subprocess.check_output([sys.executable, '-I', '-c', startup])

# Resolve every lazy target only after checking the startup module set.
registry = import_module('modellang_core.cli.registry')
for action in registry.COMMAND_MODULES:
    handler = registry.command_module(action)
    assert callable(handler.command), action
    assert Path(handler.__file__).resolve().is_relative_to(package), action

# Replay the installed file without site packages or checkout imports.
proofs = Path('examples/proofs')
required = {
    proofs / 'squares.modelproof': 'MODEL-Horn/1',
    proofs / 'deductions.modelproof': 'MODEL-Deduction/1',
}
certificates = sorted(Path('examples').rglob('*.modelproof'))
assert required.keys() <= set(certificates), required.keys() - set(certificates)
for certificate in certificates:
    document = json.loads(certificate.read_bytes())
    if certificate in required:
        assert document['format'] == required[certificate], certificate
        program = checked_file(certificate.with_suffix('.model'))
        assert assemble(program) == document, certificate
    claims = document['payload']['claims']
    replay = subprocess.check_output(
        [sys.executable, '-IS', package / 'kernel.py', certificate],
        text=True,
    )
    assert replay.startswith(f'VERIFIED {len(claims)} claim(s) '), certificate


# !SECTION
