"""
:mod:`tests.unit.distribution.test_u_trust` module.

Verify dictionary identities with independent digest and signature policies.
"""

from pathlib import Path
from typing import Self

import pytest
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from modellang_core.distribution.resolver import Package, local
from modellang_core.distribution.trust import verify_publishers
from tests import ROOT

# SECTION: TESTS


class TestPublisherPolicy:
    """Require explicit permission for each dictionary."""

    @pytest.mark.parametrize(
        ('change', 'message'),
        [
            ('publisher', 'untrusted publisher'),
            ('license', 'disallowed license'),
            ('attribution', 'missing attribution'),
            ('digest', 'untrusted dictionary digest'),
        ],
    )
    def test_digest_policy(
        self: Self,
        change: str,
        message: str,
    ) -> None:
        """
        Deny a package when any required property fails.

        Parameters
        ----------
        change, message : str
            Invalidated field and expected reason.
        """
        package = local(ROOT / 'projects/rodents')
        policy = ROOT / 'projects/jerry/trust.toml'
        manifest = package.manifest
        if change == 'attribution':
            manifest = manifest.partition(b'attribution =')[0]
        elif change == 'license':
            manifest = manifest.replace(b'MIT', b'Other')
        elif change == 'publisher':
            manifest = manifest.replace(b'field-club', b'other')
        changed = Package(manifest, package.source + b'\n')
        with pytest.raises(ValueError, match=message):
            verify_publishers({'rodents': changed}, policy)

    @pytest.mark.parametrize(
        'fault',
        ['none', 'wrong-key', 'missing', 'forged', 'downgrade'],
    )
    def test_ed25519(
        self: Self,
        tmp_path: Path,
        fault: str,
    ) -> None:
        """
        Verify detached signatures and reject digest-only fallback.

        Parameters
        ----------
        tmp_path : Path
            Independent consumer configuration directory.
        fault : str
            Alteration applied after signing.
        """
        package = local(ROOT / 'projects/rodents')
        key = Ed25519PrivateKey.generate()
        signature = key.sign(bytes.fromhex(package.digest)).hex()
        if fault == 'wrong-key':
            key = Ed25519PrivateKey.generate()
        if fault == 'forged':
            signature = '00' * 64
        public = key.public_key().public_bytes_raw().hex()
        config = tmp_path / 'trust.toml'
        contents = f'[publishers.field-club]\nlicenses=["MIT"]\npublic_key="{public}"\n'
        if fault == 'downgrade':
            contents += f'digests=["{package.digest}"]\n'
        if fault != 'missing':
            contents += f'signatures."{package.digest}"="{signature}"\n'
        config.write_text(contents, encoding='utf8')
        if fault == 'none':
            assert verify_publishers({'rodents': package}, config) == {
                'rodents': 'Ed25519',
            }
        else:
            with pytest.raises(ValueError, match='signature'):
                verify_publishers({'rodents': package}, config)


# !SECTION
