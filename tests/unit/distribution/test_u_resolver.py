"""
:mod:`tests.unit.distribution.test_u_resolver` module.

Test package version ranges and Git dependency policies.
"""

from collections.abc import Callable
from pathlib import Path
from typing import Self

import pytest

from modellang_core.distribution import resolver
from tests.support.subtests import SubtestSuite

# SECTION: TESTS


class TestResolution:
    """Check resolution across independent projects."""

    def test_detached_source(self: Self) -> None:
        """Reject relative dependencies without a local base directory."""
        parent = resolver.Package(
            b'[package]\nname = "app"\nversion = "1.0.0"\n',
            b'ontology: App\nversion: 1\n',
        )
        with pytest.raises(ValueError, match='missing local package directory'):
            resolver.origin(parent, {'path': '../base', 'version': '*'})

    @pytest.mark.parametrize(
        'extra',
        [
            'kind = "dictionary"',
            'publisher = "club"',
            'kind = "dictionary"\npublisher = "Bad ID"',
            'kind = "dictionary"\npublisher = "club"\n[dependencies]\nx = {path="../x", version="*"}',
            '[dependencies]\nx = {source="project", version="*"}',
            '[dependencies]\nx = {source="other", publisher="club", version="*"}',
            '[dependencies]\nx = {archive="x.modelpkg", path="../x", version="*"}',
            '[dependencies]\nx = {git="https://user@example.org/x", version="*"}',
        ],
    )
    def test_dictionary_manifest(
        self: Self,
        extra: str,
    ) -> None:
        """
        Reject invalid dictionary identities and sources before resolution.

        Parameters
        ----------
        extra : str
            Malformed package metadata or dependency table.
        """
        manifest = '[package]\nname = "app"\nversion = "1.0.0"\n' + extra
        with pytest.raises(ValueError):
            resolver.Package(manifest.encode(), b'ontology: App\nversion: 1\n')

    def test_errors_are_per_project(
        self: Self,
        tmp_path: Path,
    ) -> None:
        """
        Report only the current project's conflicting requirements.

        Parameters
        ----------
        tmp_path : Path
            Directory containing the local dependency.
        """
        solver = resolver.Resolver(tmp_path)
        source = b'ontology: Library\nversion: 1\n'
        manifest = b'[package]\nname = "base"\nversion = "1.0.0"\n'
        (tmp_path / 'model.toml').write_bytes(manifest)
        (tmp_path / 'src').mkdir()
        (tmp_path / 'src/main.model').write_bytes(source)
        for name in ('first', 'second'):
            root = resolver.Package(
                manifest.replace(b'base', name.encode())
                + b'[dependencies]\nbase = {version = "^2.0.0", path = "."}',
                source,
                tmp_path,
            )
            with pytest.raises(ValueError, match=f'{name} requires base') as error:
                solver.solve(root)
            assert str(error.value).count('requires base') == 1


class TestVersionConstraints(SubtestSuite):
    """Exercise stable package versions, including pre-1.0 caret ranges."""

    matches: Callable[[str, str], bool] = staticmethod(resolver.matches)

    def test_git_dependency(self: Self) -> None:
        """Prevent Git snapshots from resolving local paths on the host."""
        manifest = b"""[package]
name = "library"
version = "1.0.0"
[dependencies]
base = { version = "*", path = "../base" }
"""
        with pytest.raises(ValueError, match='only on HTTPS Git sources'):
            resolver.Package(
                manifest,
                b'ontology: Library\nversion: 1\n',
                commit='a' * 40,
            )

    def test_invalid_constraints(self: Self) -> None:
        """Reject incomplete, unstable, and malformed ranges."""
        for spec in ('^1', '1.0.0-beta', '>=01.0.0', '1.2.x', '', '>2.0.0, bad'):
            with (
                self.subtests.test(spec=spec),
                pytest.raises(ValueError, match='invalid constraint'),
            ):
                self.matches('1.0.0', spec)

    def test_ranges(self: Self) -> None:
        """Check ranges, including the minor boundary for major-zero carets."""
        for version, spec, expected in [
            ('0.0.0', '^0.0.0', True),
            ('0.0.1', '^0.0.0', False),
            ('1.3.1', '~1.3.2', False),
            ('1.3.2', '>1.3.1, <=1.3.2, =1.3.2', True),
            ('1.10.0', '^1.9.0', True),
            ('0.2.9', '^0.2.1', True),
            ('0.3.0', '^0.2.1', False),
            ('0.0.5', '^0.0.4', False),
            ('1.4.0', '~1.3.0', False),
            ('1.3.7', '>=1.3.0, <2.0.0', True),
            ('2.0.0', '>=1.3.0, <2.0.0', False),
            ('2.0.0', '*', True),
            ('1.0.1', '1.0.0', False),
        ]:
            with self.subtests.test(version=version, spec=spec):
                assert self.matches(version, spec) is expected


# !SECTION
