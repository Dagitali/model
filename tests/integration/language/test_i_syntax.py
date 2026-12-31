"""
:mod:`tests.integration.language.test_i_syntax` module.

Check intermediate representations across native source round trips.
"""

import json
from typing import Self

from modellang_core import dump_ir, parse, serialize, v1
from tests import EXAMPLES

# SECTION: TESTS


class TestSyntax:
    """Compare the root and SDK language interfaces."""

    def test_ir(self: Self) -> None:
        """Inspect the intermediate representation."""
        path = EXAMPLES / 'standard.model'
        program = parse(path.read_text(encoding='utf-8'), path)
        original = dump_ir(program)
        assert original == v1.dump_ir(v1.parse(serialize(program, True), path))
        assert len(json.loads(original)['namespaces']) == 6


# !SECTION
