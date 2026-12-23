"""
:mod:`tools.verify_release` module.

Validate release contents and versions without publishing.
"""

import json
import os
import re
import sys
import tarfile
import xml.etree.ElementTree as ET
from pathlib import Path
from zipfile import ZipFile

from check_roadmap import validate
from test_dist import verify_metadata

# SECTION: MAIN ENTRY POINT


root = Path(__file__).resolve().parents[1]
dist = root / os.environ.get('PYTHON_DIST_DIR', 'dist')
version = re.search(
    r'^version = "([^"]+)"',
    (root / 'pyproject.toml').read_text(),
    re.M,
)[1]
public = re.sub(r'rc([0-9]+)$', r'-rc.\1', version)
if len(sys.argv) > 1 and sys.argv[1] != 'v' + public:
    raise SystemExit('Git tag must match pyproject.toml')
roadmap = (root / 'ROADMAP.md').read_bytes()
validate(roadmap.decode('utf8'), version)
wheel = dist / f'modellang_core-{version}-py3-none-any.whl'
source = dist / f'modellang_core-{version}.tar.gz'
verify_metadata(wheel, source, version)
with ZipFile(wheel) as whl:
    prefix = f'modellang_core-{version}.dist-info/'
    assert 'modellang_core/py.typed' in whl.namelist()
    assert 'modellang_core/contracts.py' in whl.namelist()
    scripts = whl.read(prefix + 'entry_points.txt').decode().replace(' ', '')
    for script in (
        'model=modellang_core.cli:main',
        'model-lsp=modellang_core.server:serve',
    ):
        assert script in scripts.splitlines(), script
    assert not any(path.startswith('model_lang/') for path in whl.namelist())
    for name in [
        'algebra',
        'sets',
        'numbers',
        'geometry',
        'logic',
        'number_theory',
        'probability',
        'statistics',
        'relations',
        'functions',
        'si',
        'physics',
        'chemistry',
        'biology',
        'geology',
        'meteorology',
        'astronomy',
        'computer_science',
        'category',
    ]:
        assert whl.read(f'modellang_core/stdlib/{name}.model')
    assert whl.read('modellang_core/vocabulary.model')
    assert (
        whl.read('modellang_core/elements.csv')
        == (root / 'modellang_core/elements.csv').read_bytes()
    )
    for part in (
        'v1',
        'protocol',
        'causal',
        'fuzzy',
        'information',
        'reasoning',
        'identity',
        'exchange',
        'graphview',
        'kernel',
        'certificates',
        'presentation',
        'semantics',
        'packages',
        'resolver',
        'server',
        'database',
        'concepts',
        'advanced',
        'contexts',
        'temporal',
        'modal',
        'modal_language',
        'probability',
        'probability_language',
        'discovery',
        'induction',
        'search',
        'lean',
        'document',
        'analogy',
        'explorer',
        'construct',
        'repl',
        'conversation',
        'discourse',
        'learning',
        'si',
        'physics',
        'chemistry',
        'biology',
        'geology',
        'meteorology',
        'astronomy',
        'computer_science',
        'category',
        'revision',
        'repl_help',
        'workbench',
        'spatial',
        'time_language',
        'symbolic',
        'concept_language',
        'migration',
        'inference',
        'query',
        'dbcli',
        'benchmark',
        'selftest',
        'editor',
    ):
        assert whl.read(f'modellang_core/{part}.py')
    assert b'/*DATA*/' in whl.read('modellang_core/explorer.html')
    assert whl.testzip() is None
with tarfile.open(source) as archive:
    package = json.load(
        archive.extractfile(f'modellang_core-{version}/sdk/node/package.json'),
    )
    assert package['version'] == public, 'Node SDK version differs from MODEL'
    assert package['name'] == '@dagitali/model' and package['license'] == 'MIT'
    license_text = (root / 'LICENSE').read_bytes()
    if (
        archive.extractfile(f'modellang_core-{version}/sdk/node/LICENSE').read()
        != license_text
    ):
        raise SystemExit('Stale Node.js SDK license in source archive')
    for item in (
        'sdk-v1.json',
        'sdk-v1-cases.json',
        'benchmark-sdk.json',
        'conformance.json',
        'compatibility-baseline.json',
    ):
        assert json.load(
            archive.extractfile(f'modellang_core-{version}/spec/{item}'),
        ) == json.loads((root / 'spec' / item).read_text(encoding='utf8'))
    for name in [
        'spec/model.ebnf',
        'spec/conformance.json',
        'spec/compatibility-baseline.json',
        'tools/conformance.py',
        'tools/benchmark_sdk.py',
        'tests/README.md',
        'tests/test_conformance.py',
        'tests/e2e/test_e_typed_client.py',
        'modellang_core/py.typed',
        'docs/api/README.md',
        'docs/python-style.md',
        'MANUAL.md',
        'COMPATIBILITY.md',
        'RELEASE.md',
        'BENCHMARKS.md',
        'INTEROPERABILITY.md',
        'SDK.md',
        'CAUSAL.md',
        'FUZZY.md',
        'INFORMATION.md',
        'REASONING.md',
        'examples/reasoning.model',
        'examples/repl/reasoning.repl',
        'tests/test_reasoning.py',
        'examples/probability/information.model',
        'examples/repl/information.repl',
        'tests/test_information.py',
        'examples/math/fuzzy.model',
        'examples/repl/fuzzy.repl',
        'tests/test_fuzzy.py',
        'AGENTS_LOGIC.md',
        'examples/modal/agents.model',
        'examples/repl/agents.repl',
        'tests/test_agents.py',
        'examples/probability/causal.model',
        'examples/repl/causal.repl',
        'tests/test_causal.py',
        'spec/sdk-v1.json',
        'spec/sdk-v1-cases.json',
        'sdk/node/package.json',
        'sdk/node/index.mjs',
        'sdk/node/test.mjs',
        'sdk/node/README.md',
        'tests/test_sdk.py',
        'examples/interop/geometry.model',
        'PROOFS.md',
        'PACKAGES.md',
        'EDITOR.md',
        'DATABASE.md',
        'CONCEPTS.md',
        'ADVANCED.md',
        'TEMPORAL.md',
        'MODAL.md',
        'DOCUMENTS.md',
        'ANALOGY.md',
        'EXPLORER.md',
        'CONSTRUCTION.md',
        'REPL.md',
        'tests/test_conversation.py',
        'tests/test_discourse.py',
        'LEARNING.md',
        'tests/test_learning.py',
        'tests/test_revision.py',
        'tests/test_negation.py',
        'examples/repl/negation.repl',
        'examples/negation.model',
        'SCIENCES.md',
        'SI.md',
        'PHYSICS.md',
        'CHEMISTRY.md',
        'BIOLOGY.md',
        'GEOLOGY.md',
        'METEOROLOGY.md',
        'ASTRONOMY.md',
        'COMPUTER_SCIENCE.md',
        'CATEGORY.md',
        'examples/math/category.model',
        'examples/repl/category.repl',
        'tests/test_category.py',
        'examples/sciences/computer_science.model',
        'examples/repl/computer_science.repl',
        'tests/test_computer_science.py',
        'examples/sciences/astronomy.model',
        'examples/repl/astronomy.repl',
        'tests/test_astronomy.py',
        'examples/sciences/meteorology.model',
        'examples/repl/meteorology.repl',
        'tests/test_meteorology.py',
        'examples/sciences/geology.model',
        'examples/repl/geology.repl',
        'tests/test_geology.py',
        'examples/sciences/biology.model',
        'examples/repl/biology.repl',
        'tests/test_biology.py',
        'modellang_core/elements.csv',
        'tools/build_chemistry.py',
        'examples/sciences/chemistry.model',
        'examples/repl/chemistry.repl',
        'tests/test_chemistry.py',
        'tests/test_physics.py',
        'tools/check_roadmap.py',
        'tools/release_policy.py',
        'tools/test_dist.py',
        'tests/test_delivery.py',
        'CI-CD-WORKFLOWS.md',
        'CHANGELOG.md',
        'Makefile',
        '.make/common.mk',
        '.make/policy.mk',
        '.make/python.mk',
        'uv.lock',
        '.python-version',
        '.pre-commit-config.yaml',
        'docs/README.md',
        'docs/guardrails.md',
        'docs/publishing.md',
        f'docs/releases/v{public}.md',
        '.github/actions/setup-python-project/action.yml',
        '.github/workflows/pr.yml',
        '.github/workflows/cd.yml',
        'examples/sciences/physics.model',
        'examples/repl/physics.repl',
        'ROADMAP.md',
        'tools/build_si.py',
        'tests/test_si.py',
        'examples/repl/si.repl',
        'examples/sciences/si.model',
        'examples/repl/revision.repl',
        'examples/repl/learning.repl',
        'examples/repl/context.repl',
        'examples/repl/conversation.repl',
        'tests/test_repl.py',
        'tests/test_workbench.py',
        'examples/repl/geometry.repl',
        'tests/test_construct.py',
        'examples/construct/geometry.model',
        'examples/construct/geometry.modelsession',
        'examples/construct/geometry.modelproof',
        'tests/test_explorer.py',
        'tools/test_explorer.cjs',
        'examples/explorer/geometry.html',
        'examples/explorer/transfer.html',
        'examples/explorer/partial.html',
        'tests/test_analogy.py',
        'examples/analogy/examples.modeldb',
        'examples/analogy/transfer.model',
        'examples/analogy/translated.model',
        'tests/test_document.py',
        'examples/documents/examples.modeldb',
        'examples/documents/geometry.md',
        'examples/documents/geometry.model',
        'examples/documents/geometry-reviewed.model',
        'examples/documents/geometry.decisions.json',
        'examples/documents/geometry.review.json',
        'examples/documents/school.txt',
        'examples/documents/school.model',
        'LEAN.md',
        'tests/test_lean.py',
        'examples/lean/arithmetic.model',
        'examples/lean/arithmetic.lean',
        'examples/lean/shapes.lean',
        'examples/lean/counting.lean',
        'examples/lean/counting.model',
        'SEARCH.md',
        'tests/test_search.py',
        'examples/search/examples.modeldb',
        'examples/search/geometry.model',
        'examples/search/arithmetic.model',
        'examples/search/logic.model',
        'INDUCTION.md',
        'tests/test_induction.py',
        'examples/induction/examples.modeldb',
        'examples/induction/trees.model',
        'examples/induction/triangular.model',
        'DISCOVERY.md',
        'tests/test_discovery.py',
        'examples/discovery/examples.modeldb',
        'examples/discovery/sequences.model',
        'examples/discovery/geometry.model',
        'PROBABILITY.md',
        'tests/test_probability.py',
        'examples/probability/examples.modeldb',
        'examples/probability/identities.model',
        'tests/test_modal.py',
        'examples/modal/weather.modeldb',
        'examples/modal/nontransitive.model',
        'examples/modal/weather.model',
        'tests/test_temporal.py',
        'examples/temporal/education.modeldb',
        'examples/temporal/geometry.model',
        'examples/temporal/alice.txt',
        'tests/test_advanced.py',
        'examples/advanced/socrates.txt',
        'examples/advanced/mathematics.model',
        'tests/test_concepts.py',
        'examples/concepts/geometry.model',
        'examples/concepts/classes.txt',
        'examples/database/routes.modeldb',
        'examples/database/shared.modeldb',
        'examples/database/benchmark.json',
        'tests/test_database.py',
        'tests/test_migration.py',
        'tools/client/build.cjs',
        'tools/client/test.cjs',
        'tests/test_editor.py',
        'projects/lesson/model.toml',
        'projects/lesson/model.lock',
        'projects/artifacts/lesson-1.0.0.modelpkg',
        'projects/geometry/src/main.model',
        'SEMANTICS.md',
        'examples/semantics/scene.model',
        'examples/semantics/demo_adapter.py',
        'examples/proofs/squares.modelproof',
        'examples/standard.model',
        'tests/test_release.py',
        'editors/vscode/package.json',
    ]:
        assert archive.getmember(f'modellang_core-{version}/' + name)
    if archive.extractfile(f'modellang_core-{version}/ROADMAP.md').read() != roadmap:
        raise SystemExit('Stale ROADMAP.md in source archive')
with ZipFile(dist / f'model-language-{public}.vsix') as vsix:
    if vsix.read('extension/ROADMAP.md') != roadmap:
        raise SystemExit('Stale ROADMAP.md in VSIX')
    meta = json.loads(vsix.read('extension/package.json'))
    assert meta['version'] == public
    assert meta['name'] == 'model-language' and meta['license'] == 'MIT'
    if vsix.read('extension/LICENSE.txt') != license_text:
        raise SystemExit('Stale MIT license in VSIX')
    if (
        vsix.read('extension/extension.js')
        != (root / 'editors/vscode/extension.js').read_bytes()
    ):
        raise SystemExit('Stale editor bundle in VSIX')
    for command in ('model.construct', 'model.graph', 'model.repl', 'model.explore'):
        assert command in {row['command'] for row in meta['contributes']['commands']}
    assert b'model/construct' in vsix.read('extension/extension.js')
    assert b'model/graph' in vsix.read('extension/extension.js')
    assert vsix.read('extension/' + meta['main'].removeprefix('./'))
    notices = (root / 'editors/vscode/THIRD_PARTY.md').read_bytes()
    if (
        not notices.strip()
        or vsix.namelist().count('extension/THIRD_PARTY.md') != 1
        or vsix.read('extension/THIRD_PARTY.md') != notices
    ):
        raise SystemExit('Missing or stale third-party notices in VSIX')
    assert 'model.explore' in {c['command'] for c in meta['contributes']['commands']}
    assert (
        ET.fromstring(vsix.read('extension.vsixmanifest'))
        .find('.//{*}Identity')
        .get('Version')
        == public
    )
    for item in meta['contributes']['grammars'] + meta['contributes']['snippets']:
        json.loads(vsix.read('extension/' + item['path'].removeprefix('./')))
with tarfile.open(dist / f'dagitali-model-{public}.tgz') as node_package:
    if node_package.extractfile('package/LICENSE').read() != license_text:
        raise SystemExit('Stale MIT license in Node.js SDK')
    for item in ('index.mjs', 'package.json', 'README.md'):
        if (
            node_package.extractfile('package/' + item).read()
            != (root / 'sdk' / 'node' / item).read_bytes()
        ):
            raise SystemExit(f'Stale {item} in Node package')
print('Validated MODEL', version)


# !SECTION
