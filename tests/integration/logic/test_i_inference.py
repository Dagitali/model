"""
:mod:`tests.integration.logic.test_i_inference` module.

Compare incremental Horn inference with full closure.
"""

import random
from collections.abc import Callable
from typing import Self

from modellang_core import close, parse
from modellang_core.logic.horn import Atom, Proof, Rule
from modellang_core.logic.inference import extend
from tests import EXAMPLES
from tests.support.routes import ROUTES
from tests.support.subtests import SubtestSuite

# SECTION: TESTS


class TestIncrementalClosure(SubtestSuite):
    """Exercise closure across examples and successive insertions."""

    def test_differential(self: Self) -> None:
        """Compare incremental and full inference."""
        infer: Callable[
            [dict[Atom, str], list[Rule], Proof | None],
            tuple[Proof, int],
        ] = extend
        examples = sorted(EXAMPLES.rglob('*.model'))
        assert examples
        for p in examples:
            with self.subtests.test(file=p):
                _, facts, rules, _ = parse(p.read_text(encoding='utf-8'), p)
                assert set(infer(facts, rules, None)[0]) == set(close(facts, rules)[0])
        rng = random.Random(14)
        _, _, rules, _ = parse(ROUTES)
        previous = None
        facts = {}
        for _ in range(30):
            start, end = rng.randrange(7), rng.randrange(7)
            facts['Routes.direct', str(start), str(end)] = 'input'
            previous, _ = infer(facts, rules, previous)
            assert set(previous) == set(close(facts, rules)[0])


# !SECTION
