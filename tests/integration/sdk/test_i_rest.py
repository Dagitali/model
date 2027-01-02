"""
:mod:`tests.integration.sdk.test_i_rest` module.

Check the bounded rest interface.
"""

import json
from collections.abc import Iterator
from http.client import HTTPConnection
from threading import Thread
from typing import Self

import pytest

from modellang_core.sdk.rest import Server

# SECTION: FIXTURES


@pytest.fixture
def server() -> Iterator[Server]:
    """
    Serve an ephemeral authenticated endpoint for one test.

    Yields
    ------
    Server
        Running loopback listener.
    """
    with Server(0, 'a' * 32) as http:
        thread = Thread(target=http.serve_forever, args=(0.01,))
        thread.start()
        try:
            yield http
        finally:
            http.shutdown()
            thread.join()


# !SECTION


# SECTION: TESTS


class TestRest:
    """Exercise loopback requests and access policy."""

    @pytest.mark.parametrize(
        ('path', 'headers', 'body', 'status'),
        [
            (
                'check',
                {},
                json.dumps({'source': 'ontology: Sample\nclasses:\n  - Shape\n'}),
                200,
            ),
            ('check', {'Origin': 'https://example.org'}, '{}', 403),
            ('check', {'Authorization': 'Bearer wrong'}, '{}', 403),
            ('check', {'Host': 'example.org'}, '{}', 403),
            ('check', {}, '{"file":"local.model"}', 400),
            ('check', {}, 'x' * 65537, 413),
            ('execute', {}, '{}', 404),
        ],
    )
    def test_access(
        self: Self,
        server: Server,
        path: str,
        headers: dict[str, str],
        body: str,
        status: int,
    ) -> None:
        """
        Authenticate and validate each independent operation.

        Parameters
        ----------
        server : Server
            Local test listener.
        path : str
            Operation path suffix.
        headers : dict[str, str]
            Overrides for the authorized defaults.
        body : str
            Serialized request body.
        status : int
            HTTP status code.
        """
        client = HTTPConnection('127.0.0.1', server.server_port, timeout=15)
        try:
            client.request(
                'POST',
                '/v1/' + path,
                body,
                {
                    'Authorization': 'Bearer ' + 'a' * 32,
                    'Content-Type': 'application/json',
                    'X-Request-Id': 'q',
                    **headers,
                },
            )
            response = client.getresponse()
            assert response.status == status
            data = json.loads(response.read())
            if status == 200:
                assert data['result']['valid']
                assert data['id'] == 'q'
            else:
                assert 'error' in data
        finally:
            client.close()

    def test_cancel(
        self: Self,
        server: Server,
    ) -> None:
        """
        Cancel only an authorized request.

        Parameters
        ----------
        server : Server
            Local test listener.
        """
        call = server.service.start('q', 'check', {'source': 'x'})
        assert callable(call)
        for token, status in [('wrong', 403), ('a' * 32, 202)]:
            client = HTTPConnection('127.0.0.1', server.server_port, timeout=5)
            try:
                client.request(
                    'DELETE',
                    '/v1/requests/q',
                    headers={'Authorization': 'Bearer ' + token},
                )
                assert client.getresponse().status == status
            finally:
                client.close()
        assert 'CANCELLED' in str(call())


# !SECTION
