"""
:mod:`tests.unit.test_u_modules` module.

Test module linking and declaration validation.

Notes
-----
Check duplicate names and derived constraints in linked snapshots.
"""

from pathlib import Path
from typing import Self

import pytest

from modellang_core.syntax import parse
from tests.support.cli import execute
from tests.support.headers import compatibility_header

# SECTION: CONSTANTS


HEADER = 'ontology: Test\nversion: 1\n'
BASE = (
    HEADER
    + """classes:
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
)
VALID = (
    BASE
    + """properties:
  Alice:
    active: true
    reads: B
"""
)


# !SECTION


# SECTION: TESTS


class TestModule:
    """Exercise module linking and declaration validation."""

    def test_gallery(self: Self) -> None:
        """Run the module examples."""
        path = Path('examples/modules/gallery.model')
        src = path.read_text(encoding='utf-8')
        _, facts, _, _ = parse(src, path)
        assert facts.schema['namespaces'] == ['Catalog', 'Gallery', 'Geo']
        ok, output = execute(src, path)
        assert ok
        assert 'Gallery.S | 4' in output
        assert 'PROVED theorem Gallery.four_sides' in output

    def test_closed_snapshot(self: Self) -> None:
        """Validate the completed inference snapshot."""
        with pytest.raises(ValueError, match='found 0'):
            execute(BASE)
        assert execute(VALID)[0]

    def test_derived_maximum(self: Self) -> None:
        """Check upper bounds after inference."""
        source = VALID + 'rules:\n  second: ?x reads B ⇒ ?x reads C'
        with pytest.raises(ValueError, match='incompatible values of Test.reads'):
            execute(source)
        with pytest.raises(ValueError, match='found 2'):
            execute(source.replace('version: 1', compatibility_header(3)))

    def test_derived_minimum(self: Self) -> None:
        """Check lower bounds after inference."""
        assert execute(BASE + 'has_a:\n  Person:\n    active: false')[0]

    @pytest.mark.parametrize(
        'fact, word',
        [('B reads C', 'domain'), ('Alice reads Alice', 'range')],
    )
    def test_domain_and_range(
        self: Self,
        fact: str,
        word: str,
    ) -> None:
        """
        Enforce predicate domain and range.

        Parameters
        ----------
        fact, word : str
            Invalid assertion and expected diagnostic.
        """
        with pytest.raises(ValueError, match=word):
            execute(VALID.replace('    reads: B', '') + 'facts:\n  - ' + fact)

    def test_duplicates(self: Self) -> None:
        """Handle duplicate declarations."""
        assert execute(VALID + 'facts:\n  - Alice reads B')[0]

    @pytest.mark.parametrize(
        'original, replacement',
        [
            ('0..1', '3..1'),
            ('0..1', '-1'),
            ('Boolean', 'Book'),
            ('range: Book', 'range: Boolean'),
            ('Alice: Student', 'Student: Student'),
            ('reads: B', 'missing: B'),
            ('reads: B', 'reads: Book'),
            ('active: true', 'active: 1'),
            ('reads: B', 'reads: other.B'),
        ],
    )
    def test_invalid_declarations(
        self: Self,
        original: str,
        replacement: str,
    ) -> None:
        """
        Reject invalid declarations.

        Parameters
        ----------
        original, replacement : str
            Original text and its replacement.
        """
        with pytest.raises(ValueError):
            parse(VALID.replace(original, replacement))

    def test_check_is_distinct_from_proof(self: Self) -> None:
        """Keep validation separate from proof execution."""
        src = VALID + 'proofs:\n  - Alice reads C'
        assert not execute(src)[0]
        success, output = execute(src, check=True)
        assert success
        assert 'VALID' in output

    @pytest.mark.parametrize(
        ('relative', 'message'),
        [
            ('main.model', 'cycle'),
            ('missing.model', 'missing module'),
            ('../other.model', 'outside'),
        ],
    )
    def test_import_errors(
        self: Self,
        module_path: Path,
        relative: str,
        message: str,
    ) -> None:
        """
        Report invalid module imports independently.

        Parameters
        ----------
        module_path : Path
            Root file used to resolve the import.
        relative : str
            Import target relative to the root file.
        message : str
            Expected diagnostic for this target.
        """
        source = HEADER + f'imports:\n  a: {relative}'
        module_path.write_text(source, encoding='utf-8')
        with pytest.raises(ValueError, match=message):
            parse(source, module_path)

    def test_import_requires_source_path(self: Self) -> None:
        """Reject relative imports when the caller omits the file path."""
        with pytest.raises(ValueError, match='file path'):
            parse(HEADER + 'imports:\n  a: other.model')

    def test_import_without_temporal_scope(
        self: Self,
        module_path: Path,
    ) -> None:
        """
        Link older declarations without inventing a temporal scope.

        Parameters
        ----------
        module_path : Path
            Root file used to resolve sibling imports.
        """
        module_path.with_name('old.model').write_text(
            f'ontology: Old\n{compatibility_header(18)}\nclasses:\n  - Example\n',
            encoding='utf-8',
        )
        source = HEADER + 'imports:\n  old: old.model\ninstances:\n  Item: old.Example'
        _, facts, _, _ = parse(source, module_path)
        assert ('isa', 'Test.Item', 'Old.Example') in facts
        assert hasattr(facts, 'schema')
        assert set(facts.schema['scope_data']) == {'Test'}

    def test_namespace_collision(
        self: Self,
        module_path: Path,
    ) -> None:
        """
        Detect namespace collisions.

        Parameters
        ----------
        module_path : Path
            Root file used to resolve sibling imports.
        """
        (module_path.parent / 'other.model').write_text(HEADER, encoding='utf-8')
        with pytest.raises(ValueError, match='duplicate namespace'):
            parse(HEADER + 'imports:\n  a: other.model', module_path)

    def test_positive_integer(self: Self) -> None:
        """Enforce the positive integer type."""
        with pytest.raises(ValueError, match='PositiveInteger'):
            parse(VALID.replace('Boolean', 'PositiveInteger').replace('true', '0'))

    def test_private_commands_and_same_spelling(
        self: Self,
        module_path: Path,
    ) -> None:
        """
        Keep commands and same-spelled names local to their modules.

        Parameters
        ----------
        module_path : Path
            Root file used to resolve sibling imports.
        """
        (module_path.parent / 'other.model').write_text(
            VALID.replace('ontology: Test', 'ontology: Other')
            + 'proofs:\n  - Alice reads C',
            encoding='utf-8',
        )
        ok, out = execute(
            VALID + 'imports:\n  a: other.model\nproofs:\n  - a.Alice a.reads a.B',
            module_path,
        )
        assert ok
        assert 'UNKNOWN' not in out
        assert 'Other.Alice' in out

    @pytest.mark.parametrize(
        'rule',
        [
            '?x active ?v ⇒ ?v is_a Person',
            '?x is_a Book ⇒ ?x reads B',
            '?x is_a Student ⇒ Alice reads ?x',
        ],
    )
    def test_rule_types(
        self: Self,
        rule: str,
    ) -> None:
        """
        Check rule variable types.

        Parameters
        ----------
        rule : str
            Input for this case.
        """
        with pytest.raises(ValueError):
            parse(VALID + 'rules:\n  r: ' + rule)


# !SECTION
