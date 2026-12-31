"""
:mod:`tests.unit.language.test_u_resolution` module.

Test module linking and declaration validation.

Notes
-----
Check duplicate names and derived constraints in linked snapshots.
"""

from pathlib import Path
from typing import Self

import pytest

from modellang_core import v1
from modellang_core.editor.document import overlay
from modellang_core.language.loading import load
from modellang_core.language.resolution import link_modules, read_buffer, split
from modellang_core.language.syntax import Node, dump_ir, parse, serialize
from tests import EXAMPLES
from tests.support import InvalidInputSuite
from tests.support.cli import execute
from tests.support.examples import InvalidParseSuite
from tests.support.headers import compatibility_header
from tests.support.workspace import ModuleSuite

# SECTION: CONSTANTS


HEADER = 'ontology: Test\nversion: 1\n'
OLDER_HEADER = HEADER.replace('version: 1', compatibility_header(18))
BASE = f"""{HEADER}classes:
  - Person
  - Book
  - Student
is_a:
  Student: Person
attributes:
  active:
    domain: Person
    range: Boolean
    cardinality: 1
relations:
  reads:
    domain: Person
    range: Book
    cardinality: 0..1
instances:
  Alice: Student
  B: Book
  C: Book
"""
VALID = f"""{BASE}properties:
  Alice:
    active: true
    reads: B
"""
EXCESS_READS = VALID + 'rules:\n  second: ?x reads B ⇒ ?x reads C'
RULE = VALID + 'rules:\n  r: '
FACT_PREFIX = VALID.replace('    reads: B', '') + 'facts:\n  - '


# !SECTION


# SECTION: TESTS


class TestModule:
    """Exercise module linking and declaration validation."""

    def test_check_is_distinct_from_proof(self: Self) -> None:
        """Keep validation separate from proof execution."""
        src = VALID + 'proofs:\n  - Alice reads C'
        assert not execute(src)[0]
        success, output = execute(src, check=True)
        assert success
        assert 'VALID' in output

    def test_closed_snapshot(self: Self) -> None:
        """Validate the completed inference snapshot."""
        assert execute(VALID)[0]

    def test_derived_minimum(self: Self) -> None:
        """Check lower bounds after inference."""
        assert execute(BASE + 'has_a:\n  Person:\n    active: false')[0]

    def test_duplicates(self: Self) -> None:
        """Handle duplicate declarations."""
        assert execute(VALID + 'facts:\n  - Alice reads B')[0]

    def test_gallery(self: Self) -> None:
        """Run the module examples."""
        path = EXAMPLES / 'modules/gallery.model'
        src = path.read_text(encoding='utf-8')
        _, facts, _, _ = parse(src, path)
        assert hasattr(facts, 'schema')
        assert facts.schema['namespaces'] == ['Catalog', 'Gallery', 'Geo']
        ok, output = execute(src, path)
        assert ok
        assert 'Gallery.S | 4' in output
        assert 'PROVED theorem Gallery.four_sides' in output

    def test_legacy_round_trip(self: Self) -> None:
        """Round-trip the original header and typed declarations."""
        header = compatibility_header(4)
        original = parse(VALID.replace('version: 1', header))
        formatted = serialize(original)
        assert formatted.splitlines()[1] == header
        assert dump_ir(parse(formatted)) == dump_ir(original)

    def test_loaded_graph(
        self: Self,
        tmp_path: Path,
    ) -> None:
        """
        Link a dependency from memory after its file changes.

        Parameters
        ----------
        tmp_path : Path
            Temporary project directory.
        """
        library = tmp_path / 'lib.model'
        library.write_text('ontology: Lib\nversion: 1\nclasses:\n  - Tile\n')
        source = HEADER + 'imports:\n  lib: lib.model\ninstances:\n  T: lib.Tile\n'
        loaded = load(source, (tmp_path / 'entry.model').resolve())
        library.write_text('invalid')
        _, facts, _, _ = link_modules(*loaded)
        assert ('isa', 'Test.T', 'Lib.Tile') in facts

    def test_split_preserves_source(self: Self) -> None:
        """Keep original line breaks when formatting an unlinked module."""
        source = HEADER + 'prove:\n  - probability(Rain) =\n    1/2\n'
        module, blocks = split(source)
        assert module.format(False) == source.rstrip()
        assert module.probability_proofs == [Node(4, 'probability(Rain) = 1/2')]
        assert set(blocks) == {'version'}

    def test_split_routes_proofs(self: Self) -> None:
        """Route claims to each evaluator in order with their source lines."""
        source = (EXAMPLES / 'math/fuzzy.model').read_text(encoding='utf8')
        module, blocks = split(source)
        assert all(isinstance(node, Node) for node in blocks.values())
        assert module.probability_proofs == [
            Node(len(source.splitlines()), 'probability(Warm) = 1/4'),
        ]
        assert module.fuzzy_proofs == [
            Node(index, line.removeprefix('  - '))
            for index, line in enumerate(source.splitlines(), 1)
            if line.startswith('  - degree(')
        ]
        other, _ = split(HEADER)
        assert not other.probability_proofs and not other.fuzzy_proofs


@InvalidParseSuite.cases(
    [
        ('  - Book', '  - true', 'reserved class name true'),
        ('0..1', '3..1', 'reversed cardinality'),
        ('0..1', '-1', 'invalid cardinality'),
        ('Boolean', 'Book', 'unknown scalar type'),
        ('range: Book', 'range: Boolean', 'expected class'),
        ('Alice: Student', 'Student: Student', 'already denotes a class'),
        ('reads: B', 'missing: B', 'expected predicate'),
        ('reads: B', 'reads: Book', 'expected individual'),
        ('active: true', 'active: 1', 'expected Boolean'),
        ('reads: B', 'reads: other.B', 'unknown import alias'),
    ],
)
class TestInvalidDeclarations(InvalidParseSuite):
    """Reject invalid declarations with the expected diagnostic."""

    example = VALID, None


class TestModuleImports(ModuleSuite):
    """Check module resolution, scope, and namespace isolation."""

    @pytest.mark.parametrize(
        ('body', 'location', 'reason'),
        [
            ('uncertain:\n  Test: bad', 'Test: bad', 'possible or likely'),
            ('discover:\n  Bad: value', 'discover:', 'unexpected discovery field'),
            ('citations:\n  file: foo', 'citations:', 'file, source and passages'),
            ('structures:\n  X:\n    Bad: value', 'X:', 'constructors and measures'),
            ('induction:\n  Bad:\n    unexpected: value', 'Bad:', 'start, base, step'),
            ('claims:\n  Claim: ???', 'Claim: ???', 'outside reversible'),
            (
                'fuzzy:\n  Quiet:\n    Cafe: 1/2\nprove:\n  - degree(Quiet, Home) >= 1/2',
                '- degree(Quiet, Home) >= 1/2',
                'unlisted fuzzy member Home',
            ),
        ],
        ids=[
            'uncertain',
            'discovery',
            'citations',
            'structure',
            'induction',
            'claim',
            'fuzzy',
        ],
    )
    def test_declaration_origin(
        self: Self,
        body: str,
        location: str,
        reason: str,
    ) -> None:
        """
        Report the imported declaration through the SDK.

        Parameters
        ----------
        body : str
            Invalid declarations in the dependency.
        location : str
            Source row to highlight, without indentation.
        reason : str
            Expected diagnostic fragment.
        """
        library = self.root / 'library.model'
        source = 'ontology: Library\nversion: 1\n\n' + body + '\n'
        library.write_text(source, encoding='utf8')
        self.path.write_text(
            HEADER + 'imports:\n  lib: library.model\n',
            encoding='utf8',
        )
        with pytest.raises(v1.SDKError, match=reason) as caught:
            v1.check(file=self.path)
        assert caught.value.code == 'MODEL_ERROR'
        details = caught.value.details
        path = details['path']
        assert isinstance(path, str) and Path(path).samefile(library)
        lines = source.splitlines()
        line = [row.strip() for row in lines].index(location)
        assert details['line'] == line + 1
        assert details['column'] == lines[line].index(location) + 1

    def test_empty_buffer(self: Self) -> None:
        """Prefer unsaved empty text until the editor overlay is removed."""
        self.path.write_text('saved', encoding='utf-8')
        with overlay({self.path.resolve(): ''}):
            assert read_buffer(self.path) == ''
        assert read_buffer(self.path) == 'saved'

    @pytest.mark.parametrize(
        ('header', 'relative', 'dependency', 'message'),
        [
            (HEADER, 'main.model', None, 'cycle'),
            (HEADER, 'missing.model', None, 'missing module'),
            (HEADER, '../other.model', None, 'outside'),
            (HEADER, 'other.model', HEADER, 'duplicate namespace'),
            (HEADER, 'other.model', 'ontology: Other', 'must declare version'),
            (
                OLDER_HEADER,
                'other.model',
                'ontology: Other\nversion: 1',
                'cannot import a newer language version',
            ),
        ],
        ids=['cycle', 'missing', 'outside', 'collision', 'unversioned', 'newer'],
    )
    def test_import_errors(
        self: Self,
        header: str,
        relative: str,
        dependency: str | None,
        message: str,
    ) -> None:
        """
        Report invalid module imports independently.

        Parameters
        ----------
        header : str
            Root module name and language version.
        relative : str
            Import target relative to the root file.
        dependency : str or None
            Optional local module for namespace and version checks.
        message : str
            Expected diagnostic for this target.
        """
        if dependency is not None:
            (self.root / relative).write_text(dependency, encoding='utf-8')
        source = header + f'imports:\n  a: {relative}'
        self.path.write_text(source, encoding='utf-8')
        with pytest.raises(ValueError, match=message):
            parse(source, self.path)

    def test_import_without_temporal_scope(self: Self) -> None:
        """Link older declarations without inventing a temporal scope."""
        self.path.with_name('old.model').write_text(
            f'ontology: Old\n{compatibility_header(18)}\nclasses:\n  - Example\n',
            encoding='utf-8',
        )
        source = HEADER + 'imports:\n  old: old.model\ninstances:\n  Item: old.Example'
        _, facts, _, _ = parse(source, self.path)
        assert ('isa', 'Test.Item', 'Old.Example') in facts
        assert hasattr(facts, 'schema')
        assert set(facts.schema['scope_data']) == {'Test'}

    def test_private_commands_and_same_spelling(self: Self) -> None:
        """Keep commands and same-spelled names local to their modules."""
        (self.root / 'other.model').write_text(
            VALID.replace('ontology: Test', 'ontology: Other')
            + 'proofs:\n  - Alice reads C',
            encoding='utf-8',
        )
        ok, out = execute(
            VALID + 'imports:\n  a: other.model\nproofs:\n  - a.Alice a.reads a.B',
            self.path,
        )
        assert ok
        assert 'UNKNOWN' not in out
        assert 'Other.Alice' in out


@InvalidInputSuite.cases(
    [
        (HEADER + 'imports:\n  a: other.model', 'input file path'),
        (
            VALID.replace('Boolean', 'PositiveInteger').replace('true', '0'),
            'PositiveInteger',
        ),
        (RULE + '?x active ?v ⇒ ?v is_a Person', 'incompatible types for ?v'),
        (RULE + '?x is_a Book ⇒ ?x reads B', 'does not establish Test.Person'),
        (RULE + '?x is_a Student ⇒ Alice reads ?x', 'does not establish Test.Book'),
    ],
    ids=['no-path', 'zero', 'variable-type', 'rule-domain', 'rule-range'],
)
class TestInvalidModules(InvalidInputSuite):
    """Reject pathless imports, nonpositive values, and mistyped rules."""


@InvalidInputSuite.cases(
    [
        (BASE, 'found 0'),
        (EXCESS_READS, 'incompatible values of Test.reads'),
        (EXCESS_READS.replace('version: 1', compatibility_header(3)), 'found 2'),
        (FACT_PREFIX + 'B reads C', 'domain'),
        (FACT_PREFIX + 'Alice reads Alice', 'range'),
    ],
    ids=['minimum', 'maximum', 'legacy-maximum', 'domain', 'range'],
)
class TestInvalidSnapshots(InvalidInputSuite):
    """Enforce predicate types and cardinality bounds after inference."""

    parse_input = staticmethod(execute)


# !SECTION
