"""
:mod:`tests.meta.repository.test_m_public_api` module.

Check the documented Python API and wire types.

Notes
-----
Compare exported signatures and result fields with their declared contracts.
"""

import inspect
from typing import get_type_hints
from unittest import TestCase

import modellang_core
from modellang_core import v1

# SECTION: TESTS


class PublicAPITests(TestCase):
    """Check the documented Python API and wire types."""

    def test_exported_contracts(self) -> None:
        """Verify exported types, signatures and documentation."""
        for module in (modellang_core, v1):
            self.assertEqual(len(module.__all__), len(set(module.__all__)))
            for name in module.__all__:
                item = getattr(module, name)
                if inspect.isclass(item):
                    self.assertTrue(inspect.getdoc(item), name)
                    item = item.__init__
                if not inspect.isfunction(item):
                    continue
                with self.subTest(module=module.__name__, name=name):
                    hints = get_type_hints(item)
                    params = set(inspect.signature(item).parameters) - {'self'}
                    self.assertEqual(set(hints) - {'self'}, params | {'return'})
                    doc = inspect.getdoc(item) or ''
                    if params:
                        self.assertIn('Parameters\n----------', doc)
                        for param in params:
                            self.assertRegex(doc, rf'(?m)^\*{{0,2}}{param} : ')
                    if hints['return'] is not type(None):
                        self.assertIn('Returns\n-------', doc)

    def test_wire_results_match_annotations(self) -> None:
        """Compare wire results with their annotated fields."""
        source = 'ontology: Sample\nclasses:\n  - Shape\ninstances:\n  A: Shape\n'
        for method, args in (
            (v1.check, ()),
            (v1.ask, ('A is_a Shape',)),
            (v1.select, ('?x where ?x is_a Shape',)),
            (v1.infer, ('prove', 'A is_a Shape')),
        ):
            with self.subTest(method=method.__name__):
                result = method(*args, source=source)
                schema = get_type_hints(method)['return']
                self.assertLessEqual(schema.__required_keys__, result.keys())
                self.assertLessEqual(result.keys(), get_type_hints(schema).keys())


# !SECTION
