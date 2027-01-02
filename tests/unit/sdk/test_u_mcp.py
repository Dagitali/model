"""
:mod:`tests.unit.sdk.test_u_mcp` module.

Check the bounded mcp interface.
"""

import io
import json
from typing import Self

from modellang_core.sdk.mcp import serve
from modellang_core.sdk.service import MAX_INPUT

# SECTION: TESTS


class TestFraming:
    """Keep the tool protocol separate from the trusted SDK stream."""

    def test_recover(self: Self) -> None:
        """
        Discard an oversized frame and reject calls before initialization.
        """
        stream = io.BytesIO(
            b'x' * (MAX_INPUT + 20)
            + b'\n{"jsonrpc":"2.0","id":1,"method":"tools/list"}\n',
        )
        out = io.BytesIO()
        serve(stream, out)
        assert [
            json.loads(line)['error']['code'] for line in out.getvalue().splitlines()
        ] == [-32600, -32002]


# !SECTION
