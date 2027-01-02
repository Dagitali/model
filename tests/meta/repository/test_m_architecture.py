"""
:mod:`tests.meta.repository.test_m_architecture` module.

Enforce MODEL import boundaries without executing package code.
"""

import ast
import json
import sys
from collections import deque
from collections.abc import Iterable, Iterator
from graphlib import CycleError, TopologicalSorter
from importlib import import_module
from importlib.util import find_spec, resolve_name
from pathlib import Path
from typing import Self

import pytest

from . import ROOT

# SECTION: CONSTANTS

CLIENTS = {
    'cli',
    'contracts',
    '__main__',
    'editor',
    'interactive',
    'v1',
    'sdk',
}
ENGINES = {
    'reasoning',
    'logic',
    'math',
    'runtime',
}
# Package names permit all members. Dotted names permit only that leaf
# and its implicit package initializer.
EXECUTION_DEPENDENCIES: dict[str, set[str]] = {
    'interop': {'language', 'presentation.rendering'},
    'language': {'presentation.rendering'},
    'presentation': set(),
    'reasoning': {'language', 'presentation.explanations', 'presentation.rendering'},
    'runtime': {'language', 'presentation', 'reasoning.binding'},
}
SERVICES = (
    'cli',
    'discovery',
    'distribution',
    'documents',
    'editor',
    'interactive',
    'interop',
    'language',
    'ontology',
    'presentation',
    'reasoning',
    'runtime',
    'sdk',
    'storage',
    'verification',
)
SHARED_INTEGRATION = {
    'cli.analogy': 'analogy/test_i_verification.py',
    'cli.arguments': 'test_i_release.py',
    'cli.astronomy': 'science/test_i_astronomy.py',
    'cli.biology': 'science/test_i_biology.py',
    'cli.category': 'math/test_i_category.py',
    'cli.causal': 'math/test_i_causal.py',
    'cli.chemistry': 'science/test_i_chemistry.py',
    'cli.computer_science': 'tech/test_i_computer_science.py',
    'cli.database': 'storage/test_i_database.py',
    'cli.fuzzy': 'logic/test_i_fuzzy.py',
    'cli.geology': 'science/test_i_geology.py',
    'cli.help': 'test_i_release.py',
    'cli.information': 'math/test_i_information.py',
    'cli.meteorology': 'science/test_i_meteorology.py',
    'cli.modal': 'natural_language/test_i_modal.py',
    'cli.passages': 'natural_language/test_i_passages.py',
    'cli.physics': 'science/test_i_physics.py',
    'cli.probability': 'natural_language/test_i_probability.py',
    'cli.reasoning': 'reasoning/test_i_execution.py',
    'cli.registry': 'cli/test_i_main.py',
    'cli.repl': 'interactive/test_i_repl.py',
    'cli.reporting': 'cli/test_i_main.py',
    'cli.sdk': 'sdk/test_i_sdk.py',
    'cli.search': 'logic/proofs/test_i_search.py',
    'cli.selftest': 'cli/test_i_main.py',
    'cli.si': 'science/test_i_si.py',
    'cli.truth_tables': 'logic/test_i_truth_tables.py',
    'cli.verification': 'verification/test_i_certificates.py',
    'interactive.inference': 'logic/test_i_learning.py',
    'interactive.registry': 'interactive/test_i_repl.py',
    'interop.lean_proofs': 'interop/test_i_lean.py',
    'language.composition': 'interactive/test_i_repl.py',
    'language.diagnostics': 'sdk/test_i_sdk.py',
    'language.loading': 'language/test_i_resolution.py',
    'language.module_syntax': 'language/test_i_resolution.py',
    'language.provenance': 'storage/test_i_database.py',
    **{
        f'language.{name}': 'language/test_i_syntax.py'
        for name in (
            'constraints',
            'declarations',
            'domains',
            'native',
            'records',
            'results',
            'serialization',
            'signatures',
            'source',
            'validation',
        )
    },
    'math.distributions': 'math/test_i_probability.py',
    'math.measures': 'math/test_i_information.py',
    'presentation.analogy': 'analogy/test_i_verification.py',
    'presentation.explanations': 'reasoning/test_i_answers.py',
    'presentation.rendering': 'test_i_negation.py',
    'presentation.search': 'logic/proofs/test_i_search.py',
    'reasoning.binding': 'reasoning/test_i_execution.py',
    'reasoning.results': 'reasoning/test_i_execution.py',
    'reasoning.validation': 'reasoning/test_i_routing.py',
    'sdk.contracts': 'sdk/test_i_sdk.py',
    'sdk.requests': 'sdk/test_i_sdk.py',
    'runtime.reporting': 'runtime/test_i_execution.py',
}
DOMAINS = {
    'analogy': {
        'mapping': 'bind',
        'suggestion': 'suggest_analogies',
        'theory': 'Theory',
        'transfer': 'transfer_analogy',
        'verification': 'verify_analogy',
    },
    'cli': {
        'agents': 'command',
        'analogy': 'command',
        'arguments': 'parse_file_arguments',
        'astronomy': 'command',
        'biology': 'command',
        'category': 'command',
        'causal': 'command',
        'chemistry': 'command',
        'computer_science': 'command',
        'database': 'command',
        'discovery': 'command',
        'documents': 'command',
        'fuzzy': 'command',
        'geology': 'command',
        'guide': 'topic',
        'help': 'show_help',
        'information': 'command',
        'inspection': 'command',
        'main': 'main',
        'meteorology': 'command',
        'modal': 'command',
        'passages': 'command',
        'physics': 'command',
        'probability': 'command',
        'reasoning': 'command',
        'registry': 'command_module',
        'repairs': 'command',
        'repl': 'command',
        'reporting': 'run_report',
        'sdk': 'command',
        'search': 'command',
        'selftest': 'command',
        'si': 'command',
        'truth_tables': 'command',
        'verification': 'dispatch',
    },
    'discovery': {
        'analysis': 'analyze',
        'conjectures': 'prepare',
        'observations': 'summarize',
        'verification': 'check_goal',
    },
    'distribution': {
        'packages': 'Project',
        'resolver': 'Resolver',
        'storage': 'read_lock',
        'trust': 'verify_publishers',
    },
    'documents': {
        'citation': 'citations',
        'extraction': 'extract',
        'review': 'review_document',
        'tracing': 'trace_document',
    },
    'editor': {
        'document': 'Doc',
        'positions': 'span',
        'server': 'serve',
        'workbench': 'Workbench',
        'workspace': 'Workspace',
    },
    'interactive': {
        'comparison': 'compare_versions',
        'construct': 'ProofSession',
        'discourse': 'Context',
        'explorer': 'explore',
        'inference': 'infer',
        'registry': 'evaluate',
        'repl': 'Repl',
        'repl_help': 'lookup',
    },
    'interop': {
        'exchange': 'build',
        'graphview': 'diff',
        'lean': 'export_lean',
        'lean_proofs': 'lean',
        'structured': 'import_data',
        'toon': 'from_toon',
        'vocabularies': 'normalize',
    },
    'language': {
        'composition': 'merge',
        'constraints': 'validate',
        'declarations': 'bind',
        'diagnostics': 'SourceError',
        'domains': 'register',
        'introspection': 'grammar',
        'loading': 'load',
        'module_syntax': 'split',
        'native': 'compile_native',
        'provenance': 'manifest',
        'records': 'Module',
        'repairs': 'diagnose',
        'resolution': 'link',
        'results': 'DomainResults',
        'serialization': 'render',
        'signatures': 'read_schema',
        'source': 'tree',
        'syntax': 'parse',
        'validation': 'prepare',
    },
    'logic': {
        'arguments': 'explain_arguments',
        'contexts': 'evaluate',
        'formulas': 'Parser',
        'frames': 'validate_frame',
        'fuzzy': 'grade',
        'horn': 'close',
        'inference': 'extend',
        'learning': 'propose',
        'modal': 'Checker',
        'proofs': None,
        'revision': 'Snapshot',
        'spatial': 'check',
        'temporal': 'day',
        'truth_tables': 'truth_table',
    },
    'logic.proofs': {
        'prover': 'Prover',
        'search': 'search_proofs',
        'solver': 'check_claim',
        'strategies': 'build',
    },
    'math': {
        'algebra': 'polynomial',
        'category': 'check_table',
        'causal': 'evaluate',
        'distributions': 'Distribution',
        'expressions': 'Expression',
        'induction': 'collect',
        'information': 'entropy',
        'integers': 'compute',
        'measures': 'evaluate',
        'probability': 'Engine',
        'sequences': 'patterns',
        'symbolic': 'formula',
    },
    'math.expressions': {
        'evaluation': 'evaluate',
        'parser': 'Expression',
        'structures': 'Table',
        'validation': 'setup',
    },
    'natural_language': {
        'basic': 'encode',
        'concepts': 'encode',
        'conversation': 'translate',
        'lexicon': 'Lexicon',
        'modal': 'encode',
        'passages': 'compile_passage',
        'probability': 'encode',
        'semantics': 'read',
        'time': 'compile_time',
        'translation': 'compile_text',
    },
    'ontology': {
        'concepts': 'definition',
        'identity': 'align',
        'labels': 'dictionary_terms',
        'standard_library': 'search',
        'vocabulary': 'validate_dictionary',
    },
    'presentation': {
        'analogy': 'display_analogy',
        'explanations': 'explain',
        'rendering': 'render',
        'search': 'format_search',
    },
    'reasoning': {
        'answers': 'answer',
        'binding': 'bind',
        'evidence': 'Result',
        'execution': 'execute',
        'results': 'InferResult',
        'routing': 'Request',
        'validation': 'model_errors',
    },
    'runtime': {'execution': 'run', 'reporting': 'report'},
    'science': {
        'astronomy': 'BODIES',
        'biology': 'PHRASES',
        'chemistry': 'ELEMENTS',
        'geology': 'KINDS',
        'meteorology': 'Reading',
        'physics': 'Quantity',
        'si': 'convert',
    },
    'sdk': {
        'contracts': 'CheckResult',
        'mcp': 'serve',
        'protocol': 'serve',
        'requests': 'resolve_input',
        'rest': 'Server',
        'service': 'Service',
    },
    'storage': {
        'benchmark': 'measure',
        'database': 'Database',
        'limits': 'row_limit',
        'migration': 'migrate',
        'query': 'execute',
        'revision': 'RevisionStore',
    },
    'tech': {'computer_science': 'search'},
    'verification': {
        'certificates': 'certificate',
        'deduction': 'deduction_payload',
        'horn': 'derive',
        'serialization': 'output',
    },
}
type ImportSite = ast.Import | ast.ImportFrom | ast.Call
type Graph = dict[str, set[str]]

# !SECTION


# SECTION: FUNCTIONS


def check_boundaries(root: Path) -> None:
    """
    Check initialization cycles, client dependencies, and kernel isolation.

    Parameters
    ----------
    root : Path
        Package directory to inspect.

    Raises
    ------
    AssertionError
        A forbidden dependency path or a cycle in importer-first order.
    """
    initializers_to_check = {f'{root.name}.{service}' for service in SERVICES}
    files: dict[str, Path] = {}
    for path in sorted(root.rglob('*.py')):
        relative = path.relative_to(root.parent)
        module = (
            relative.parent if path.name == '__init__.py' else relative.with_suffix('')
        )
        name = '.'.join(module.parts)
        assert name not in files, (
            f'Ambiguous import: {name} maps to {files[name]} and {path}'
        )
        files[name] = path
    modules = set(files)
    packages = {name for name, path in files.items() if path.name == '__init__.py'}
    graph: Graph = {name: set() for name in files}
    cli = f'{root.name}.cli'
    runtime: Graph = {name: set() for name in files}
    eager: Graph = {name: set() for name in files}
    for name, path in files.items():
        package = name if path.name == '__init__.py' else name.rpartition('.')[0]
        tree = ast.parse(path.read_bytes(), filename=str(path))
        typing = typing_sites(tree)
        for node, immediate in imports(tree, loaders(tree)):
            dependencies = targets(node, package, modules)
            if (
                isinstance(node, ast.Call)
                and '<dynamic import>' in dependencies
                and name != f'{root.name}.kernel'
            ):
                dependencies = set(resolve_loader(node, tree, package).values())
            if (
                isinstance(node, ast.ImportFrom)
                and f'{root.name}.logic.horn' in dependencies
            ):
                for alias in node.names:
                    if alias.name in {'ID', 'TERM'}:
                        raise AssertionError(
                            f'Import tokens from lexical: {name} -> {root.name}.logic.horn.{alias.name}',
                        )
            # Entering a new package executes its initializer, even for an
            # explicit leaf import. Already active ancestors are not reloaded.
            initializers = {
                parent
                for target in dependencies
                for parent in packages
                if target.startswith(parent + '.')
                and name != parent
                and not name.startswith(parent + '.')
            }
            for target in sorted(dependencies | initializers):
                if (
                    immediate
                    and name in initializers_to_check
                    and not (name == cli and target == f'{cli}.main')
                    and target.partition('.')[0] not in sys.stdlib_module_names
                ):
                    raise AssertionError(f'Heavy initializer: {name} -> {target}')
                if name == f'{root.name}.kernel':
                    assert target.partition('.')[0] in sys.stdlib_module_names, (
                        f'Kernel isolation: {name} -> {target}'
                    )
                if target in modules:
                    graph[name].add(target)
                    if node not in typing:
                        runtime[name].add(target)
                    if immediate:
                        eager[name].add(target)

    startup = {f'{cli}.{part}' for part in ('main', 'arguments', 'help', 'registry')}
    for route in dependency_paths(eager, [cli]):
        target = route[-1]
        if target.removeprefix(root.name + '.').partition('.')[0] in CLIENTS - {'cli'}:
            raise AssertionError('Eager CLI client: ' + ' -> '.join(route))
        if target.startswith(cli + '.') and target not in startup:
            raise AssertionError('Eager CLI adapter: ' + ' -> '.join(route))
    for label, clients, forbidden in (
        ('Editor', {'editor'}, {'cli', '__main__'}),
        (
            'SDK',
            {'contracts', 'sdk', 'v1'},
            {'cli', '__main__', 'interactive', 'editor'},
        ),
        (
            'Shell',
            {'interactive'},
            {'cli', '__main__', 'sdk', 'contracts', 'v1', 'editor'},
        ),
    ):
        origins = sorted(
            name
            for name in modules
            if name.partition('.')[2].partition('.')[0] in clients
        )
        for route in dependency_paths(graph, origins):
            target = route[-1].partition('.')[2].partition('.')[0]
            if target in forbidden:
                destination = 'CLI' if target == 'cli' else target
                raise AssertionError(
                    f'{label} imports {destination}: ' + ' -> '.join(route),
                )

    # A domain reader can use records, but those records cannot call back
    # into that same reader, even through a function-local or typing import.
    native = f'{root.name}.language.'
    for name in sorted(modules):
        if name.startswith(native):
            for dependency in sorted(graph[name]):
                if not dependency.startswith(native) and name in graph[dependency]:
                    raise AssertionError(
                        f'Reciprocal language imports: {name} -> {dependency} -> {name}',
                    )

    discovery = {
        name
        for name in modules
        if name == f'{root.name}.discovery'
        or name.startswith(f'{root.name}.discovery.')
    }
    lower_layers = {
        'discovery',
        'language',
        'logic',
        'math',
        'numeric_syntax',
        'ontology',
        'science',
        'tech',
        'verification',
    }
    parsers_and_engines = (
        name
        for name in sorted(modules)
        if name.removeprefix(root.name + '.').partition('.')[0] in lower_layers
    )
    services = f'{root.name}.reasoning'
    for route in dependency_paths(graph, parsers_and_engines):
        if route[-1] == services or route[-1].startswith(services + '.'):
            raise AssertionError(
                'Parser or engine imports orchestration: ' + ' -> '.join(route),
            )

    # The syntax reader can reach package commands through the shared linker.
    # Stop there when following back edges from lower-level package services.
    package_services = graph.copy()
    package_services.pop(f'{root.name}.language.module_syntax', None)
    for source, forbidden in (
        (
            'documents.citation',
            {'documents.review', 'documents.tracing', 'documents.extraction'},
        ),
        ('documents.extraction', {'documents.review', 'documents.tracing'}),
        ('documents.review', {'documents.tracing'}),
        ('documents.tracing', {'documents.review'}),
        (
            'interop.lean',
            {
                'interop.exchange',
                'interop.graphview',
                'interop.toon',
                'interop.vocabularies',
            },
        ),
        (
            'interop.structured',
            {
                'interop.exchange',
                'interop.graphview',
                'interop.lean',
                'interop.toon',
                'interop.vocabularies',
            },
        ),
        ('interop.toon', {'interop.exchange', 'interop.graphview'}),
        ('interop.exchange', {'interop.graphview'}),
        (
            'interop.vocabularies',
            {'interop.exchange', 'interop.graphview', 'interop.lean', 'interop.toon'},
        ),
        ('cli.registry', {'interactive.repl', 'cli.repl'}),
        ('contracts', {'sdk.protocol', 'sdk.requests', 'v1'}),
        ('v1', {'sdk.protocol'}),
        ('sdk.contracts', {'sdk.protocol', 'sdk.requests', 'v1'}),
        ('sdk.requests', {'sdk.protocol', 'v1'}),
        ('interactive.registry', {'interactive.repl'}),
        ('interactive.explorer', {'interactive.repl', 'interactive.construct'}),
        (
            'science.si',
            {f'science.{name}' for name in DOMAINS['science'] if name != 'si'},
        ),
        ('interop.lean_proofs', {'interop.exchange', 'interop.lean'}),
        ('runtime.reporting', {'runtime.execution'}),
        ('reasoning.binding', {'runtime.execution', 'runtime.reporting'}),
        ('distribution.packages', {'runtime.execution', 'runtime.reporting'}),
        ('reasoning.routing', {'reasoning.execution', 'reasoning.evidence'}),
        ('reasoning.evidence', {'reasoning.execution', 'reasoning.routing'}),
        (
            'language.provenance',
            {'storage.database', 'verification.certificates'},
        ),
        (
            'verification.certificates',
            {'storage.database', 'verification.serialization'},
        ),
        ('storage.database', {'verification.certificates'}),
        ('storage.limits', {'storage.query', 'discovery'}),
        (
            'storage.revision',
            {'storage.database', 'storage.migration', 'storage.query'},
        ),
        ('storage.migration', {'storage.database'}),
        ('distribution.resolver', {'distribution.storage', 'distribution.packages'}),
        ('distribution.storage', {'distribution.packages'}),
        ('distribution.trust', {'distribution.packages'}),
        ('ontology.standard_library', {'ontology.identity', 'ontology.vocabulary'}),
        (
            'editor.positions',
            {
                'editor.document',
                'editor.workspace',
                'editor.workbench',
                'editor.server',
            },
        ),
        ('editor.document', {'editor.workspace', 'editor.workbench', 'editor.server'}),
        ('editor.workspace', {'editor.server', 'editor.workbench'}),
        ('editor.workbench', {'editor.server', 'editor.workspace'}),
    ):
        edges = package_services if source.startswith('distribution.') else graph
        for route in dependency_paths(edges, [f'{root.name}.{source}']):
            if route[-1].removeprefix(root.name + '.') in forbidden:
                raise AssertionError(
                    'Reversed service dependency: ' + ' -> '.join(route),
                )

    # Proof builders consume parsed inputs. Only assembly needs provenance,
    # and only the command adapter writes artifacts.
    for leaf in ('horn', 'deduction', 'serialization'):
        origin = f'{root.name}.verification.{leaf}'
        for route in dependency_paths(graph, [origin]):
            target = route[-1].removeprefix(root.name + '.')
            if route[-1] != origin and target.startswith(
                (
                    'verification.',
                    'language.',
                    'logic.proofs.',
                    'discovery.',
                    'storage.',
                ),
            ):
                raise AssertionError(
                    'Reversed service dependency: ' + ' -> '.join(route),
                )

    for route in dependency_paths(graph, sorted(discovery)):
        if route[-1].startswith(f'{root.name}.storage.'):
            raise AssertionError(
                'Reversed service dependency: ' + ' -> '.join(route),
            )

    engines = ENGINES.union(DOMAINS['logic'], DOMAINS['logic.proofs'])
    reasoning_packages = DOMAINS.keys() - CLIENTS
    reasoning = (
        name
        for name in sorted(modules)
        if (domain := name.partition('.')[2].partition('.')[0]) not in CLIENTS
        and (name.rpartition('.')[2] in engines or domain in reasoning_packages)
    )
    for route in dependency_paths(graph, reasoning):
        if CLIENTS.intersection(route[-1].split('.')[1:]):
            raise AssertionError('Reasoning imports client: ' + ' -> '.join(route))

    interactive = f'{root.name}.interactive'
    assert not eager.get(interactive), (
        'The interactive initializer must stay lightweight'
    )
    for route in dependency_paths(graph, [f'{interactive}.construct']):
        if route[-1] == f'{interactive}.repl':
            raise AssertionError('Proof session imports REPL: ' + ' -> '.join(route))

    for route in dependency_paths(graph, [f'{root.name}.logic.horn']):
        if route[-1] == f'{root.name}.science.biology':
            raise AssertionError('Horn imports biology: ' + ' -> '.join(route))

    syntax = f'{root.name}.language.source'
    readers = (
        f'{root.name}.{module}'
        for module in (
            'analogy.verification',
            'discovery.conjectures',
            'logic.modal',
            'math.probability',
            'logic.temporal',
            'natural_language.time',
        )
    )
    for route in dependency_paths(eager, readers):
        if route[-1] in {
            f'{root.name}.logic.contexts',
            f'{root.name}.logic.proofs.prover',
        }:
            raise AssertionError(
                'List reader loads proof engine: ' + ' -> '.join(route),
            )
    for route in dependency_paths(eager, [syntax, f'{root.name}.logic.contexts']):
        if route[-1] in {f'{root.name}.logic.horn', f'{root.name}.logic.proofs.prover'}:
            raise AssertionError(
                'Source parsing loads proof engine: ' + ' -> '.join(route),
            )

    recurrence = [f'{root.name}.math.{name}' for name in ('induction', 'sequences')]
    consumers = discovery | {
        f'{root.name}.storage.database',
        f'{root.name}.storage.query',
    }
    for route in dependency_paths(graph, recurrence):
        if route[-1] in consumers:
            raise AssertionError(
                'Recurrence imports consumer: ' + ' -> '.join(route),
            )

    orchestration = {
        f'{root.name}.logic.proofs.{name}'
        for name in ('prover', 'search', 'strategies')
    }
    for module, label in (
        ('math.symbolic', 'Symbolic translation'),
        ('logic.proofs.solver', 'Solver'),
    ):
        for route in dependency_paths(graph, [f'{root.name}.{module}']):
            if route[-1] in orchestration:
                raise AssertionError(
                    f'{label} imports proof engine: ' + ' -> '.join(route),
                )

    language = f'{root.name}.natural_language'
    layers = [f'{language}.{name}' for name in ('lexicon', 'semantics', 'translation')]
    for index, layer in enumerate(layers[:-1]):
        for route in dependency_paths(graph, [layer]):
            if route[-1] in layers[index + 1 :]:
                raise AssertionError(
                    'Reversed language dependency: ' + ' -> '.join(route),
                )

    evaluator = f'{root.name}.logic.modal'
    # Linking coordinates claims and calculations. Follow deferred imports
    # through engine helpers, stopping at the shared module linker.
    engine_graph = graph.copy()
    engine_graph.pop(f'{root.name}.language.resolution', None)

    # File commands go through the linker, but the math services must
    # never reach one another through shared helpers, even lazily.
    for source, forbidden in (
        ('information', {'probability'}),
        ('probability', {'information'}),
        ('measures', {'information', 'probability'}),
        ('distributions', {'information', 'probability', 'measures'}),
    ):
        start = f'{root.name}.math.{source}'
        targets_to_avoid = {f'{root.name}.math.{name}' for name in forbidden}
        for route in dependency_paths(engine_graph, [start]):
            if route[-1] in targets_to_avoid:
                raise AssertionError(
                    'Reversed math dependency: ' + ' -> '.join(route),
                )

    # Planning, observation, and goal checks meet only in analysis.
    # A candidate verdict does not require a portable certificate.
    for route in dependency_paths(engine_graph, sorted(discovery)):
        if route[-1].startswith(f'{root.name}.verification.'):
            raise AssertionError(
                'Discovery imports certificates: ' + ' -> '.join(route),
            )

    for leaf in ('conjectures', 'observations', 'verification'):
        origin = f'{root.name}.discovery.{leaf}'
        for route in dependency_paths(engine_graph, [origin]):
            if route[-1] in discovery and route[-1] not in {
                origin,
                f'{root.name}.discovery',
            }:
                raise AssertionError(
                    'Reversed service dependency: ' + ' -> '.join(route),
                )

    for route in dependency_paths(engine_graph, [f'{root.name}.storage.query']):
        if route[-1] in discovery:
            raise AssertionError('Query imports discovery: ' + ' -> '.join(route))

    learning = {f'{root.name}.logic.learning'}
    for origins, forbidden_modules in ((learning, discovery), (discovery, learning)):
        for route in dependency_paths(engine_graph, sorted(origins)):
            if route[-1] in forbidden_modules:
                raise AssertionError(
                    'Learning and discovery coupled: ' + ' -> '.join(route),
                )

    for engine in (
        'ontology.concepts',
        'logic.learning',
        'logic.spatial',
        'math.causal',
        'science.si',
        'logic.modal',
        'math.probability',
        'logic.temporal',
    ):
        for route in dependency_paths(engine_graph, [f'{root.name}.{engine}']):
            if route[-1].startswith(language + '.'):
                raise AssertionError('Engine imports adapter: ' + ' -> '.join(route))

    # Theory validation reaches analogy plans through the shared linker.
    # Check each implementation independently of that dispatch.
    analogy = f'{root.name}.analogy'
    for source, forbidden in (
        ('theory', {'mapping', 'suggestion', 'verification', 'transfer'}),
        ('mapping', {'suggestion', 'verification', 'transfer'}),
        ('suggestion', {'verification', 'transfer'}),
        ('verification', {'suggestion', 'transfer'}),
        ('transfer', {'suggestion'}),
    ):
        for route in dependency_paths(engine_graph, [f'{analogy}.{source}']):
            if route[-1].removeprefix(analogy + '.') in forbidden:
                raise AssertionError(
                    'Reversed analogy dependency: ' + ' -> '.join(route),
                )

    # Follow even deferred imports within logic. Outside it, the ontology
    # loader legitimately reaches search through analogy declarations.
    logic = f'{root.name}.logic'
    proofs = f'{logic}.proofs'
    internal = {
        name: deps
        for name, deps in graph.items()
        if name == logic or name.startswith(logic + '.')
    }
    for route in dependency_paths(eager | internal, [f'{logic}.frames']):
        if route[-1] in {evaluator, f'{language}.modal'}:
            raise AssertionError(
                'Frame construction imports modal evaluation: ' + ' -> '.join(route),
            )
    output = {
        f'{root.name}.runtime.execution',
        f'{root.name}.runtime.reporting',
        f'{root.name}.presentation.analogy',
        f'{root.name}.presentation.explanations',
        f'{root.name}.presentation.search',
        f'{root.name}.interop.lean_proofs',
    }
    for route in dependency_paths(internal, [f'{proofs}.search']):
        if route[-1] in output:
            raise AssertionError('Search imports output: ' + ' -> '.join(route))
    for route in dependency_paths(eager | internal, [f'{proofs}.prover']):
        if route[-1] == f'{proofs}.search':
            raise AssertionError('Prover imports search: ' + ' -> '.join(route))

    check_execution_dependencies(graph, root.name)

    # Include local and type-only edges within each self-contained service.
    assert not eager.get(proofs), 'The proof initializer must not load core modules'
    for package in (
        cli,
        proofs,
        interactive,
        f'{root.name}.sdk',
        f'{root.name}.discovery',
        f'{root.name}.interop',
        f'{root.name}.language',
        f'{root.name}.presentation',
        services,
        f'{root.name}.runtime',
        f'{root.name}.verification',
    ):
        members = {
            name
            for name in modules
            if name == package or name.startswith(package + '.')
        }
        for name in members:
            eager[name].update(graph[name] & members)
    try:
        TopologicalSorter(
            {name: sorted(deps) for name, deps in eager.items()},
        ).prepare()
    except CycleError as exc:
        cycle = ' -> '.join(reversed(exc.args[1]))
        raise AssertionError(f'Import cycle: {cycle}') from exc

    # An edge participates in a cycle exactly when its target reaches its
    # origin. Pin individual edges so even a shortcut within a cycle fails.
    baseline = Path(__file__).with_name('runtime_cycles.json')
    allowed = (
        json.loads(baseline.read_bytes()) if root == ROOT / 'modellang_core' else {}
    )
    remaining = {(a, b) for a, deps in allowed.items() for b in deps}
    for target in sorted(runtime):
        for route in dependency_paths(runtime, [target]):
            origin = route[-1]
            if target in runtime[origin]:
                edge = (
                    origin.removeprefix(root.name + '.'),
                    target.removeprefix(root.name + '.'),
                )
                if edge not in remaining:
                    raise AssertionError(
                        'New runtime cycle: ' + ' -> '.join((origin, *route)),
                    )
                remaining.remove(edge)
    assert not remaining, f'Remove retired runtime cycle edges: {sorted(remaining)}'


def check_execution_dependencies(
    graph: Graph,
    package: str,
) -> None:
    """
    Check transitive imports across execution services, including helpers.

    Parameters
    ----------
    graph : Graph
        All imports, including deferred and type-only dependencies.
    package : str
        Import name of the root package.

    Raises
    ------
    AssertionError
        If a service reaches a forbidden dependency.
    """
    for service, allowed in EXECUTION_DEPENDENCIES.items():
        prefix = f'{package}.{service}'
        roots = sorted(
            name for name in graph if name == prefix or name.startswith(prefix + '.')
        )
        initializers = {name.partition('.')[0] for name in allowed}
        for route in dependency_paths(graph, roots):
            target = route[-1].removeprefix(package + '.')
            domain = target.partition('.')[0]
            if domain == service or domain not in EXECUTION_DEPENDENCIES:
                continue
            if domain in allowed or target in allowed or target in initializers:
                continue
            raise AssertionError(
                'Forbidden execution dependency: ' + ' -> '.join(route),
            )


def check_service_inventory(
    root: Path,
    service: str,
) -> None:
    """
    Match a service tree and its suites to the declared package inventory.

    Parameters
    ----------
    root : Path
        Repository or fixture root.
    service : str
        Top-level package name.

    Raises
    ------
    AssertionError
        If a source or suite is missing or outside its declared path.
    """
    core = root / 'modellang_core'
    sources = {
        Path(*domain.split('.')) / f'{stem}.py'
        for domain, modules in DOMAINS.items()
        if domain == service or domain.startswith(service + '.')
        for stem in ('__init__', *modules)
    }
    actual = {p.relative_to(core) for p in (core / service).rglob('*.py')}
    assert sources == actual, f'{service} source mismatch: {sorted(sources ^ actual)}'
    for source in sorted(sources):
        for folder, prefix in [('unit', 'u'), ('integration', 'i')]:
            if prefix == 'i' and source.name == '__init__.py':
                continue
            suite = Path('tests') / folder / suite_path(source, prefix)
            assert (root / suite).is_file(), (
                f'{source.as_posix()} -> missing {suite.as_posix()}'
            )


def dependency_paths(
    graph: Graph,
    roots: Iterable[str],
) -> Iterator[tuple[str, ...]]:
    """
    Traverse imports from the selected modules in breadth-first order.

    Parameters
    ----------
    graph : Graph
        Dependencies including deferred imports.
    roots : iterable of str
        Modules where the boundary applies.

    Yields
    ------
    tuple of str
        A shortest import path to each reachable module.
    """
    queue: deque[tuple[str, ...]] = deque((name,) for name in roots)
    seen: set[str] = set()
    while queue:
        route = queue.popleft()
        current = route[-1]
        if current in seen:
            continue
        seen.add(current)
        yield route
        queue.extend((*route, dep) for dep in sorted(graph.get(current, ())))


def imports(
    node: ast.AST,
    names: set[str],
    eager: bool = True,
) -> Iterator[tuple[ImportSite, bool]]:
    """
    Distinguish module initialization from deferred and type-only imports.

    Parameters
    ----------
    node : ast.AST
        Syntax subtree to inspect.
    names : set of str
        Import functions bound in this module.
    eager : bool
        Whether this scope executes during import.

    Yields
    ------
    tuple
        Import statement or loader call and its initialization flag.
    """
    if isinstance(node, (ast.Import, ast.ImportFrom)):
        yield node, eager
        return
    if isinstance(node, ast.Call) and isinstance(node.func, (ast.Name, ast.Attribute)):
        if ast.unparse(node.func) in names:
            yield node, eager
    if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda)):
        # Defaults and decorators run in the enclosing scope. Only the
        # function body waits for invocation.
        body = {node.body} if isinstance(node, ast.Lambda) else set(node.body)
        for child in ast.iter_child_nodes(node):
            yield from imports(child, names, eager and child not in body)
        return
    if isinstance(node, ast.If) and ast.unparse(node.test) in {
        'TYPE_CHECKING',
        'typing.TYPE_CHECKING',
    }:
        for child in node.body:
            yield from imports(child, names, False)
        for child in node.orelse:
            yield from imports(child, names, eager)
        return
    for descendant in ast.iter_child_nodes(node):
        yield from imports(descendant, names, eager)


def loaders(tree: ast.Module) -> set[str]:
    """
    Collect names bound to standard import functions, including aliases.

    Parameters
    ----------
    tree : ast.Module
        Source module to scan without executing its imports.

    Returns
    -------
    set of str
        Qualified and directly imported loader names.
    """
    names = {'__import__'}
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                if alias.name == 'importlib':
                    names.add(f'{alias.asname or alias.name}.import_module')
        elif isinstance(node, ast.ImportFrom) and node.module == 'importlib':
            for alias in node.names:
                if alias.name == 'import_module':
                    names.add(alias.asname or alias.name)
    return names


def resolve_loader(
    site: ast.Call,
    tree: ast.Module,
    package: str,
) -> dict[str, str]:
    """
    Resolve the command registry and self-test dependency loop.

    Parameters
    ----------
    site : ast.Call
        Nonliteral loader call.
    tree : ast.Module
        Containing module.
    package : str
        Package for relative registry entries.

    Returns
    -------
    dict
        Selectors mapped to absolute imports.

    Raises
    ------
    ValueError
        If a new dynamic import requires review.
    """
    if not site.args:
        raise ValueError(f'Unresolved loader: {ast.unparse(site)}')
    if ast.unparse(site.args[0]) == 'COMMAND_MODULES[action]':
        registry = next(
            ast.literal_eval(node.value)
            for node in tree.body
            if isinstance(node, ast.Assign)
            and any(
                isinstance(n, ast.Name) and n.id == 'COMMAND_MODULES'
                for n in node.targets
            )
        )
        client = package.rsplit('.', 1)[-1]
        return {
            f'{client}: {action}': resolve_name(target, package)
            for action, target in registry.items()
        }
    for node in ast.walk(tree):
        if (
            isinstance(node, ast.For)
            and site in ast.walk(node)
            and ast.unparse(node.target) == ast.unparse(site.args[0])
        ):
            return {f'selftest: {dep}': dep for dep in ast.literal_eval(node.iter)}
    raise ValueError(f'Unresolved loader: {ast.unparse(site)}')


def suite_path(
    relative: Path,
    prefix: str,
) -> Path:
    """
    Locate a mirrored suite or the integration suite for a shared workflow.

    Parameters
    ----------
    relative : Path
        Source file relative to the core package.
    prefix : str
        Unit or integration test prefix.

    Returns
    -------
    Path
        Suite relative to its test layer.
    """
    qualified = '.'.join(relative.with_suffix('').parts)
    if prefix == 'i' and qualified in SHARED_INTEGRATION:
        return Path(SHARED_INTEGRATION[qualified])
    return relative.with_name(f'test_{prefix}_{relative.stem.strip('_')}.py')


def targets(
    node: ImportSite,
    package: str,
    modules: set[str],
) -> set[str]:
    """
    Resolve relative and absolute imports before applying local aliases.

    Parameters
    ----------
    node : ImportSite
        Import statement or standard import function call.
    package : str
        Containing package for relative names.
    modules : set of str
        Qualified names discovered in the source tree.

    Returns
    -------
    set of str
        Imported modules, distinguishing submodules from attributes.
    """
    if isinstance(node, ast.Call):
        keywords = {arg.arg: arg.value for arg in node.keywords}
        name_expr = node.args[0] if node.args else keywords.get('name')
        if not isinstance(name_expr, ast.Constant) or not isinstance(
            name_expr.value,
            str,
        ):
            return {'<dynamic import>'}
        base_expr = node.args[1] if len(node.args) > 1 else keywords.get('package')
        if isinstance(base_expr, ast.Constant) and isinstance(base_expr.value, str):
            package = base_expr.value
        return {resolve_name(name_expr.value, package)}
    if isinstance(node, ast.Import):
        return {alias.name for alias in node.names}
    base = resolve_name('.' * node.level + (node.module or ''), package)
    return {
        name if (name := f'{base}.{alias.name}') in modules else base
        for alias in node.names
    }


def typing_sites(tree: ast.Module) -> set[ast.AST]:
    """
    Identify imports guarded by TYPE_CHECKING.

    Parameters
    ----------
    tree : ast.Module
        Parsed module.

    Returns
    -------
    set
        Nodes excluded from runtime cycle checks.
    """
    return {
        child
        for node in ast.walk(tree)
        if isinstance(node, ast.If)
        and ast.unparse(node.test) in {'TYPE_CHECKING', 'typing.TYPE_CHECKING'}
        for item in node.body
        for child in ast.walk(item)
    }


# !SECTION


# SECTION: TESTS


class TestArchitecture:
    """Exercise the production graph and deliberately broken packages."""

    def test_core(self: Self) -> None:
        """Enforce the boundaries on the actual package."""
        root = ROOT / 'modellang_core'
        for service in SERVICES:
            check_service_inventory(ROOT, service)
        for module in ENGINES | CLIENTS | {'kernel'}:
            if module in DOMAINS:
                assert (root / module / '__init__.py').is_file(), module
                assert not (root / f'{module}.py').exists(), module
            else:
                assert (root / f'{module}.py').is_file(), module
        check_boundaries(root)

    @pytest.mark.parametrize(
        ('qualified', 'symbol'),
        [
            (f'{domain}.{module}', symbol)
            for domain, modules in DOMAINS.items()
            for module, symbol in modules.items()
        ]
        + [(name, None) for name in (*SERVICES, 'analogy', 'science')],
    )
    def test_domain_contract(
        self: Self,
        qualified: str,
        symbol: str | None,
    ) -> None:
        """
        Require canonical imports and mirrored suites at their current paths.

        Parameters
        ----------
        qualified : str
            Module or package path relative to modellang_core.
        symbol : str or None
            Representative export, or None for a namespace without exports.
        """
        domain, _, module = qualified.rpartition('.')
        name = f'modellang_core.{qualified}'
        relative = Path(*qualified.split('.'))
        package = qualified in DOMAINS
        source = ROOT / 'modellang_core' / relative
        expected = source / '__init__.py' if package else source.with_suffix('.py')
        imported = import_module(name)
        assert imported.__file__ == str(expected), name
        if package:
            assert not source.with_suffix('.py').exists()
        if symbol is not None:
            assert hasattr(imported, symbol), name
        if qualified == 'math.expressions':
            assert imported.Expression is import_module(f'{name}.parser').Expression

        # New and split modules do not necessarily share their former stem.
        former = {
            'sdk.requests': [Path('client_requests')],
            'cli.analogy': [Path('analogy_cli')],
            'cli.database': [Path('dbcli')],
            'cli.discovery': [Path('discovery_cli')],
            'cli.documents': [Path('document_cli')],
            'cli.verification': [Path('verification_cli')],
            'cli.search': [Path('search_cli')],
            'cli.selftest': [Path('selftest')],
            'distribution.storage': [Path('package_storage')],
            'science': [Path('physical_sciences')],
            'natural_language.concepts': [Path('concept_language')],
            'natural_language.conversation': [Path('conversation')],
            'natural_language.modal': [
                Path('modal_language'),
                Path('logic/modal_language'),
            ],
            'natural_language.passages': [Path('advanced')],
            'natural_language.probability': [Path('probability_language')],
            'natural_language.time': [Path('time_language')],
            'natural_language.semantics': [Path('semantics')],
            'language.source': [Path('source_syntax')],
            'language.loading': [Path('module_loading')],
            'language.resolution': [Path('modules')],
            'math.expressions': [Path('mathematics')],
        }.get(qualified, [])
        if (
            domain
            and domain not in {'cli', 'math.expressions', 'natural_language'}
            and qualified
            not in {
                'analogy.verification',
                'discovery.verification',
                'distribution.storage',
                'logic.proofs',
                'presentation.analogy',
                'sdk.contracts',
                'language.source',
                'language.loading',
                'language.resolution',
            }
        ):
            former.extend(parent / module for parent in relative.parent.parents)

        for old in former:
            obsolete = '.'.join(('modellang_core', *old.parts))
            assert find_spec(obsolete) is None, obsolete

        for layer, prefix in (('unit', 'u'), ('integration', 'i')):
            root = ROOT / 'tests' / layer
            if qualified in (
                'cli',
                'discovery',
                'editor',
                'language',
                'presentation',
                'reasoning',
                'sdk',
            ):
                assert not (root / f'test_{prefix}_{qualified}.py').exists()
            for old in former:
                suite = root / old.with_name(f'test_{prefix}_{old.name}.py')
                assert not suite.exists(), suite

            # Expressions share one integration suite. Proofs have one per engine.
            if layer == 'integration' and (
                (package and qualified != 'math.expressions')
                or qualified == 'math.algebra'
                or domain == 'math.expressions'
            ):
                continue
            suite = root / suite_path(relative.with_suffix('.py'), prefix)
            if package and layer == 'unit':
                assert not suite.exists(), suite
                suite = root / relative / 'test_u_init.py'
            assert (suite.parent / '__init__.py').is_file()
            assert suite.is_file(), suite

    @pytest.mark.parametrize(
        ('sources', 'expected'),
        [
            (
                {
                    'cli/__init__': 'from .main import main',
                    'cli/main': 'from . import discovery',
                    'cli/discovery': '',
                },
                'Eager CLI adapter: modellang_core.cli -> modellang_core.cli.main -> modellang_core.cli.discovery',
            ),
            (
                {
                    'interactive/repl': 'def feed():\n    from .. import bridge',
                    'bridge': 'from .cli.registry import command_module',
                    'cli/registry': '',
                },
                'Shell imports CLI: modellang_core.interactive.repl -> '
                'modellang_core.bridge -> modellang_core.cli.registry',
            ),
            (
                {
                    'v1': 'from . import bridge',
                    'bridge': 'def f():\n    from .cli import main',
                    'cli/__init__': '',
                },
                'SDK imports CLI: modellang_core.v1 -> modellang_core.bridge -> modellang_core.cli',
            ),
            (
                {
                    'cli/registry': 'def load():\n    from ..interactive import repl',
                    'interactive/repl': '',
                },
                'Reversed service dependency: modellang_core.cli.registry -> '
                'modellang_core.interactive.repl',
            ),
            (
                {
                    'editor/server': 'from .. import bridge',
                    'bridge': 'from .cli import main',
                    'cli/main': '',
                },
                'Editor imports CLI: modellang_core.editor.server -> '
                'modellang_core.bridge -> modellang_core.cli.main',
            ),
            (
                {
                    'sdk/requests': 'from .. import helper',
                    'helper': 'def load():\n    from .interactive import repl',
                    'interactive/repl': '',
                },
                'SDK imports interactive: modellang_core.sdk.requests -> '
                'modellang_core.helper -> modellang_core.interactive.repl',
            ),
            (
                {
                    'interactive/inference': 'from .. import v1',
                    'v1': '',
                },
                'Shell imports v1: modellang_core.interactive.inference -> modellang_core.v1',
            ),
            (
                {
                    'sdk/a': 'from typing import TYPE_CHECKING\nif TYPE_CHECKING:\n    from . import b',
                    'sdk/b': 'from . import a',
                },
                'Import cycle: modellang_core.sdk.a -> modellang_core.sdk.b -> modellang_core.sdk.a',
            ),
            (
                {
                    'reasoning/execution': 'from ..sdk.contracts import InferResult',
                    'sdk/contracts': '',
                },
                'Reasoning imports client: modellang_core.reasoning.execution -> '
                'modellang_core.sdk.contracts',
            ),
            (
                {
                    'reasoning/answers': 'from .. import bridge',
                    'bridge': 'from .cli.documents import command',
                    'cli/documents': '',
                },
                'Reasoning imports client: modellang_core.reasoning.answers -> modellang_core.bridge -> modellang_core.cli.documents',
            ),
            (
                {
                    'language/syntax': 'from .. import bridge',
                    'bridge': 'from .editor.server import serve',
                    'editor/server': '',
                },
                'Reasoning imports client: modellang_core.language.syntax -> modellang_core.bridge -> modellang_core.editor.server',
            ),
            (
                {
                    'reasoning/answers': 'from .. import bridge',
                    'bridge': 'def f():\n    from .reasoning import answers',
                },
                'New runtime cycle: modellang_core.reasoning.answers -> modellang_core.bridge -> modellang_core.reasoning.answers',
            ),
            (
                {
                    'cli/__init__': 'from .main import main',
                    'cli/main': 'from .. import bridge',
                    'bridge': 'def f(client=__import__("modellang_core.editor")): pass',
                    'editor/__init__': '',
                },
                'Eager CLI client: modellang_core.cli -> modellang_core.cli.main -> '
                'modellang_core.bridge -> modellang_core.editor',
            ),
            (
                {
                    'language/__init__': '@__import__("modellang_core.language.syntax")\ndef f(): pass',
                    'language/syntax': '',
                },
                'Heavy initializer: modellang_core.language -> modellang_core.language.syntax',
            ),
            (
                {'cli/a': 'def f():\n    from . import b', 'cli/b': 'from . import a'},
                'Import cycle: modellang_core.cli.a -> modellang_core.cli.b -> modellang_core.cli.a',
            ),
            (
                {
                    'reasoning/a': 'def f():\n    from . import b',
                    'reasoning/b': 'from . import a',
                },
                'Import cycle: modellang_core.reasoning.a -> modellang_core.reasoning.b -> modellang_core.reasoning.a',
            ),
            (
                {
                    'language/validation': 'from .. import bridge',
                    'bridge': 'def report():\n    from .runtime import reporting',
                    'runtime/reporting': '',
                },
                'Forbidden execution dependency: '
                'modellang_core.language.validation -> '
                'modellang_core.bridge -> '
                'modellang_core.runtime.reporting',
            ),
            (
                {
                    'presentation/search': 'from typing import TYPE_CHECKING\nif TYPE_CHECKING:\n    from ..language import syntax',
                    'language/syntax': '',
                },
                'Forbidden execution dependency: '
                'modellang_core.presentation.search -> '
                'modellang_core.language.syntax',
            ),
            (
                {
                    'reasoning/answers': 'from ..interop import lean_proofs',
                    'interop/lean_proofs': '',
                },
                'Forbidden execution dependency: '
                'modellang_core.reasoning.answers -> '
                'modellang_core.interop.lean_proofs',
            ),
            (
                {
                    'runtime/execution': 'from ..reasoning import execution',
                    'reasoning/execution': '',
                },
                'Forbidden execution dependency: '
                'modellang_core.runtime.execution -> '
                'modellang_core.reasoning.execution',
            ),
            (
                {
                    'interop/exchange': 'from importlib import import_module\nimport_module("modellang_core.runtime.execution")',
                    'runtime/execution': '',
                },
                'Forbidden execution dependency: '
                'modellang_core.interop.exchange -> '
                'modellang_core.runtime.execution',
            ),
            (
                {
                    'math/information': 'from . import helper',
                    'math/helper': 'def calc():\n    from .probability import engine',
                    'math/probability': '',
                },
                'Reversed math dependency: modellang_core.math.information -> '
                'modellang_core.math.helper -> modellang_core.math.probability',
            ),
            (
                {
                    'math/probability': 'from .information import evaluate',
                    'math/information': '',
                },
                'Reversed math dependency: modellang_core.math.probability -> '
                'modellang_core.math.information',
            ),
            (
                {
                    'presentation/search': 'def show():\n    from ..interactive import repl',
                    'interactive/repl': '',
                },
                'Reasoning imports client: modellang_core.presentation.search -> '
                'modellang_core.interactive.repl',
            ),
            (
                {
                    'storage/database': 'from ..language import provenance',
                    'language/provenance': 'def read():\n    from ..verification import certificates',
                    'verification/certificates': '',
                },
                'Reversed service dependency: modellang_core.language.provenance -> '
                'modellang_core.verification.certificates',
            ),
            (
                {
                    'verification/certificates': 'from .. import helper',
                    'helper': 'from .storage import database',
                    'storage/database': '',
                },
                'Reversed service dependency: modellang_core.verification.certificates -> '
                'modellang_core.helper -> modellang_core.storage.database',
            ),
            (
                {
                    'runtime/reporting': 'from .. import bridge',
                    'bridge': 'from .runtime.execution import run',
                    'runtime/execution': '',
                },
                'Reversed service dependency: modellang_core.runtime.reporting -> '
                'modellang_core.bridge -> modellang_core.runtime.execution',
            ),
            (
                {
                    'reasoning/evidence': 'def render():\n    from .execution import execute',
                    'reasoning/execution': '',
                },
                'Reversed service dependency: modellang_core.reasoning.evidence -> '
                'modellang_core.reasoning.execution',
            ),
            (
                {
                    'math/causal': 'from ..helper import compute',
                    'helper': 'def compute():\n    from .reasoning.routing import Request',
                    'reasoning/routing': '',
                },
                'Parser or engine imports orchestration: modellang_core.math.causal -> '
                'modellang_core.helper -> modellang_core.reasoning.routing',
            ),
            (
                {
                    'discovery/verification': 'from ..verification.certificates import pack',
                    'verification/certificates': '',
                },
                'Discovery imports certificates: modellang_core.discovery.verification -> '
                'modellang_core.verification.certificates',
            ),
            (
                {
                    'science/si': 'from .helper import unit',
                    'science/helper': 'def unit():\n    from .physics import Quantity',
                    'science/physics': '',
                },
                'Reversed service dependency: modellang_core.science.si -> '
                'modellang_core.science.helper -> modellang_core.science.physics',
            ),
            (
                {
                    'discovery/conjectures': 'from ..helper import plan',
                    'helper': 'def plan():\n    from .discovery.analysis import analyze',
                    'discovery/analysis': '',
                },
                'Reversed service dependency: modellang_core.discovery.conjectures -> '
                'modellang_core.helper -> modellang_core.discovery.analysis',
            ),
            (
                {
                    'verification/deduction': 'from ..helper import proof',
                    'helper': 'from typing import TYPE_CHECKING\nif TYPE_CHECKING:\n    from .language.syntax import Facts',
                    'language/syntax': '',
                },
                'Reversed service dependency: modellang_core.verification.deduction -> '
                'modellang_core.helper -> modellang_core.language.syntax',
            ),
            (
                {
                    'verification/serialization': 'from .certificates import pack',
                    'verification/certificates': '',
                },
                'Reversed service dependency: modellang_core.verification.serialization -> '
                'modellang_core.verification.certificates',
            ),
            (
                {
                    'analogy/__init__': '',
                    'analogy/verification': 'def verify():\n    from .transfer import transfer_analogy',
                    'analogy/transfer': '',
                },
                'Reversed analogy dependency: modellang_core.analogy.verification -> '
                'modellang_core.analogy.transfer',
            ),
            (
                {
                    'documents/__init__': '',
                    'documents/review': 'def show():\n    from ..cli.documents import command',
                    'cli/documents': '',
                },
                'Reasoning imports client: modellang_core.documents.review -> '
                'modellang_core.cli.documents',
            ),
            (
                {
                    'interop/__init__': '',
                    'interop/lean': 'def emit():\n    from .exchange import build',
                    'interop/exchange': '',
                },
                'Reversed service dependency: modellang_core.interop.lean -> '
                'modellang_core.interop.exchange',
            ),
            (
                {
                    'storage/__init__': '',
                    'storage/migration': 'def copy():\n    from .database import Database',
                    'storage/database': '',
                },
                'Reversed service dependency: modellang_core.storage.migration -> '
                'modellang_core.storage.database',
            ),
            (
                {
                    'storage/query': 'from ..discovery.analysis import discover',
                    'discovery/analysis': '',
                },
                'Query imports discovery: modellang_core.storage.query -> '
                'modellang_core.discovery.analysis',
            ),
            (
                {
                    'storage/__init__': '',
                    'discovery/__init__': '',
                    'discovery/analysis': 'def select():\n    from ..storage.query import row_limit',
                    'storage/query': '',
                },
                'Reversed service dependency: modellang_core.discovery.analysis -> '
                'modellang_core.storage.query',
            ),
            (
                {
                    'distribution/__init__': '',
                    'distribution/resolver': 'from . import helper',
                    'distribution/helper': 'def read():\n    from .packages import Project',
                    'distribution/packages': '',
                },
                'Reversed service dependency: modellang_core.distribution.resolver -> '
                'modellang_core.distribution.helper -> modellang_core.distribution.packages',
            ),
            (
                {
                    'ontology/__init__': '',
                    'ontology/standard_library': 'from .vocabulary import clean',
                    'ontology/vocabulary': '',
                },
                'Reversed service dependency: modellang_core.ontology.standard_library -> '
                'modellang_core.ontology.vocabulary',
            ),
            (
                {
                    'editor/__init__': '',
                    'editor/document': 'from . import helper',
                    'editor/helper': 'from .server import Server',
                    'editor/server': '',
                },
                'Reversed service dependency: modellang_core.editor.document -> '
                'modellang_core.editor.helper -> modellang_core.editor.server',
            ),
            (
                {
                    'interactive/__init__': '',
                    'interactive/construct': 'from .repl_help import lookup',
                    'interactive/repl_help': 'def lookup():\n    from .repl import Repl',
                    'interactive/repl': '',
                },
                'Proof session imports REPL: modellang_core.interactive.construct -> '
                'modellang_core.interactive.repl_help -> modellang_core.interactive.repl',
            ),
            (
                {
                    'logic/horn': 'from ..interactive.construct import ProofSession',
                    'interactive/construct': '',
                },
                'Reasoning imports client: modellang_core.logic.horn -> '
                'modellang_core.interactive.construct',
            ),
            (
                {
                    'natural_language/__init__': '',
                    'natural_language/semantics': 'def read():\n    from .translation import compile_passage',
                    'natural_language/translation': '',
                },
                'Reversed language dependency: modellang_core.natural_language.semantics -> '
                'modellang_core.natural_language.translation',
            ),
            (
                {'a': 'from .b import run', 'b': 'import modellang_core.a as a'},
                'Import cycle: modellang_core.a -> modellang_core.b -> modellang_core.a',
            ),
            (
                {
                    'logic': 'from . import helper',
                    'helper': 'def run():\n    from modellang_core import editor as ed',
                    'editor': '',
                },
                'Reasoning imports client: modellang_core.logic -> '
                'modellang_core.helper -> modellang_core.editor',
            ),
            (
                {
                    'logic/__init__': '',
                    'logic/frames': 'from . import helper',
                    'logic/helper': 'def run():\n    from .modal import Checker',
                    'logic/modal': '',
                },
                'Frame construction imports modal evaluation: modellang_core.logic.frames -> '
                'modellang_core.logic.helper -> modellang_core.logic.modal',
            ),
            (
                {
                    'ontology/concepts': 'def check():\n    from ..natural_language.concepts import encode',
                    'natural_language/concepts': '',
                },
                'Engine imports adapter: modellang_core.ontology.concepts -> '
                'modellang_core.natural_language.concepts',
            ),
            (
                {
                    'math/probability': 'def collect():\n    from ..natural_language.probability import encode',
                    'natural_language/probability': '',
                },
                'Engine imports adapter: modellang_core.math.probability -> '
                'modellang_core.natural_language.probability',
            ),
            (
                {
                    'logic/__init__': '',
                    'logic/modal': 'from .helper import describe',
                    'logic/helper': 'def describe():\n    from ..natural_language.modal import decode',
                    'natural_language/modal': 'from ..logic.modal import parse_formula',
                },
                'Engine imports adapter: modellang_core.logic.modal -> '
                'modellang_core.logic.helper -> modellang_core.natural_language.modal',
            ),
            (
                {
                    'logic/__init__': '',
                    'logic/proofs/__init__': '',
                    'logic/proofs/prover': 'from . import strategies',
                    'logic/proofs/strategies': 'def plan():\n    from .search import solve',
                    'logic/proofs/search': 'from .prover import Prover',
                },
                'Prover imports search: modellang_core.logic.proofs.prover -> '
                'modellang_core.logic.proofs.strategies -> modellang_core.logic.proofs.search',
            ),
            (
                {
                    'logic/__init__': '',
                    'logic/proofs/__init__': '',
                    'logic/proofs/prover': 'from . import strategies',
                    'logic/proofs/strategies': 'def build():\n    from .prover import Prover',
                },
                'Import cycle: modellang_core.logic.proofs.prover -> '
                'modellang_core.logic.proofs.strategies -> modellang_core.logic.proofs.prover',
            ),
            (
                {
                    'language/__init__': '',
                    'language/records': 'def lookup():\n    from ..labels import key',
                    'labels': 'from .language.records import Module',
                },
                'Reciprocal language imports: modellang_core.language.records -> '
                'modellang_core.labels -> modellang_core.language.records',
            ),
            (
                {
                    'language/__init__': '',
                    'language/syntax': 'def parse():\n    from .resolution import link',
                    'language/resolution': 'from .records import Facts',
                    'language/records': 'from typing import TYPE_CHECKING\nif TYPE_CHECKING:\n    from .syntax import parse',
                },
                'Import cycle: modellang_core.language.records -> modellang_core.language.syntax -> '
                'modellang_core.language.resolution -> modellang_core.language.records',
            ),
            (
                {
                    'logic/__init__': '',
                    'logic/proofs/__init__': '',
                    'logic/proofs/search': 'def run():\n    from ... import v1',
                    'v1': '',
                },
                'Reasoning imports client: modellang_core.logic.proofs.search -> '
                'modellang_core.v1',
            ),
            (
                {
                    'math/__init__': '',
                    'math/symbolic': 'from . import helper',
                    'math/helper': 'def run():\n    from ..logic.proofs.prover import Prover',
                    'logic/__init__': '',
                    'logic/proofs/prover': '',
                },
                'Symbolic translation imports proof engine: modellang_core.math.symbolic -> '
                'modellang_core.math.helper -> modellang_core.logic.proofs.prover',
            ),
            (
                {
                    'logic/__init__': '',
                    'logic/proofs/solver': 'from .. import helper',
                    'logic/helper': 'def run():\n    from .proofs.prover import Prover',
                    'logic/proofs/prover': '',
                },
                'Solver imports proof engine: modellang_core.logic.proofs.solver -> '
                'modellang_core.logic.helper -> modellang_core.logic.proofs.prover',
            ),
            (
                {
                    'logic/learning': 'from .helper import suggest',
                    'logic/helper': 'def suggest():\n    from ..discovery.analysis import analyze',
                    'discovery/analysis': '',
                },
                'Learning and discovery coupled: modellang_core.logic.learning -> '
                'modellang_core.logic.helper -> modellang_core.discovery.analysis',
            ),
            (
                {
                    'discovery/__init__': '',
                    'discovery/analysis': 'from ..logic.learning import propose',
                    'logic/learning': '',
                },
                'Learning and discovery coupled: modellang_core.discovery.analysis -> '
                'modellang_core.logic.learning',
            ),
            (
                {
                    'math/__init__': '',
                    'math/induction': 'from .helper import fit',
                    'math/helper': 'def fit():\n    from ..discovery.conjectures import prepare',
                    'discovery/conjectures': '',
                },
                'Recurrence imports consumer: modellang_core.math.induction -> '
                'modellang_core.math.helper -> modellang_core.discovery.conjectures',
            ),
            (
                {
                    'math/sequences': 'from ..storage.database import Database',
                    'storage/database': '',
                },
                'Recurrence imports consumer: modellang_core.math.sequences -> '
                'modellang_core.storage.database',
            ),
            (
                {
                    'math/induction': 'from ..storage.query import select',
                    'storage/query': '',
                },
                'Recurrence imports consumer: modellang_core.math.induction -> '
                'modellang_core.storage.query',
            ),
            (
                {
                    'analogy/__init__': '',
                    'analogy/verification': 'from ..logic.contexts import bullets',
                    'logic/__init__': '',
                    'logic/contexts': '',
                },
                'List reader loads proof engine: modellang_core.analogy.verification -> '
                'modellang_core.logic.contexts',
            ),
            (
                {
                    'math/probability': 'from ..helper import calls',
                    'helper': 'def calls():\n    from .reasoning.routing import Request',
                    'reasoning/routing': '',
                },
                'Parser or engine imports orchestration: modellang_core.math.probability -> '
                'modellang_core.helper -> modellang_core.reasoning.routing',
            ),
            (
                {
                    'language/__init__': '',
                    'language/source': 'from ..logic.horn import parse_atom',
                    'logic/__init__': '',
                    'logic/horn': '',
                },
                'Source parsing loads proof engine: modellang_core.language.source -> '
                'modellang_core.logic.horn',
            ),
            (
                {
                    'logic/__init__': '',
                    'logic/horn': 'from ..presentation.rendering import render',
                    'presentation/rendering': 'def render():\n    from ..science.biology import sentence',
                    'science/__init__': '',
                    'science/biology': '',
                },
                'Horn imports biology: modellang_core.logic.horn -> '
                'modellang_core.presentation.rendering -> modellang_core.science.biology',
            ),
            (
                {
                    'logic/__init__': '',
                    'logic/proofs/search': 'from .. import helper',
                    'logic/helper': 'def show():\n    from ..presentation.search import format_search',
                    'presentation/search': '',
                },
                'Search imports output: modellang_core.logic.proofs.search -> '
                'modellang_core.logic.helper -> modellang_core.presentation.search',
            ),
            (
                {
                    'logic/__init__': '',
                    'logic/horn': '',
                    'logic/formulas': 'from .horn import ID as identifier',
                },
                'Import tokens from lexical: modellang_core.logic.formulas -> '
                'modellang_core.logic.horn.ID',
            ),
            (
                {'prover': 'from .cli import main', 'cli': ''},
                'Reasoning imports client: modellang_core.prover -> modellang_core.cli',
            ),
            (
                {'kernel': 'from . import logic', 'logic': ''},
                'Kernel isolation: modellang_core.kernel -> modellang_core.logic',
            ),
            (
                {'kernel': 'def replay():\n    import rdflib'},
                'Kernel isolation: modellang_core.kernel -> rdflib',
            ),
            (
                {
                    'a': 'import importlib as lib\nlib.import_module(".b", __package__)',
                    'b': 'from . import a',
                },
                'Import cycle: modellang_core.a -> modellang_core.b -> modellang_core.a',
            ),
            (
                {
                    'logic': 'from importlib import import_module as load\n'
                    'def run():\n    load(name=".editor", package="modellang_core")',
                    'editor': '',
                },
                'Reasoning imports client: modellang_core.logic -> modellang_core.editor',
            ),
            (
                {'kernel': 'def replay():\n    __import__("rdflib")'},
                'Kernel isolation: modellang_core.kernel -> rdflib',
            ),
            (
                {'kernel': 'def replay(name):\n    __import__(name)'},
                'Kernel isolation: modellang_core.kernel -> <dynamic import>',
            ),
            (
                {'science': '', 'science/__init__': ''},
                'Ambiguous import: modellang_core.science',
            ),
            (
                {
                    'science/__init__': '',
                    'science/geology': 'from .. import cli',
                    'cli': '',
                },
                'Reasoning imports client: modellang_core.science.geology -> '
                'modellang_core.cli',
            ),
            (
                {
                    'engines/__init__': '',
                    'engines/logic': 'from ..physics import Quantity',
                    'physics': 'from .shared.physics import Quantity as Quantity',
                    'shared/__init__': '',
                    'shared/physics': 'from ..clients import editor',
                    'clients/__init__': '',
                    'clients/editor': '',
                },
                'Reasoning imports client: modellang_core.engines.logic -> '
                'modellang_core.physics -> modellang_core.shared.physics -> '
                'modellang_core.clients.editor',
            ),
            (
                {
                    'logic/__init__': '',
                    'logic/proofs/prover': 'from ...shared.physics import Quantity',
                    'shared/__init__': 'from ..cli import main',
                    'shared/physics': '',
                    'cli': '',
                },
                'Reasoning imports client: modellang_core.logic.proofs.prover -> '
                'modellang_core.shared -> modellang_core.cli',
            ),
            (
                {
                    'engines/__init__': 'from .logic import solve',
                    'engines/logic': 'from .. import bridge',
                    'bridge': 'from .engines import solve',
                },
                'Import cycle: modellang_core.bridge -> modellang_core.engines -> '
                'modellang_core.engines.logic -> modellang_core.bridge',
            ),
            (
                {
                    'engines/__init__': '',
                    'engines/logic': 'from ..shared import Quantity',
                    'shared/__init__': 'from .physics import Quantity',
                    'shared/physics': 'from .. import editor',
                    'editor': '',
                },
                'Reasoning imports client: modellang_core.engines.logic -> '
                'modellang_core.shared -> modellang_core.shared.physics -> '
                'modellang_core.editor',
            ),
        ],
        ids=[
            'lazy-cli',
            'shell-cli',
            'sdk-cli',
            'registry-shell',
            'editor-cli',
            'sdk-shell',
            'shell-v1',
            'sdk-typing-cycle',
            'execution-sdk',
            'answers-cli',
            'syntax-editor',
            'runtime-cycle',
            'cli-default-client',
            'language-decorator',
            'cli-cycle',
            'reasoning-cycle',
            'language-to-runtime',
            'presentation-to-language',
            'reasoning-to-interop',
            'runtime-to-reasoning',
            'interop-to-runtime',
            'information-probability',
            'probability-information',
            'formatter-repl',
            'provenance-certificates',
            'certificates-database',
            'reporting-execution',
            'evidence-execution',
            'causal-routing',
            'discovery-certificate',
            'si-physics',
            'conjectures-analysis',
            'deduction-parser',
            'serialization-assembly',
            'analogy-verification-transfer',
            'document-terminal',
            'lean-rdf',
            'migration-database',
            'query-discovery',
            'discovery-query',
            'resolver-command',
            'standard-vocabulary',
            'document-server',
            'proof-session-repl',
            'engine-interactive-client',
            'deferred-language-translation',
            'cycle',
            'indirect-editor',
            'indirect-frame-evaluator',
            'deferred-concepts-adapter',
            'deferred-probability-adapter',
            'indirect-modal-adapter',
            'indirect-proof-search',
            'deferred-proof-cycle',
            'reciprocal-language-imports',
            'deferred-language-cycle',
            'proof-sdk-client',
            'indirect-symbolic-prover',
            'indirect-solver-prover',
            'indirect-learning-discovery',
            'discovery-learning',
            'indirect-induction-discovery',
            'sequence-database',
            'induction-query',
            'list-reader-contexts',
            'engine-routing',
            'source-syntax-horn',
            'indirect-horn-biology',
            'indirect-search-output',
            'horn-token-alias',
            'cli',
            'kernel-core',
            'kernel-third-party',
            'dynamic-cycle',
            'dynamic-editor',
            'dynamic-kernel',
            'unknown-kernel',
            'ambiguous-module',
            'domain-client',
            'nested-compatibility-export',
            'implicit-initializer',
            'initializer-cycle',
            'package-export',
        ],
    )
    def test_forbidden_import(
        self: Self,
        tmp_path: Path,
        sources: dict[str, str],
        expected: str,
    ) -> None:
        """
        Require a diagnostic that traces each forbidden import.

        Parameters
        ----------
        tmp_path : Path
            Isolated fixture directory.
        sources : dict
            Module names and Python sources.
        expected : str
            Violation and complete dependency path.
        """
        root = tmp_path / 'modellang_core'
        root.mkdir()
        for name, source in sources.items():
            path = root / f'{name}.py'
            path.parent.mkdir(exist_ok=True, parents=True)
            path.write_text(source, encoding='utf-8')
        with pytest.raises(AssertionError) as caught:
            check_boundaries(root)
        assert expected in str(caught.value)

    @pytest.mark.parametrize('service', SERVICES)
    def test_initializer(
        self: Self,
        tmp_path: Path,
        service: str,
    ) -> None:
        """
        Reject a re-export that loads a service during initialization.

        Parameters
        ----------
        tmp_path : Path
            Isolated package tree.
        service : str
            Namespace that must stay lightweight.
        """
        root = tmp_path / 'modellang_core'
        package = root / service
        package.mkdir(parents=True)
        (package / '__init__.py').write_text('from .helper import run')
        (package / 'helper.py').touch()
        with pytest.raises(AssertionError) as caught:
            check_boundaries(root)
        name = f'{root.name}.{service}'
        assert str(caught.value) == f'Heavy initializer: {name} -> {name}.helper'

    @pytest.mark.parametrize(
        ('service', 'missing'),
        [
            ('interop', 'tests/unit/interop/test_u_lean_proofs.py'),
            ('presentation', 'tests/unit/presentation/test_u_rendering.py'),
            ('runtime', 'tests/unit/runtime/test_u_execution.py'),
            ('language', 'tests/integration/language/test_i_syntax.py'),
            ('reasoning', 'tests/unit/reasoning/test_u_execution.py'),
            ('cli', 'tests/integration/cli/test_i_main.py'),
            ('interactive', 'tests/unit/interactive/test_u_registry.py'),
            ('sdk', 'tests/unit/sdk/test_u_requests.py'),
            ('sdk', 'tests/integration/sdk/test_i_protocol.py'),
        ],
    )
    def test_missing_suite(
        self: Self,
        tmp_path: Path,
        service: str,
        missing: str,
    ) -> None:
        """
        Reject a misplaced suite even when the filename matches.

        Parameters
        ----------
        tmp_path : Path
            Isolated checkout.
        service : str
            Package under test.
        missing : str
            Suite placed at the wrong depth.
        """
        for stem in ('__init__', *DOMAINS[service]):
            source = Path(service) / f'{stem}.py'
            for path in (
                Path('modellang_core') / source,
                Path('tests/unit') / suite_path(source, 'u'),
                Path('tests/integration') / suite_path(source, 'i'),
            ):
                if path == Path(missing):
                    path = path.parent.parent / path.name
                (tmp_path / path).parent.mkdir(parents=True, exist_ok=True)
                (tmp_path / path).touch()
        with pytest.raises(AssertionError) as caught:
            check_service_inventory(tmp_path, service)
        assert missing in str(caught.value)

    def test_nested_service(
        self: Self,
        tmp_path: Path,
    ) -> None:
        """
        Reject an unregistered implementation below a service directory.

        Parameters
        ----------
        tmp_path : Path
            Isolated checkout.
        """
        service = tmp_path / 'modellang_core/reasoning'
        (service / 'nested').mkdir(parents=True)
        for stem in ('__init__', *DOMAINS['reasoning'], 'nested/routing'):
            (service / f'{stem}.py').touch()
        with pytest.raises(AssertionError, match='nested.*routing'):
            check_service_inventory(tmp_path, 'reasoning')

    def test_package_export(
        self: Self,
        tmp_path: Path,
    ) -> None:
        """
        Allow a package initializer to expose a nested implementation.

        Parameters
        ----------
        tmp_path : Path
            Temporary package root.
        """
        root = tmp_path / 'modellang_core'
        package = root / 'science'
        package.mkdir(parents=True)
        (package / '__init__.py').write_text(
            'from .physics import Quantity as Quantity',
            encoding='utf-8',
        )
        (package / 'physics.py').write_text(
            'from .si import Quantity',
            encoding='utf-8',
        )
        (package / 'si.py').write_text('class Quantity: pass', encoding='utf-8')
        check_boundaries(root)


# !SECTION
