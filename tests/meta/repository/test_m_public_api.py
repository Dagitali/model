"""
:mod:`tests.meta.repository.test_m_public_api` module.

Check the documented Python API and wire types.

Notes
-----
Compare exported signatures and result fields with their declared contracts.
"""

import inspect
import re
from typing import Self, get_type_hints

import pytest

import modellang_core
from modellang_core import v1

# SECTION: TESTS


class TestPublicAPI:
    """Check the documented Python API and wire types."""

    def test_exported_contracts(
        self: Self,
        subtests: pytest.Subtests,
    ) -> None:
        """
        Verify exported types, signatures and documentation.

        Parameters
        ----------
        subtests : pytest.Subtests
            Report each case independently.
        """
        for module in (modellang_core, v1):
            assert len(module.__all__) == len(set(module.__all__))
            for name in module.__all__:
                item = getattr(module, name)
                if inspect.isclass(item):
                    assert inspect.getdoc(item), name
                    item = item.__init__
                if not inspect.isfunction(item):
                    continue
                with subtests.test(module=module.__name__, name=name):
                    hints = get_type_hints(item)
                    params = set(inspect.signature(item).parameters) - {'self'}
                    assert set(hints) - {'self'} == params | {'return'}
                    doc = inspect.getdoc(item) or ''
                    if params:
                        assert 'Parameters\n----------' in doc
                        for param in params:
                            assert re.search(rf'(?m)^\*{{0,2}}{param} : ', doc)
                    if hints['return'] is not type(None):
                        assert 'Returns\n-------' in doc

    def test_wire_results_match_annotations(
        self: Self,
        subtests: pytest.Subtests,
    ) -> None:
        """
        Compare wire results with their annotated fields.

        Parameters
        ----------
        subtests : pytest.Subtests
            Report each case independently.
        """
        source = 'ontology: Sample\nclasses:\n  - Shape\ninstances:\n  A: Shape\n'
        for method, args in (
            (v1.check, ()),
            (v1.ask, ('A is_a Shape',)),
            (v1.select, ('?x where ?x is_a Shape',)),
            (v1.infer, ('prove', 'A is_a Shape')),
        ):
            with subtests.test(method=method.__name__):
                result = method(*args, source=source)
                schema = get_type_hints(method)['return']
                assert schema.__required_keys__ <= result.keys()
                assert result.keys() <= get_type_hints(schema).keys()


# !SECTION
