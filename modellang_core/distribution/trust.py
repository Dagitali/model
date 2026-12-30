"""
:mod:`modellang_core.distribution.trust` module.

Check dictionary bytes against a consumer-controlled publisher policy.
No policy or key is discovered in an imported package.
"""

from __future__ import annotations

import re
import tomllib
from pathlib import Path
from typing import TYPE_CHECKING

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

from ..kernel import require

if TYPE_CHECKING:
    from .resolver import Package

# SECTION: FUNCTIONS


def verify_publishers(
    packages: dict[str, Package],
    policy: Path,
) -> dict[str, str]:
    """
    Verify all dictionary snapshots before binding their declarations.

    Parameters
    ----------
    packages : dict
        Resolved snapshots, including transitive dictionaries.
    policy : Path
        Independent allowlist of licenses, digests, and signing keys.

    Returns
    -------
    dict
        Verification method for each dictionary.

    Raises
    ------
    ValueError
        If a publisher, license, attribution, digest, or signature fails.
    """
    config = tomllib.loads(policy.read_text(encoding='utf8'))
    publishers = config.get('publishers')
    if set(config) != {'publishers'} or not isinstance(publishers, dict):
        raise ValueError('expected a publishers table in trust policy')
    methods = {}
    for name, package in sorted(packages.items()):
        publisher = package.publisher
        if not publisher:
            continue
        rule = publishers.get(publisher)
        if not isinstance(rule, dict):
            raise ValueError(f'{name}: untrusted publisher {publisher}')
        licenses = rule.get('licenses')
        require(
            isinstance(licenses, list)
            and package.license
            and package.license in licenses,
            f'{name}: missing or disallowed license',
        )
        require(package.attribution, f'{name}: missing attribution')
        if set(rule) == {'licenses', 'digests'}:
            pins = rule['digests']
            require(
                isinstance(pins, list) and package.digest in pins,
                f'{name}: untrusted dictionary digest',
            )
            methods[name] = 'digest'
            continue
        require(
            set(rule) == {'licenses', 'public_key', 'signatures'},
            f'{name}: invalid publisher policy or missing signature requirement',
        )
        key = rule['public_key']
        signatures = rule['signatures']
        signature = (
            signatures.get(package.digest) if isinstance(signatures, dict) else None
        )
        if not isinstance(key, str) or not re.fullmatch('[0-9a-fA-F]{64}', key):
            raise ValueError(f'{name}: invalid Ed25519 public key')
        if not isinstance(signature, str) or not re.fullmatch(
            '[0-9a-fA-F]{128}',
            signature,
        ):
            raise ValueError(f'{name}: missing or malformed Ed25519 signature')
        try:
            Ed25519PublicKey.from_public_bytes(bytes.fromhex(key)).verify(
                bytes.fromhex(signature),
                bytes.fromhex(package.digest),
            )
        except InvalidSignature:
            raise ValueError(f'{name}: invalid Ed25519 signature') from None
        methods[name] = 'Ed25519'
    return methods


# !SECTION
