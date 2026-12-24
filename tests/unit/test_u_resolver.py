"""
:mod:`tests.unit.test_u_resolver` module.

Test package version ranges and Git dependency policies.
"""

from collections.abc import Callable
from typing import Self

import pytest

from modellang_core import resolver
from tests.support.subtests import SubtestSuite

# SECTION: TESTS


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
        """Reject incomplete, unstable and malformed ranges."""
        for spec in ('^1', '1.0.0-beta', '>=01.0.0', '1.2.x', ''):
            with (
                self.subtests.test(spec=spec),
                pytest.raises(ValueError, match='invalid constraint'),
            ):
                self.matches('1.0.0', spec)

    def test_ranges(self: Self) -> None:
        """Check ranges, including the minor boundary for major-zero carets."""
        for version, spec, expected in [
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
