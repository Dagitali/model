"""
:mod:`tests.integration.reasoning.test_i_routing` module.

Check engine selection and the boundaries between reasoning profiles.
"""

from typing import Self

import pytest

from modellang_core import v1
from tests import EXAMPLES
from tests.integration.reasoning import SRC

# SECTION: TESTS


class TestRouting:
    """Check engine selection and the boundaries between reasoning profiles."""

    def test_explicit(self: Self) -> None:
        """Honor explicit engine selection."""
        for engine, expr, value in [
            ('fuzzy', 'degree(Warm, 24)', '3/5'),
            ('probability', 'probability(Sunny)', '1/2'),
            ('information', 'entropy(Sunny)', '1'),
        ]:
            r = v1.infer('evaluate', expr, source=SRC, engine=engine)
            assert r == v1.infer('evaluate', expr, source=SRC)
            assert r['value'] == value
            assert r['status'] == 'EVALUATED'

    def test_nested_numeric_event(self: Self) -> None:
        """Locate a numeric call misread as unary membership in a file."""
        source = SRC.replace(
            'forecast: probability(Sunny)',
            'forecast: probability(entropy(Sunny))',
        )
        with pytest.raises(v1.SDKError) as error:
            v1.infer('prove', 'Sunny', source=source)
        diagnostic = error.value.as_dict()
        assert diagnostic['line'] == source.split('forecast:')[0].count('\n') + 1
        assert 'entropy is a numeric function' in diagnostic['message']

    def test_probability_preserves_classical_denial(self: Self) -> None:
        """Keep an explicit denial even when the event has full mass."""
        source = (EXAMPLES / 'logic/profiles.model').read_text(encoding='utf-8')
        source += '\naxioms:\n  denied: ¬Sunny\n'
        comparison = v1.infer('prove', 'probability(Sunny) = 1', source=source)
        assert comparison['status'] == 'PROVED'
        assert v1.infer('prove', 'Sunny', source=source)['status'] == 'DISPROVED'

    def test_profiles(self: Self) -> None:
        """Keep exact numbers and world facts separate from entailment."""
        path = EXAMPLES / 'logic/profiles.model'
        for expression in ('probability(Sunny) = 1', 'degree(Sunny, 20) = 1'):
            assert v1.infer('prove', expression, file=path)['status'] == 'PROVED'
        assert (
            v1.infer('prove', 'Sunny', file=path, world='Clear')['status'] == 'PROVED'
        )
        assert v1.infer('prove', 'Sunny', file=path)['status'] == 'UNKNOWN'
        necessary = v1.infer('prove', 'necessarily Sunny', file=path)
        assert necessary['status'] == 'REFUTED'
        assert 'countermodel' in necessary['evidence'][0]
        with pytest.raises(v1.SDKError, match='Boolean event'):
            v1.infer('evaluate', 'probability(possibly Sunny)', file=path)


# !SECTION
