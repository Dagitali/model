"""
:mod:`tests.integration.verification.test_i_horn` module.

Check explicit Horn scripts and reject corrupted derivations.
"""

from typing import Self

import pytest

from modellang_core.kernel import digest, replay
from modellang_core.language.validation import checked
from tests import EXAMPLES
from tests.support.cli import cli_error, cli_output
from tests.support.examples import certificate
from tests.support.headers import compatibility_header

# SECTION: CONSTANTS


PROOFS = EXAMPLES / 'proofs'
FILE = PROOFS / 'squares.model'
SRC = FILE.read_text(encoding='utf-8')


# !SECTION


# SECTION: TESTS


class TestProof:
    """Exercise proof certificates and source manifests."""

    @pytest.mark.parametrize(
        ('original', 'replacement', 'diagnostic'),
        [
            ('      - qed', '', 'expected apply steps followed by qed'),
            (
                'apply: square_is_rectangle',
                'apply: rectangle_is_quadrilateral',
                'requires one new conclusion',
            ),
            ('      - apply: rectangle_is_quadrilateral', '', 'qed does not establish'),
            ('apply: square_is_rectangle', 'apply: absent', 'unknown proof rule'),
            ('version: 1', compatibility_header(9), 'expected given and prove'),
        ],
        ids=['missing-qed', 'wrong-order', 'missing-step', 'unknown-rule', 'header'],
    )
    def test_invalid_script(
        self: Self,
        original: str,
        replacement: str,
        diagnostic: str,
    ) -> None:
        """
        Reject an invalid proof script for the expected reason.

        Parameters
        ----------
        original, replacement : str
            Script fragment and its invalid substitute.
        diagnostic : str
            Expected rejection message.
        """
        assert original in SRC
        error = cli_error('prove', '-', source=SRC.replace(original, replacement))
        assert diagnostic in error

    def test_script(self: Self) -> None:
        """Replay an explicit proof script."""
        cli_output('prove', FILE)

    def test_shared_variable(self: Self) -> None:
        """Preserve shared variable bindings."""
        src = """ontology: Chain
rules:
  step: ?x link ?y ∧ ?y link ?z ⇒ ?x link ?z
facts:
  - A link B
  - B link C
  - D link E
proofs:
  - A link C"""
        doc = certificate(checked(src, None))
        doc['payload']['claims'][0]['steps'][0][1][1] = 2
        doc['sha256'] = digest(doc['payload'])
        with pytest.raises(ValueError, match='inconsistent'):
            replay(doc)


class TestStepReplay:
    """Check mutations independently against a fresh valid certificate."""

    # SECTION: FIXTURES

    @pytest.fixture(autouse=True)
    def prepare_certificate(self: Self) -> None:
        """Generate a valid proof before each corruption attempt."""
        self.document = certificate(checked(SRC, None))

    # !SECTION

    # SECTION: TESTS

    @pytest.mark.parametrize(
        ('field', 'value', 'diagnostic'),
        [
            (0, 'missing', 'unknown rule'),
            (1, [], 'wrong premise count'),
            (1, [1], 'forward or invalid reference'),
            (1, [-1], 'forward or invalid reference'),
            (1, [False], 'forward or invalid reference'),
            (2, ['isa', '?x', 'Shapes.Quadrilateral'], 'invalid conclusion'),
            (2, ['¬isa', '?x', 'Shapes.Rectangle'], 'invalid conclusion'),
        ],
        ids=['rule', 'arity', 'forward', 'negative', 'boolean', 'conclusion', 'sign'],
    )
    def test_invalid_step(
        self: Self,
        field: int,
        value: object,
        diagnostic: str,
    ) -> None:
        """
        Reject a corrupted proof step even with a matching checksum.

        Parameters
        ----------
        field, value : int, object
            Step position and replacement value.
        diagnostic : str
            Expected replay failure.
        """
        doc = self.document
        payload = doc['payload']
        payload['claims'][0]['steps'][0][field] = value
        doc['sha256'] = digest(payload)
        with pytest.raises(ValueError, match=diagnostic):
            replay(doc)

    def test_truncated_proof(self: Self) -> None:
        """Check integrity before checking whether the goal was derived."""
        doc = self.document
        doc['payload']['claims'][0]['steps'].pop()
        with pytest.raises(ValueError, match='checksum'):
            replay(doc)
        doc['sha256'] = digest(doc['payload'])
        with pytest.raises(ValueError, match='goal was not derived'):
            replay(doc)

    # !SECTION


# !SECTION
