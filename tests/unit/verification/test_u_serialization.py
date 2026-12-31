"""
:mod:`tests.unit.verification.test_u_serialization` module.

Check proof verification contracts.
"""

from pathlib import Path
from typing import Self

import pytest

from modellang_core.verification.serialization import output

# SECTION: TESTS


class TestOutput:
    """Protect the input when writing proof artifacts."""

    def test_source_collision(
        self: Self,
        tmp_path: Path,
    ) -> None:
        """
        Refuse to overwrite the input file.

        Parameters
        ----------
        tmp_path : Path
            Isolated output directory.
        """
        source = tmp_path / 'proof.modelproof'
        source.write_text('original', encoding='utf8')
        with pytest.raises(ValueError, match='invalid output destination'):
            output(source, '.modelproof', {})
        assert source.read_bytes() == b'original'


# !SECTION
