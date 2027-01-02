"""
:mod:`tools.verify_release` module.

Validate release contents and versions without publishing.
"""

import json
import os
import sys
import tarfile
from configparser import ConfigParser
from pathlib import Path
from typing import TYPE_CHECKING
from zipfile import ZipFile

if TYPE_CHECKING or __package__:
    from .check_roadmap import validate
    from .release_version import (
        project_version,
        public_version,
        require_version,
        verify_manifests,
    )
    from .verify_distributions import (
        release_artifact,
        verify_client_version,
        verify_metadata,
        verify_payload,
    )
else:
    from check_roadmap import validate
    from release_version import (
        project_version,
        public_version,
        require_version,
        verify_manifests,
    )
    from verify_distributions import (
        release_artifact,
        verify_client_version,
        verify_metadata,
        verify_payload,
    )

# SECTION: FUNCTIONS


def read_member(
    archive: tarfile.TarFile,
    name: str,
) -> bytes:
    """
    Read an expected file from a distribution archive.

    Parameters
    ----------
    archive : tarfile.TarFile
        Open source or Node package archive.
    name : str
        Required member path.

    Returns
    -------
    bytes
        Unmodified file contents.

    Raises
    ------
    SystemExit
        If the member has no readable file contents.
    """
    stream = archive.extractfile(name)
    if stream is None:
        raise SystemExit(f'Expected a file in {archive.name!r}: {name}')
    with stream:
        return stream.read()


# !SECTION


# SECTION: MAIN ENTRY POINT


root = Path(__file__).resolve().parents[1]
dist = root / os.environ.get('PYTHON_DIST_DIR', 'dist')
version = project_version(root)
public = public_version(version)
if len(sys.argv) > 1:
    require_version('Git tag', sys.argv[1], 'v' + public)
verify_manifests(root, version)
roadmap = (root / 'ROADMAP.md').read_bytes()
validate(roadmap.decode('utf8'), version)
wheel = release_artifact(dist, f'modellang_core-{version}-py3-none-any.whl', '.whl')
node = release_artifact(dist, f'dagitali-model-{public}.tgz', '.tgz')
editor = release_artifact(dist, f'model-language-{public}.vsix', '.vsix')
source = release_artifact(dist, f'modellang_core-{version}.tar.gz', '.tar.gz')
verify_metadata(wheel, source, version)
verify_payload(wheel, source, version)

test_paths = {
    path.relative_to(root).as_posix() for path in (root / 'tests').rglob('*.py')
}

with ZipFile(wheel) as whl:
    prefix = f'modellang_core-{version}.dist-info/'
    assert 'modellang_core/py.typed' in whl.namelist()
    assert 'modellang_core/contracts.py' in whl.namelist()
    entries = ConfigParser(interpolation=None)
    entries.optionxform = str
    entries.read_string(whl.read(prefix + 'entry_points.txt').decode())
    for script, target in (
        ('model', 'modellang_core.cli:main'),
        ('model-lsp', 'modellang_core.editor.server:serve'),
    ):
        assert entries.get('console_scripts', script) == target, script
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
        whl.read('modellang_core/language/model.ebnf')
        == (root / 'spec/model.ebnf').read_bytes()
    )
    assert (
        whl.read('modellang_core/elements.csv')
        == (root / 'modellang_core/elements.csv').read_bytes()
    )
    for part in (
        '__main__',
        'v1',
        'reasoning/results',
        'reasoning/validation',
        'sdk/__init__',
        'sdk/contracts',
        'sdk/mcp',
        'sdk/protocol',
        'sdk/requests',
        'sdk/rest',
        'sdk/service',
        'cli/__init__',
        'cli/agents',
        'cli/analogy',
        'cli/arguments',
        'cli/astronomy',
        'cli/biology',
        'cli/category',
        'cli/causal',
        'cli/chemistry',
        'cli/computer_science',
        'cli/database',
        'cli/discovery',
        'cli/documents',
        'cli/fuzzy',
        'cli/geology',
        'cli/guide',
        'cli/help',
        'cli/inspection',
        'cli/information',
        'cli/main',
        'cli/meteorology',
        'cli/modal',
        'cli/passages',
        'cli/physics',
        'cli/probability',
        'cli/reasoning',
        'cli/registry',
        'cli/repairs',
        'cli/repl',
        'cli/reporting',
        'cli/sdk',
        'cli/search',
        'cli/selftest',
        'cli/si',
        'cli/truth_tables',
        'cli/verification',
        'runtime/__init__',
        'runtime/execution',
        'runtime/reporting',
        'reasoning/__init__',
        'reasoning/answers',
        'reasoning/evidence',
        'reasoning/binding',
        'reasoning/execution',
        'reasoning/routing',
        'kernel',
        'verification/__init__',
        'verification/certificates',
        'verification/deduction',
        'verification/horn',
        'verification/serialization',
        'language/__init__',
        'language/composition',
        'language/constraints',
        'language/declarations',
        'language/diagnostics',
        'language/domains',
        'language/introspection',
        'language/loading',
        'language/module_syntax',
        'language/native',
        'language/provenance',
        'language/records',
        'language/repairs',
        'language/resolution',
        'language/results',
        'language/serialization',
        'language/signatures',
        'language/source',
        'language/syntax',
        'language/validation',
        'presentation/__init__',
        'presentation/analogy',
        'presentation/explanations',
        'presentation/rendering',
        'presentation/search',
        'storage/__init__',
        'storage/benchmark',
        'storage/database',
        'storage/limits',
        'storage/migration',
        'storage/query',
        'storage/revision',
        'distribution/__init__',
        'distribution/packages',
        'distribution/resolver',
        'distribution/storage',
        'distribution/trust',
        'editor/__init__',
        'editor/document',
        'editor/positions',
        'editor/server',
        'editor/workbench',
        'editor/workspace',
        'interop/__init__',
        'interop/exchange',
        'interop/graphview',
        'interop/lean',
        'interop/lean_proofs',
        'interop/structured',
        'interop/toon',
        'interop/vocabularies',
        'interactive/__init__',
        'interactive/comparison',
        'interactive/construct',
        'interactive/discourse',
        'interactive/explorer',
        'interactive/inference',
        'interactive/registry',
        'interactive/repl',
        'interactive/repl_help',
        'natural_language/__init__',
        'natural_language/basic',
        'natural_language/concepts',
        'natural_language/conversation',
        'natural_language/modal',
        'natural_language/passages',
        'natural_language/probability',
        'natural_language/time',
        'natural_language/lexicon',
        'natural_language/semantics',
        'natural_language/translation',
        'ontology/__init__',
        'ontology/concepts',
        'ontology/identity',
        'ontology/labels',
        'ontology/standard_library',
        'ontology/vocabulary',
        'numeric_syntax',
        'discovery/__init__',
        'discovery/analysis',
        'discovery/conjectures',
        'discovery/observations',
        'discovery/verification',
        'documents/__init__',
        'documents/citation',
        'documents/extraction',
        'documents/review',
        'documents/tracing',
        'analogy/__init__',
        'analogy/mapping',
        'analogy/suggestion',
        'analogy/theory',
        'analogy/transfer',
        'analogy/verification',
        'science/si',
        'science/physics',
        'science/chemistry',
        'science/biology',
        'science/geology',
        'science/meteorology',
        'science/astronomy',
        'tech/computer_science',
        'math/algebra',
        'math/category',
        'math/causal',
        'math/distributions',
        'math/expressions/__init__',
        'math/expressions/evaluation',
        'math/expressions/parser',
        'math/expressions/structures',
        'math/expressions/validation',
        'math/induction',
        'math/information',
        'math/integers',
        'math/measures',
        'math/probability',
        'math/sequences',
        'math/symbolic',
        'logic/__init__',
        'logic/arguments',
        'logic/contexts',
        'logic/formulas',
        'logic/frames',
        'logic/fuzzy',
        'logic/horn',
        'logic/inference',
        'logic/learning',
        'logic/modal',
        'logic/proofs/__init__',
        'logic/proofs/prover',
        'logic/proofs/search',
        'logic/proofs/solver',
        'logic/proofs/strategies',
        'logic/revision',
        'logic/spatial',
        'logic/temporal',
        'logic/truth_tables',
    ):
        assert whl.read(f'modellang_core/{part}.py')
    assert b'/*DATA*/' in whl.read('modellang_core/explorer.html')
    assert whl.testzip() is None
with tarfile.open(source) as archive:
    prefix = f'modellang_core-{version}/'
    members = {
        item.removeprefix(prefix)
        for item in archive.getnames()
        if item.startswith(prefix)
    }
    # A namesake elsewhere in the tree cannot substitute for a moved suite.
    archived_tests = {
        name for name in members if name.startswith('tests/') and name.endswith('.py')
    }
    missing = test_paths - archived_tests
    unexpected = archived_tests - test_paths
    assert not missing, f'Missing Python sources: {sorted(missing)}'
    assert not unexpected, f'Unexpected test sources: {sorted(unexpected)}'
    package = json.loads(
        read_member(archive, f'modellang_core-{version}/sdk/node/package.json'),
    )
    assert package['version'] == public, 'Node SDK version differs from MODEL'
    assert package['name'] == '@dagitali/model' and package['license'] == 'MIT'
    license_text = (root / 'LICENSE').read_bytes()
    if (
        read_member(archive, f'modellang_core-{version}/sdk/node/LICENSE')
        != license_text
    ):
        raise SystemExit('Stale Node.js SDK license in source archive')
    for item in (
        'sdk-v1.json',
        'sdk-v1-cases.json',
        'benchmark-audiences.json',
        'benchmark-sdk.json',
        'execution-baseline.json',
        'conformance.json',
        'compatibility-baseline.json',
    ):
        assert json.loads(
            read_member(archive, f'modellang_core-{version}/spec/{item}'),
        ) == json.loads((root / 'spec' / item).read_text(encoding='utf8'))
    for name in [
        'spec/model.ebnf',
        'spec/conformance.json',
        'spec/compatibility-baseline.json',
        'tools/conformance.py',
        'tools/core_boundaries.py',
        'tools/benchmark_audiences.py',
        'tools/benchmark_sdk.py',
        'tests/README.md',
        'tests/conftest.py',
        'tests/e2e/test_e_installation.py',
        'tests/e2e/test_e_typed_client.py',
        'tests/meta/repository/test_m_conformance.py',
        'tests/support/cli.py',
        'tests/support/learning.py',
        'modellang_core/py.typed',
        'docs/python-style.md',
        'examples/reasoning.model',
        'examples/repl/reasoning.repl',
        'tests/integration/language/test_i_resolution.py',
        'tests/integration/language/test_i_syntax.py',
        'tests/integration/reasoning/test_i_evidence.py',
        'tests/integration/reasoning/test_i_execution.py',
        'tests/integration/reasoning/test_i_routing.py',
        'tests/integration/runtime/test_i_execution.py',
        'examples/probability/information.model',
        'examples/repl/information.repl',
        'tests/integration/math/test_i_information.py',
        'examples/math/fuzzy.model',
        'examples/repl/fuzzy.repl',
        'tests/integration/logic/test_i_fuzzy.py',
        'examples/modal/agents.model',
        'examples/repl/agents.repl',
        'tests/integration/test_i_agents.py',
        'examples/probability/causal.model',
        'examples/repl/causal.repl',
        'tests/unit/math/test_u_causal.py',
        'tests/integration/math/test_i_causal.py',
        'spec/sdk-v1.json',
        'spec/sdk-v1-cases.json',
        'examples/enterprise/Dockerfile',
        'examples/enterprise/orders.mjs',
        'examples/enterprise/orders.model',
        'examples/enterprise/orders.py',
        'sdk/node/package.json',
        'sdk/node/index.mjs',
        'sdk/node/test.mjs',
        'sdk/node/README.md',
        'tests/integration/sdk/test_i_sdk.py',
        'tests/integration/sdk/test_i_protocol.py',
        'examples/interop/geometry.model',
        'examples/interop/rows/books.csv',
        'examples/interop/rows/books.json',
        'examples/interop/rows/books.sparql.json',
        'examples/interop/rows/books.sql.json',
        'examples/interop/rows/mapping.json',
        'examples/interop/catalog.ttl',
        'tests/integration/natural_language/test_i_conversation.py',
        'tests/integration/reasoning/test_i_answers.py',
        'tests/integration/interactive/test_i_discourse.py',
        'tests/unit/logic/test_u_learning.py',
        'tests/integration/logic/test_i_learning.py',
        'tests/integration/logic/test_i_revision.py',
        'tests/integration/test_i_negation.py',
        'examples/repl/negation.repl',
        'examples/negation.model',
        'examples/math/category.model',
        'examples/repl/category.repl',
        'tests/integration/math/test_i_category.py',
        'examples/sciences/computer_science.model',
        'examples/repl/computer_science.repl',
        'tests/integration/tech/test_i_computer_science.py',
        'examples/sciences/astronomy.model',
        'examples/repl/astronomy.repl',
        'tests/integration/science/test_i_astronomy.py',
        'examples/sciences/meteorology.model',
        'examples/repl/meteorology.repl',
        'tests/integration/science/test_i_meteorology.py',
        'examples/sciences/geology.model',
        'examples/repl/geology.repl',
        'tests/integration/science/test_i_geology.py',
        'examples/sciences/biology.model',
        'examples/repl/biology.repl',
        'tests/integration/science/test_i_biology.py',
        'modellang_core/elements.csv',
        'tools/build_chemistry.py',
        'examples/sciences/chemistry.model',
        'examples/repl/chemistry.repl',
        'tests/integration/science/test_i_chemistry.py',
        'tests/integration/science/test_i_physics.py',
        'tools/check_roadmap.py',
        'tools/prepare_release.py',
        'tools/release_policy.py',
        'tools/release_records.py',
        'tools/release_version.py',
        'tools/test_dist.py',
        'tools/verify_distributions.py',
        'tests/meta/repository/test_m_delivery.py',
        'Makefile',
        '.make/common.mk',
        '.make/policy.mk',
        '.make/python.mk',
        'uv.lock',
        '.python-version',
        '.pre-commit-config.yaml',
        'docs/guardrails.md',
        'docs/publishing.md',
        f'docs/releases/v{public}.md',
        '.github/actions/setup-python-project/action.yml',
        '.github/workflows/pr.yml',
        '.github/workflows/cd.yml',
        'examples/sciences/physics.model',
        'examples/repl/physics.repl',
        'tools/build_si.py',
        'tests/unit/science/test_u_si.py',
        'tests/integration/science/test_i_si.py',
        'examples/repl/si.repl',
        'examples/sciences/si.model',
        'examples/repl/revision.repl',
        'examples/repl/learning.repl',
        'examples/repl/context.repl',
        'examples/repl/conversation.repl',
        'tests/integration/interactive/test_i_repl.py',
        'tests/integration/interactive/test_i_repl_help.py',
        'tests/integration/editor/test_i_workbench.py',
        'examples/repl/geometry.repl',
        'tests/integration/interactive/test_i_construct.py',
        'examples/construct/geometry.model',
        'examples/construct/geometry.modelsession',
        'examples/construct/geometry.modelproof',
        'tests/unit/interactive/test_u_comparison.py',
        'tests/integration/interactive/test_i_comparison.py',
        'tests/unit/interactive/test_u_explorer.py',
        'tests/integration/interactive/test_i_explorer.py',
        'tools/test_explorer.cjs',
        'examples/explorer/geometry.html',
        'examples/explorer/transfer.html',
        'examples/explorer/partial.html',
        'tests/integration/analogy/test_i_mapping.py',
        'tests/integration/analogy/test_i_suggestion.py',
        'tests/integration/analogy/test_i_theory.py',
        'tests/integration/analogy/test_i_transfer.py',
        'tests/integration/analogy/test_i_verification.py',
        'examples/analogy/examples.modeldb',
        'examples/analogy/transfer.model',
        'examples/analogy/translated.model',
        'tests/integration/cli/test_i_documents.py',
        'tests/integration/cli/test_i_main.py',
        'tests/integration/documents/test_i_citation.py',
        'tests/integration/documents/test_i_extraction.py',
        'tests/integration/documents/test_i_review.py',
        'tests/integration/documents/test_i_tracing.py',
        'examples/documents/examples.modeldb',
        'examples/documents/geometry.md',
        'examples/documents/geometry.model',
        'examples/documents/geometry-reviewed.model',
        'examples/documents/geometry.decisions.json',
        'examples/documents/geometry.review.json',
        'examples/documents/school.txt',
        'examples/documents/school.model',
        'tests/integration/interop/test_i_exchange.py',
        'tests/integration/interop/test_i_graphview.py',
        'tests/integration/interop/test_i_lean.py',
        'tests/integration/interop/test_i_structured.py',
        'tests/integration/interop/test_i_toon.py',
        'tests/integration/interop/test_i_vocabularies.py',
        'examples/lean/arithmetic.model',
        'examples/lean/arithmetic.lean',
        'examples/lean/shapes.lean',
        'examples/lean/counting.lean',
        'examples/lean/counting.model',
        'tests/integration/math/test_i_expressions.py',
        'tests/integration/logic/proofs/__init__.py',
        'tests/integration/logic/proofs/test_i_prover.py',
        'tests/integration/logic/proofs/test_i_search.py',
        'tests/integration/logic/proofs/test_i_solver.py',
        'tests/integration/logic/proofs/test_i_strategies.py',
        'examples/search/examples.modeldb',
        'examples/search/geometry.model',
        'examples/search/arithmetic.model',
        'examples/search/logic.model',
        'tests/unit/math/test_u_induction.py',
        'tests/unit/math/test_u_integers.py',
        'tests/unit/math/test_u_sequences.py',
        'tests/unit/math/test_u_symbolic.py',
        'tests/integration/math/test_i_induction.py',
        'tests/integration/math/test_i_integers.py',
        'tests/integration/math/test_i_sequences.py',
        'tests/integration/math/test_i_symbolic.py',
        'examples/induction/examples.modeldb',
        'examples/induction/trees.model',
        'examples/induction/triangular.model',
        'tests/integration/discovery/__init__.py',
        'tests/integration/discovery/test_i_analysis.py',
        'tests/integration/discovery/test_i_conjectures.py',
        'tests/integration/discovery/test_i_observations.py',
        'tests/integration/discovery/test_i_verification.py',
        'tests/integration/cli/test_i_discovery.py',
        'examples/discovery/examples.modeldb',
        'examples/discovery/relations.model',
        'examples/discovery/sequences.model',
        'examples/discovery/geometry.model',
        'tests/integration/math/test_i_probability.py',
        'examples/probability/examples.modeldb',
        'examples/probability/identities.model',
        'tests/integration/logic/test_i_arguments.py',
        'examples/logic/affirming-the-consequent.model',
        'examples/logic/modus-tollens.model',
        'tests/integration/logic/test_i_contexts.py',
        'tests/integration/logic/test_i_modal.py',
        'tests/integration/natural_language/test_i_modal.py',
        'examples/modal/weather.modeldb',
        'examples/modal/nontransitive.model',
        'examples/modal/weather.model',
        'tests/unit/logic/test_u_spatial.py',
        'tests/unit/logic/test_u_temporal.py',
        'tests/integration/logic/test_i_spatial.py',
        'tests/integration/logic/test_i_temporal.py',
        'examples/temporal/spatial.model',
        'examples/temporal/education.modeldb',
        'examples/temporal/geometry.model',
        'examples/temporal/alice.txt',
        'tests/integration/natural_language/test_i_passages.py',
        'examples/advanced/socrates.txt',
        'examples/advanced/mathematics.model',
        'tests/unit/ontology/test_u_concepts.py',
        'tests/integration/ontology/test_i_concepts.py',
        'tests/unit/natural_language/test_u_concepts.py',
        'tests/integration/natural_language/test_i_concepts.py',
        'examples/concepts/geometry.model',
        'examples/concepts/classes.txt',
        'examples/database/routes.modeldb',
        'examples/database/shared.modeldb',
        'examples/database/benchmark.json',
        'tests/integration/storage/test_i_database.py',
        'tests/integration/storage/test_i_migration.py',
        'tools/client/build.cjs',
        'tools/client/sbom.sh',
        'tools/client/test.cjs',
        'tests/integration/editor/test_i_workspace.py',
        *(
            f'projects/{name}/{file}'
            for name in ('fauna', 'jerry', 'rodents')
            for file in ('model.toml', 'model.lock', 'src/main.model')
        ),
        'projects/jerry/trust.toml',
        'projects/lesson/model.toml',
        'projects/lesson/model.lock',
        'projects/artifacts/lesson-1.0.0.modelpkg',
        'projects/geometry/src/main.model',
        'examples/semantics/scene.model',
        'examples/semantics/demo_adapter.py',
        'examples/proofs/deductions.model',
        'examples/proofs/deductions.modelproof',
        'examples/proofs/squares.model',
        'examples/proofs/squares.modelproof',
        'examples/standard.model',
        'tests/integration/test_i_release.py',
        'editors/vscode/package.json',
    ]:
        assert archive.getmember(prefix + name)
with ZipFile(editor) as vsix:
    if vsix.read('extension/ROADMAP.md') != roadmap:
        raise SystemExit('Stale ROADMAP.md in VSIX')
    meta = json.loads(vsix.read('extension/package.json'))
    for member in ('extension/package.json', 'extension.vsixmanifest'):
        if vsix.namelist().count(member) != 1:
            raise ValueError(f'{editor.name}: expected one {member}')
        verify_client_version(editor, member, vsix.read(member), public)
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
    for item in meta['contributes']['grammars'] + meta['contributes']['snippets']:
        json.loads(vsix.read('extension/' + item['path'].removeprefix('./')))
with tarfile.open(node) as node_package:
    if node_package.getnames().count('package/package.json') != 1:
        raise ValueError(f'{node.name}: expected one package/package.json')
    verify_client_version(
        node,
        'package/package.json',
        read_member(node_package, 'package/package.json'),
        public,
    )
    if read_member(node_package, 'package/LICENSE') != license_text:
        raise SystemExit('Stale MIT license in Node.js SDK')
    for item in ('index.mjs', 'package.json', 'README.md'):
        if (
            read_member(node_package, 'package/' + item)
            != (root / 'sdk' / 'node' / item).read_bytes()
        ):
            raise SystemExit(f'Stale {item} in Node package')
print('Validated MODEL', version)


# !SECTION
