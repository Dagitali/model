"""Ensure typed inference preserves wire fields, including empty lists."""

import io
import json
from unittest import TestCase

from modellang_core import v1
from modellang_core.protocol import serve


class SDKTransportTests(TestCase):
    def test_empty_projection(self) -> None:
        params = {
            'operation': 'select',
            'expression': '?x where ?x is_a Shape',
            'source': 'ontology: Sample\nversion: 0.2\nclasses:\n  - Shape\n',
        }
        request = dict(id='1', version=1, method='infer', params=params)
        stream = io.StringIO()
        serve([json.dumps(request).encode()], stream)
        result = json.loads(stream.getvalue())['result']
        self.assertEqual(result, v1.infer(**params))
        self.assertEqual(result['rows'], [])
        self.assertNotIn('value', result)
