"""
:mod:`modellang_core.verification.certificates` module.

Select the proof format and assemble independently checked certificates.
"""

from __future__ import annotations

import json
from typing import Any

from ..kernel import digest, replay, require
from ..language.provenance import manifest
from ..logic.horn import Program
from .deduction import deduction_payload
from .horn import derive, horn_payload

# SECTION: FUNCTIONS


def certificate(
    program: Program,
) -> dict[str, Any]:
    """
    Produce a portable certificate for the program's obligations.

    Parameters
    ----------
    program : Program
        Parsed ontology, facts, rules, and commands.

    Returns
    -------
    dict
        Certificate ready for independent replay.
    """
    _, facts, rules, commands = program
    schema = getattr(facts, 'schema', {})
    if formulas := schema.get('formulas'):
        require(not commands and not schema.get('induction'), 'mixed proof obligations')
        deduction = deduction_payload(formulas)
        return pack(dict(lock=digest(manifest(program)), **deduction))
    lock = manifest(program)
    payload = horn_payload(program, lock)
    scripts = schema.get('scripts', {})
    namespace = lock['entry']
    for claim, (kind, _) in zip(
        payload['claims'],
        (c for c in commands if c[0] != 'select'),
        strict=False,
    ):
        script = scripts.get(claim['name']) if kind == 'theorem' else None
        claim['steps'] = derive(
            facts,
            rules,
            claim['given'],
            claim['goal'],
            script,
            namespace,
        )
    return pack(payload)


def pack(
    payload: dict[str, Any],
) -> dict[str, Any]:
    """
    Wrap the proof payload with its format and integrity digest.

    Parameters
    ----------
    payload : dict
        Structured request or proof data.

    Returns
    -------
    dict
        Envelope containing the payload and digest.
    """
    doc: dict[str, Any] = json.loads(
        json.dumps(
            dict(
                format='MODEL-Deduction/1' if 'axioms' in payload else 'MODEL-Horn/1',
                payload=payload,
                sha256=digest(payload),
            ),
        ),
    )
    replay(doc)
    return doc


# !SECTION
