"""
:mod:`tests.integration.ontology.test_i_identity` module.

Check persistent identities across imported dictionaries.
"""

import shutil
from pathlib import Path
from typing import Self

import pytest

from modellang_core import v1
from tests import EXAMPLES
from tests.support.cli import cli_error, cli_output

# SECTION: TESTS


class TestIdentity:
    """Check persistent identities across imported dictionaries."""

    @pytest.mark.parametrize(
        ('signature', 'incompatible'),
        [('[Natural]', False), ('[Boolean]', True), ('[Natural, Natural]', True)],
    )
    def test_dictionary_conflict(
        self: Self,
        tmp_path: Path,
        signature: str,
        incompatible: bool,
    ) -> None:
        """
        Report both imported URI bindings and distinguish signature changes.

        Parameters
        ----------
        tmp_path : Path
            Isolated importing workspace.
        signature : str
            Argument types in the second dictionary.
        incompatible : bool
            Whether the signatures differ.
        """
        first, second = tmp_path / 'a.model', tmp_path / 'b.model'
        entry = tmp_path / 'entry.model'
        entry.write_text(
            'ontology: Entry\nversion: 1\nimports:\n  a: a.model\n  b: b.model\n',
            encoding='utf8',
        )
        first.write_text(
            'ontology: A\nversion: 1\npredicates:\n  P: [Natural]\n'
            'vocabulary:\n  P:\n    en: present\n',
            encoding='utf8',
        )
        source = (
            f'ontology: B\nversion: 1\npredicates:\n  P: {signature}\n'
            'vocabulary:\n  P:\n    en: present\n'
        )
        second.write_text(source, encoding='utf8')
        assert v1.check(file=entry)['valid']
        second.write_text(source + 'uris:\n  P: urn:model:A:P\n', encoding='utf8')
        with pytest.raises(v1.SDKError, match='duplicate URI urn:model:A:P') as failure:
            v1.check(file=entry)
        exc = failure.value
        assert exc.code == 'MODEL_ERROR'
        assert exc.details['path'] == str(second.resolve())
        assert exc.details['line'] == 9
        assert f'A.P at {first.resolve()}:4' in str(exc)
        assert f'B.P at {second.resolve()}:9' in str(exc)
        assert ('incompatible signatures' in str(exc)) is incompatible

    @pytest.mark.parametrize(
        ('assumption', 'diagnostic'),
        [
            (
                'axioms:\n  no_x_is_y: forall ?x. t.X(?x) implies not t.Y(?x)',
                'inconsistent premises',
            ),
            ('rules:\n  no_x_is_y: ?x is_a t.X ⇒ ¬?x is_a t.Y', 'CONTRADICTION'),
        ],
    )
    def test_empty_class(
        self: Self,
        tmp_path: Path,
        assumption: str,
        diagnostic: str,
    ) -> None:
        """
        Separate forced emptiness from inconsistency with a witness.

        Parameters
        ----------
        tmp_path : Path
            Copy of the independently authored modules.
        assumption : str
            Universal exclusion as a formula or signed Horn rule.
        diagnostic : str
            Expected consistency failure after asserting membership.
        """
        folder = shutil.copytree(EXAMPLES / 'language/conflicts', tmp_path / 'example')
        entry = folder / 'empty.model'
        negative = folder / 'exclusion.model'
        header = negative.read_text(encoding='utf8').split('axioms:')[0]
        negative.write_text(header + assumption + '\n', encoding='utf8')
        output = cli_output('check', entry)
        assert 'EMPTY Terms.X' in output and 'EMPTY Terms.Y' not in output
        assert 'VALID' in output
        assert v1.check(file=entry)['valid']
        original = entry.read_text(encoding='utf8')
        entry.write_text(original + 'instances:\n  Sample: t.Y\n', encoding='utf8')
        assert 'VALID' in cli_output('check', entry)
        entry.write_text(original + 'instances:\n  Sample: t.X\n', encoding='utf8')
        error = cli_error('check', entry)
        assert diagnostic in error
        for report in (output, error):
            assert 'Inclusion.every_x_is_y' in report and 'inclusion.model:6' in report
            assert 'Exclusion.no_x_is_y' in report and 'exclusion.model:6' in report
        with pytest.raises(v1.SDKError) as failure:
            v1.check(file=entry)
        for file in ('inclusion.model:6', 'exclusion.model:6'):
            assert file in str(failure.value)

    def test_empty_disjoint_subclass(self: Self) -> None:
        """Explain an exclusion and the inheritance that makes it binding."""
        source = (
            'ontology: D\nversion: 1\nclasses:\n  Y:\n  X:\n    is: Y\n'
            '    disjoint_with: Y\n'
        )
        report = cli_output('check', '-', source=source)
        assert 'EMPTY D.X' in report
        error = cli_error('check', '-', source=source + 'instances:\n  S: X\n')
        assert 'disjoint' in error
        for result in (report, error):
            assert '<stdin>:6' in result and '<stdin>:7' in result

    def test_existential_conflict(self: Self) -> None:
        """Reject an existential witness even without a named individual."""
        source = (
            'ontology: Theory\nversion: 1\nclasses:\n  - X\n  - Y\naxioms:\n'
            '  all: forall ?x. X(?x) implies Y(?x)\n'
            '  none: forall ?x. X(?x) implies not Y(?x)\n'
            '  some: exists ?x. X(?x)\n'
        )
        error = cli_error('check', '-', source=source)
        assert 'inconsistent premises' in error
        for label in ('Theory.all', 'Theory.none', 'Theory.some'):
            assert label in error


# !SECTION
