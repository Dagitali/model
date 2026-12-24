"""
:mod:`tests.unit.test_u_modules` module.

Test module linking and declaration validation.

Notes
-----
Check duplicate names and derived constraints in linked snapshots.
"""

import io
from contextlib import redirect_stdout
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Self

import pytest

from modellang_core import run
from modellang_core.syntax import parse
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


# SECTION: FUNCTIONS


def execute(
    src: str,
    path: Path | None = None,
    check: bool = False,
) -> tuple[bool, str]:
    """
    Run or check a module and capture the result.

    Parameters
    ----------
    src : str
        Source text to interpret.
    path : Path, optional
        Location of the source or artifact.
    check : bool, optional
        Whether to validate without executing commands.

    Returns
    -------
    tuple
        Success flag and printed output.
    """
    out = io.StringIO()
    with redirect_stdout(out):
        ok = run(src, path, check)
    return ok, out.getvalue()


# !SECTION


# SECTION: TESTS


class TestModule:
    """Exercise module linking and declaration validation."""

    def test_gallery(self: Self) -> None:
        """Run the module examples."""
        path = Path('examples/modules/gallery.model')
        src = path.read_text()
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

    def test_duplicates(self: Self) -> None:
        """Handle duplicate declarations."""
        assert execute(VALID + 'facts:\n  - Alice reads B')[0]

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
        'a, b',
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
        a: str,
        b: str,
    ) -> None:
        """
        Reject invalid declarations.

        Parameters
        ----------
        a, b : str
            Original text and its replacement.
        """
        with pytest.raises(ValueError):
            parse(VALID.replace(a, b))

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

    def test_check_is_distinct_from_proof(self: Self) -> None:
        """Keep validation separate from proof execution."""
        src = VALID + 'proofs:\n  - Alice reads C'
        assert not execute(src)[0]
        assert 'VALID' in execute(src, check=True)[1]

    def test_positive_integer(self: Self) -> None:
        """Enforce the positive integer type."""
        with pytest.raises(ValueError, match='PositiveInteger'):
            parse(VALID.replace('Boolean', 'PositiveInteger').replace('true', '0'))

    def test_import_errors(
        self: Self,
        subtests: pytest.Subtests,
    ) -> None:
        """
        Report invalid module imports.

        Parameters
        ----------
        subtests : pytest.Subtests
            Report each case independently.
        """
        with TemporaryDirectory() as d:
            path = Path(d) / 'main.model'
            for rel, err in [
                ('main.model', 'cycle'),
                ('missing.model', 'missing module'),
                ('../other.model', 'outside'),
            ]:
                src = HEADER + 'imports:\n  a: ' + rel
                path.write_text(src)
                with subtests.test(rel=rel), pytest.raises(ValueError, match=err):
                    parse(src, path)
            with pytest.raises(ValueError, match='file path'):
                parse(src)

    def test_namespace_collision(self: Self) -> None:
        """Detect namespace collisions."""
        with TemporaryDirectory() as d:
            path = Path(d) / 'main.model'
            (path.parent / 'other.model').write_text(HEADER)
            with pytest.raises(ValueError, match='duplicate namespace'):
                parse(HEADER + 'imports:\n  a: other.model', path)

    def test_private_commands_and_same_spelling(self: Self) -> None:
        """Keep commands and same-spelled names local to their modules."""
        with TemporaryDirectory() as d:
            path = Path(d) / 'main.model'
            (path.parent / 'other.model').write_text(
                VALID.replace('ontology: Test', 'ontology: Other')
                + 'proofs:\n  - Alice reads C',
            )
            ok, out = execute(
                VALID + 'imports:\n  a: other.model\nproofs:\n  - a.Alice a.reads a.B',
                path,
            )
            assert ok
            assert 'UNKNOWN' not in out
            assert 'Other.Alice' in out


# !SECTION
