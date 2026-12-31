"""
:mod:`tests.integration.analogy.test_i_suggestion` module.

Check analogy suggestion behavior across theories.
"""

from typing import Self

import pytest

from modellang_core.analogy import (
    suggest_analogies,
    transfer_analogy,
    verify_analogy,
)
from modellang_core.analogy.verification import read_plan
from tests.support import checked_field
from tests.support.analogy import (
    ECOLOGY,
    EDUCATION,
    IDENTITY,
    MAPPING,
    AnalogySuite,
)
from tests.support.cli import cli_error, cli_output, invoke_json

# SECTION: TESTS


class TestSuggestion(AnalogySuite):
    """Exercise structural mappings between theories."""

    def test_attribute_transfer(self: Self) -> None:
        """Match typed attributes and preserve Boolean property values."""
        source = (
            'attributes:\n  active:\n    domain: A\n    range: Boolean\n'
            'instances:\n  Ada: A\nproperties:\n  Ada:\n    active: true\n'
        )
        a, b = self.pair(source, source.replace('active', 'enrolled'))
        result = suggest_analogies(a, b, pins=IDENTITY)
        mapping = checked_field(result, 'candidates', list)[0]['map']
        assert mapping['active'] == 'enrolled'
        assert verify_analogy(a, b, mapping)['status'] == 'VERIFIED'

    def test_best(self: Self) -> None:
        """Rank structural matches."""
        result = suggest_analogies(ECOLOGY, EDUCATION)
        assert result['best_ties'] == 1
        best = checked_field(result, 'candidates', list)[0]
        assert best['map'] == MAPPING
        assert (best['matched'], best['features']) == (6, 6)

    def test_limit(self: Self) -> None:
        """Reject invalid limits before slicing the search results."""
        for limit in (True, 0, 21):
            with pytest.raises(ValueError, match='limit must be 1 through 20'):
                suggest_analogies(ECOLOGY, EDUCATION, limit=limit)

    def test_pin(self: Self) -> None:
        """Respect pinned symbol pairs."""
        args = ('analogy', 'suggest', ECOLOGY, EDUCATION, '--pin', 'Plant=Person')
        result = suggest_analogies(ECOLOGY, EDUCATION, pins={'Plant': 'Person'})
        assert invoke_json(dict, *args) == result
        candidates = checked_field(result, 'candidates', list)
        assert candidates and all(c['map']['Plant'] == 'Person' for c in candidates)
        assert 'unique --pin' in cli_error(*args, '--pin', 'Plant=Student')
        assert '--rank requires' in cli_error(*args, '--rank', '1')

    def test_ties(self: Self) -> None:
        """Resolve equal scores deterministically."""
        a, b = self.pair()
        assert suggest_analogies(a, b, limit=1)['best_ties'] == 2
        out = self.root / 'plan.model'
        args = ('analogy', 'suggest', a, b, '-o', out)
        assert 'multiple best candidates' in cli_error(*args)
        assert 'rank outside' in cli_error(*args, '--rank', '0')
        assert not out.exists()
        assert cli_output(*args, '--rank', '2') == ''
        saved = out.read_bytes()
        cli_error(*args, '--rank', '1')
        assert out.read_bytes() == saved
        assert read_plan(out)[0]['status'] == 'VERIFIED'
        with pytest.raises(ValueError, match='no source theorems'):
            transfer_analogy(out)


# !SECTION
