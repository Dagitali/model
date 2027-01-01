"""
:mod:`tests.unit.language.test_u_provenance` module.

Check how source snapshots and certificate locks describe the same imports.
"""

from hashlib import sha256
from pathlib import Path
from typing import Self

from modellang_core.language.provenance import manifest, sources
from modellang_core.language.validation import checked, checked_file
from modellang_core.storage import database
from modellang_core.verification import certificates

# SECTION: TESTS


class TestProvenance:
    """Check source identity, import aliases, and traversal order."""

    def test_implicit(self: Self) -> None:
        """Hash the original standalone text without inventing imports."""
        source = 'ontology: Tiny\nversion: 1\ndeclarations: implicit\n# π\n'
        program = checked(source, None)
        assert sources(program[1]) == {}
        assert manifest(program) == {
            'format': 'MODEL-lock/1',
            'entry': 'Tiny',
            'modules': {
                'Tiny': {
                    'version': '1',
                    'sha256': sha256(source.encode()).hexdigest(),
                    'imports': {},
                },
            },
        }

    def test_imports(self: Self) -> None:
        """Preserve certificate and database imports without wrappers."""
        assert manifest is certificates.manifest
        assert sources is database.sources

    def test_shared_import(
        self: Self,
        tmp_path: Path,
    ) -> None:
        """
        Keep the first depth-first visit and both aliases of a dependency.

        Parameters
        ----------
        tmp_path : Path
            Directory containing the diamond import graph.
        """
        imports = {
            'Root': {'left': 'Left', 'right': 'Right'},
            'Left': {'a': 'Shared'},
            'Shared': {},
            'Right': {'b': 'Shared'},
        }
        texts = {}
        for name, aliases in imports.items():
            text = f'ontology: {name}\nversion: 1\n'
            if aliases:
                text += 'imports:\n' + ''.join(
                    f'  {alias}: {dep}.model\n' for alias, dep in aliases.items()
                )
            texts[name] = text
            (tmp_path / f'{name}.model').write_text(text, encoding='utf8')

        program = checked_file(tmp_path / 'Root.model')
        snapshots = sources(program[1])
        lock = manifest(program)
        assert lock['entry'] == 'Root'
        assert list(snapshots) == list(lock['modules']) == list(imports)
        for name, aliases in imports.items():
            assert snapshots[name] == {'source': texts[name], 'imports': aliases}
            assert lock['modules'][name] == {
                'version': '1',
                'sha256': sha256(texts[name].encode()).hexdigest(),
                'imports': aliases,
            }


# !SECTION
