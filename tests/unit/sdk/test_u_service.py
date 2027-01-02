"""
:mod:`tests.unit.sdk.test_u_service` module.

Check the bounded service interface.
"""

from typing import Self

import pytest

from modellang_core.sdk.service import MAX_INPUT, Service, decode

# SECTION: TESTS


class TestService:
    """Reject unsafe arguments and bound concurrent work."""

    @pytest.mark.parametrize(
        'data',
        [b'{}' * MAX_INPUT, b'{"a":1,"a":2}', b'{"a":NaN}', b'[]', b'\xff'],
    )
    def test_decode(
        self: Self,
        data: bytes,
    ) -> None:
        """
        Require an unambiguous UTF-8 object.

        Parameters
        ----------
        data : bytes
            One UTF-8 JSON message.
        """
        with pytest.raises(ValueError):
            decode(data)

    @pytest.mark.parametrize(
        ('method', 'params', 'code'),
        [
            ('run', {}, 'UNKNOWN_METHOD'),
            ('ask', {'file': 'local.model'}, 'INVALID_PARAMS'),
            ('check', {'source': '', 'file': 'local.model'}, 'INVALID_PARAMS'),
            ('check', {'source': 'é' * MAX_INPUT}, 'INPUT_LIMIT'),
            ('infer', {'source': None}, 'INVALID_PARAMS'),
        ],
    )
    def test_denied(
        self: Self,
        method: str,
        params: dict[str, object],
        code: str,
    ) -> None:
        """
        Deny invalid requests before acquiring a worker.

        Parameters
        ----------
        method : str
            Operation under test.
        params : dict[str, object]
            Client arguments under test.
        code : str
            Diagnostic identifier.
        """
        result = Service().start(1, method, params)
        assert isinstance(result, dict)
        assert isinstance(result['error'], dict)
        assert result['error']['code'] == code

    def test_slots(self: Self) -> None:
        """
        Refuse duplicate IDs and excess work without queueing.
        """
        service = Service()
        params = {'source': 'x'}
        assert callable(service.start(1, 'check', params))
        assert 'DUPLICATE_ID' in str(service.start(1, 'check', params))
        assert callable(service.start(2, 'check', params))
        assert 'BUSY' in str(service.start(3, 'check', params))
        assert not service.cancel(3)


# !SECTION
