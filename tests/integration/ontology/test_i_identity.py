"""
:mod:`tests.integration.ontology.test_i_identity` module.

Check persistent identities across imported dictionaries.
"""

from pathlib import Path
from typing import Self

import pytest

from modellang_core import v1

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


# !SECTION
