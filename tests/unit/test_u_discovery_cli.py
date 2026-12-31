"""
:mod:`tests.unit.test_u_discovery_cli` module.

Check discovery command forwarding.
"""

from pathlib import Path
from typing import Self
from unittest.mock import patch

from modellang_core.discovery_cli import command

# SECTION: TESTS


class TestDiscoveryCommand:
    """Select verification according to the requested command."""

    def test_refute(
        self: Self,
        tmp_path: Path,
    ) -> None:
        """
        Request verification even without the explicit proof flag.

        Parameters
        ----------
        tmp_path : Path
            Isolated source directory.
        """
        path = tmp_path / 'example.model'
        path.write_text('example', encoding='utf8')
        with patch('modellang_core.discovery_cli.analyze', return_value=[]) as analyze:
            assert command(['refute', str(path)]) == 0
        analyze.assert_called_once_with('example', path, prove=True, question=None)


# !SECTION
