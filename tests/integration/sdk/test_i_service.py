"""
:mod:`tests.integration.sdk.test_i_service` module.

Check the bounded service interface.
"""

import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from typing import Self
from unittest.mock import patch

import pytest

from modellang_core.sdk import service
from modellang_core.sdk.protocol import dispatch

# SECTION: TESTS


class TestWorkers:
    """Exercise isolated reasoning, limits, and diagnostics."""

    def test_active_cancellation(self: Self) -> None:
        """Reap a running process even if it never answers the SDK request."""
        pool = service.Service()
        call = pool.start('q', 'check', {'source': 'x'})
        assert callable(call)
        with (
            subprocess.Popen(
                [sys.executable, '-I', '-c', 'import time; time.sleep(20)'],
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
            ) as child,
            ThreadPoolExecutor(max_workers=1) as executor,
        ):
            with patch.object(service.subprocess, 'Popen', return_value=child):
                future = executor.submit(call)
                try:
                    future.result(timeout=0.2)
                except TimeoutError:
                    assert pool.cancel('q')
                result = future.result(timeout=3)
            assert child.poll() is not None
        assert 'CANCELLED' in str(result)
        assert not pool.cancel('q')

    def test_no_imports(self: Self) -> None:
        """
        Do not resolve an inline import against the server filesystem.
        """
        call = service.Service().start(
            1,
            'check',
            {'source': 'ontology: Tiny\nversion: 1\nimports:\n  x: std.si\n'},
        )
        assert callable(call)
        result = call()
        assert 'error' in result
        assert 'imports require an input file path' in str(result)

    @pytest.mark.parametrize(
        ('method', 'fields'),
        [
            ('check', {}),
            ('ask', {'goal': 'A is_a Point'}),
            ('select', {'query': '?x where ?x is_a Point'}),
            ('infer', {'operation': 'select', 'expression': '?x where ?x is_a Point'}),
        ],
    )
    def test_parity(
        self: Self,
        method: str,
        fields: dict[str, str],
    ) -> None:
        """
        Return the same results as a trusted in-process call.

        Parameters
        ----------
        method : str
            Operation under test.
        fields : dict[str, str]
            Operation-specific message fields.
        """
        params = {
            'source': 'ontology: Tiny\nversion: 1\ndeclarations: implicit\nfacts:\n  - A is_a Point\n',
            **fields,
        }
        call = service.Service().start(1, method, params)
        assert callable(call)
        expected = dispatch(dict(version=1, id='q', method=method, params=params))
        assert 'result' in expected
        assert call() == {'result': expected['result']}

    @pytest.mark.parametrize('cancel', [True, False])
    def test_stop(
        self: Self,
        monkeypatch: pytest.MonkeyPatch,
        cancel: bool,
    ) -> None:
        """
        Reap interrupted workers without returning a logical verdict.

        Parameters
        ----------
        monkeypatch : pytest.MonkeyPatch
            Scoped override of the worker deadline.
        cancel : bool
            Whether to request explicit cancellation.
        """
        monkeypatch.setattr(service, 'DEADLINE', 10.0 if cancel else 0.01)
        pool = service.Service()
        call = pool.start('q', 'check', {'source': 'x'})
        assert callable(call)
        if cancel:
            assert pool.cancel('q')
        result = call()
        assert 'result' not in result
        assert ('CANCELLED' if cancel else 'DEADLINE_EXCEEDED') in str(result)
        assert not pool.cancel('q')


# !SECTION
