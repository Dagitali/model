"""
:mod:`tests.integration.interactive.test_i_explorer` module.

Test graph projections of reasoning results.

Notes
-----
Cover proof references, unresolved goals, and escaping in exported views.
"""

import hashlib
import json
from collections.abc import Mapping
from typing import Any, Self
from unittest.mock import patch

import pytest

from modellang_core import explore, explorer_html
from modellang_core.language.validation import checked
from tests import EXAMPLES
from tests.support import checked_field
from tests.support.cli import cli_error, cli_output, invoke_json
from tests.support.package_workspace import PackageWorkspace
from tests.support.workspace import FileSuite

# SECTION: CONSTANTS


PLAN = EXAMPLES / 'analogy/transfer.model'


# !SECTION


# SECTION: FUNCTIONS


def pairs(g: Mapping[str, Any]) -> set[tuple[str, str]]:
    """
    Collect the endpoint labels of each directed edge.

    Parameters
    ----------
    g : mapping
        Explorer view containing nodes and directed edges.

    Returns
    -------
    set
        Directed pairs of node labels.
    """
    return {
        (g['nodes'][e['source']]['label'], g['nodes'][e['target']]['label'])
        for e in g['edges']
    }


def view(
    example: str,
    title: str,
) -> dict[str, Any]:
    """
    Select a named graph view from an example.

    Parameters
    ----------
    example : str
        Base name of the example file.
    title : str
        Heading to display.

    Returns
    -------
    dict
        Graph with the requested title.
    """
    views = explore(EXAMPLES / (example + '.model'))['views']
    assert isinstance(views, list)
    graph = next(g for g in views if g['title'] == title)
    assert isinstance(graph, dict)
    return graph


# !SECTION


# SECTION: TESTS


class TestDictionaryGraph(PackageWorkspace):
    """Follow a proof across two independently published dictionaries."""

    def test_imported_rule(self: Self) -> None:
        """Link the applied rule to its package and transitive import."""
        cli_output('lock', self.app, '--offline')
        data = explore(self.main)
        views = {v['title']: v for v in checked_field(data, 'views', list)}
        sources = views['Dependencies']
        assert ('Foundation 1.2.0', 'Geometry 0.4.2') in pairs(sources)
        (rule,) = (n for n in views['Proof trees']['nodes'] if n['kind'] == 'Rule')
        assert rule['label'] == 'is_a(Square,b.Polygon)'
        assert rule['line'] == 9
        assert sources['nodes'][rule['sources'][0]]['package']['name'] == 'geometry'

    def test_sources(self: Self) -> None:
        """Resolve each premise against the exact offline package lock."""
        app = self.root / 'jerry'
        cli_output('lock', app, '--offline')
        locked = json.loads((app / 'model.lock').read_bytes())['packages']
        data = explore(app / 'src/main.model')
        views = {v['title']: v for v in checked_field(data, 'views', list)}
        sources = views['Dependencies']
        assert pairs(sources) == {
            ('Rodents 1.0.0', 'Lesson'),
            ('Fauna 1.0.0', 'Lesson'),
        }
        for node in sources['nodes'][1:]:
            package = node['package']
            record = locked[package['name']]
            for field in ('publisher', 'version', 'sha256'):
                assert package[field] == record[field]
            assert 'source' not in package
        tree = views['Proof trees']
        assert tree['nodes'][views['Proofs']['nodes'][0]['tree']]['kind'] == 'Goal'
        assert {
            n['line']: {sources['nodes'][i]['namespace'] for i in n['sources']}
            for n in tree['nodes']
            if 'line' in n
        } == {
            6: {'Lesson', 'Rodents'},
            9: {'Lesson', 'Rodents'},
            10: {'Lesson', 'Rodents', 'Fauna'},
        }
        assert str(self.root) not in explorer_html(data)


class TestExplorer:
    """Exercise graph projections of reasoning results."""

    def test_arithmetic(self: Self) -> None:
        """Display arithmetic evidence."""
        g = view('search/arithmetic', 'Proofs')
        assert 'Natural' in g['nodes'][0]['detail']
        assert g['nodes'][0]['status'] == 'PROVED'

    def test_changed_endpoint(self: Self) -> None:
        """Reject a source edited after the comparison was verified."""
        plan = PLAN.read_text(encoding='utf-8')
        program = checked(plan, PLAN)
        with (
            patch('modellang_core.interactive.explorer.checked', return_value=program),
            patch(
                'modellang_core.interactive.explorer.read_buffer',
                return_value='changed',
            ),
            pytest.raises(ValueError, match='ontology changed during comparison'),
        ):
            explore(PLAN, source=plan)

    def test_empty(self: Self) -> None:
        """Reject an empty ontology without creating placeholder views."""
        with pytest.raises(ValueError, match='no object relationships'):
            explore('empty.model', source='ontology: Empty\nversion: 1\n')

    def test_escaping(self: Self) -> None:
        """Escape embedded graph data."""
        data = explore(PLAN)
        data['name'] = '</script><script>alert(1)</script>'
        html = explorer_html(data)
        assert html.count('</script>') == 1
        assert 'innerHTML' not in html
        assert '/*DATA*/' not in html
        assert "default-src 'none'" in html

    def test_fact_support(self: Self) -> None:
        """Keep the namespace and location in the evidence for a fact."""
        proofs = view('search/geometry', 'Proofs')
        (fact,) = (node for node in proofs['nodes'] if node['kind'] == 'Fact')
        assert fact['scope'] == 'Geometry'
        assert fact['detail'].startswith('Geometry fact line ')
        assert (fact['label'], 'tile_shape') in pairs(proofs)
        snapshot = EXAMPLES / 'explorer/geometry.html'
        data = snapshot.read_text(encoding='utf8').split('const data=', 1)[1]
        saved, _ = json.JSONDecoder().raw_decode(data)
        proof = next(v for v in saved['views'] if v['title'] == 'Proofs')
        assert any(
            node['kind'] == 'Fact' and node['detail'] == fact['detail']
            for node in proof['nodes']
        )

    def test_inference(self: Self) -> None:
        """Trace inference edges."""
        g = view('analogy/ecology', 'Inferences')
        assert pairs(g) == {
            ('Oak is a Tree', 'Oak is a Plant'),
            ('Oak is a Plant', 'Oak is a Organism'),
        }
        assert sum(n['kind'] == 'Derived' for n in g['nodes']) == 2

    def test_lemma(self: Self) -> None:
        """Show lemma dependencies."""
        g = view('search/logic', 'Proofs')
        assert ('bird_animal', 'nonanimal') in pairs(g)
        assert 'step 1' in g['nodes'][0]['detail']
        assert 'assumption 1 (class:Logic.Bird(?x))' in g['nodes'][0]['detail']

    def test_mappings(self: Self) -> None:
        """Display theory mappings."""
        g = view('analogy/transfer', 'Analogies')
        assert ('Tree', 'Graduate') in pairs(g)
        assert sum(e['label'] == 'maps to' for e in g['edges']) == 7
        assert sum(n['status'] == 'PROVED' for n in g['nodes']) == 6

    def test_namespace_is_not_a_kind(self: Self) -> None:
        """Keep fact and rule supports distinct in an ontology named rule."""
        path = EXAMPLES / 'search/geometry.model'
        source = path.read_text(encoding='utf8').replace('Geometry', 'rule')
        views = checked_field(explore(path, source=source), 'views', list)
        proofs = next(v for v in views if v['title'] == 'Proofs')
        assert {node['kind'] for node in proofs['nodes']} == {
            'Fact',
            'Rule',
            'Theorem',
        }

    def test_numeric_value(self: Self) -> None:
        """Distinguish a numeric literal from its subject in a signed fact."""
        graph = view('negation', 'Ontology')
        kinds = {node['label']: node['kind'] for node in graph['nodes']}
        assert kinds['3'] == 'Value'
        assert kinds['Tile'] == 'Individual'
        assert ('Tile', '3') in pairs(graph)

    def test_ontology(self: Self) -> None:
        """Inspect the ontology graph."""
        links = pairs(view('analogy/ecology', 'Ontology'))
        assert {
            ('Tree', 'Plant'),
            ('Oak', 'Tree'),
            ('Oak', 'Meadow'),
            ('Plant', 'grows_in'),
            ('grows_in', 'Habitat'),
        } <= links

    def test_proof_tree(self: Self) -> None:
        """Trace a reused lemma through steps and local assumptions."""
        graph = view('search/logic', 'Proof trees')
        bird = 'class:Logic.Bird(?x)'
        feathers = 'class:Logic.Feathered(?x)'
        animal = 'class:Logic.Animal(?x)'
        assert {
            (bird, feathers),
            ('feathers', feathers),
            (feathers, animal),
            ('living', animal),
            (animal, 'bird_animal'),
            ('bird_animal', 'Not(Not(class:Logic.Animal(?x)))'),
        } <= pairs(graph)
        assert (
            sum(
                n['label'] == bird and n['kind'] == 'Assumption' for n in graph['nodes']
            )
            == 3
        )

    def test_propositions(self: Self) -> None:
        """Show proposition declarations without inventing truth values."""
        source = 'ontology: Signals\nversion: 1\npropositions:\n  - Ready\n'
        data = explore('signals.model', source=source)
        (ontology,) = checked_field(data, 'views', list)
        assert ontology['title'] == 'Ontology'
        (node,) = ontology['nodes']
        assert node['kind'] == 'Proposition'
        assert node['detail'] == 'Signals.Ready'
        assert not node['status']
        assert not ontology['edges']
        assert (
            view('logic/affirming-the-consequent', 'Proofs')['nodes'][0]['status']
            == 'UNKNOWN'
        )

    def test_references(self: Self) -> None:
        """Resolve graph references."""
        for source in [
            'standard.model',
            'geometry.model',
            'analogy/transfer.model',
            'analogy/partial.model',
            'search/logic.model',
        ]:
            for g in checked_field(explore(EXAMPLES / source), 'views', list):
                assert [n['id'] for n in g['nodes']] == list(range(len(g['nodes'])))
                for e in g['edges']:
                    for k in ('source', 'target'):
                        assert e[k] in range(len(g['nodes']))

    def test_repeated_goal(self: Self) -> None:
        """Keep a shared goal's evidence identical across repeated requests."""
        path = EXAMPLES / 'search/geometry.model'
        goal = '  - Tile is_a Polygon\n'
        source = path.read_text(encoding='utf-8') + 'proofs:\n' + goal
        single = explore(path, source=source)
        repeated = explore(path, source=source + goal)
        for data, text in ((single, source), (repeated, source + goal)):
            graphs = checked_field(data, 'views', list)
            dependencies = graphs.pop()
            assert dependencies['title'] == 'Dependencies'
            assert (
                dependencies['nodes'][0]['sha256']
                == hashlib.sha256(text.encode()).hexdigest()
            )
        assert repeated == single

    @pytest.mark.parametrize(
        'source',
        ['search/geometry', 'analogy/transfer', 'analogy/partial'],
    )
    def test_snapshot_facts(
        self: Self,
        source: str,
    ) -> None:
        """
        Check saved fact locations independently of solver proof choices.

        Parameters
        ----------
        source : str
            Example path without its extension.
        """
        graph = view(source, 'Inferences')
        snapshot = EXAMPLES / 'explorer' / (source.split('/')[-1] + '.html')
        html = snapshot.read_text(encoding='utf8')
        facts = [node['detail'] for node in graph['nodes'] if node['kind'] == 'Fact']
        assert facts
        for detail in facts:
            assert json.dumps(detail) in html

    def test_transfer(self: Self) -> None:
        """Inspect transferred relationships."""
        for name, status in [('transfer', 'TRANSFERRED'), ('partial', 'BLOCKED')]:
            g = view('analogy/' + name, 'Proofs')
            results = [n for n in g['nodes'] if n['kind'] == 'Transfer']
            assert [n['status'] for n in results] == [status, status]
            for node in results:
                assert {
                    e['label'] for e in g['edges'] if e['target'] == node['id']
                } == {'original', 'translation'}
                if status == 'BLOCKED':
                    assert 'unverified mapping' in node['detail']

    def test_unknown(self: Self) -> None:
        """Preserve unresolved goals in the graph."""
        g = view('search/open', 'Proofs')
        assert g['nodes'][0]['status'] == 'UNKNOWN'
        assert g['edges'] == []
        assert 'tree' not in g['nodes'][0]


class TestExplorerCLI(FileSuite):
    """Exercise graph export through the public command line."""

    filename = 'sample.html'

    def test_error(self: Self) -> None:
        """Report explorer input errors."""
        assert 'missing.model' in cli_error('explore', EXAMPLES / 'missing.model')

    def test_json(self: Self) -> None:
        """Check the exported graph status."""
        assert invoke_json(dict, 'explore', PLAN, '--json')['status'] == 'VERIFIED'

    def test_no_overwrite(self: Self) -> None:
        """Protect existing output files."""
        args = ('explore', PLAN, '-o', self.path)
        cli_output(*args)
        initial = self.path.read_bytes()
        assert self.filename in cli_error(*args)
        assert self.path.read_bytes() == initial


# !SECTION
