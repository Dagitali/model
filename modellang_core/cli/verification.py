"""
:mod:`modellang_core.cli.verification` module.

Dispatch proof, verification, explanation, and export commands.
"""

from __future__ import annotations

import json
from argparse import Namespace
from pathlib import Path

from ..kernel import replay, require
from ..language.provenance import manifest
from ..language.records import Facts
from ..language.serialization import dump_ir
from ..language.source import source_level
from ..language.validation import checked, checked_file
from ..verification.certificates import certificate
from ..verification.serialization import output

# SECTION: FUNCTIONS


def dispatch(
    args: Namespace,
    src: str,
    path: Path | None,
) -> None:
    """
    Run the requested compilation or certificate operation.

    Parameters
    ----------
    args : Namespace
        Parsed command options.
    src : str
        Source text to interpret.
    path : Path
        Location of the source or artifact.

    Raises
    ------
    ValueError
        If the source, artifact, or requested explanation is invalid.
    """
    if args.action == 'verify':
        doc = json.loads(src)
        if args.against:
            ref = checked_file(args.against)
        if isinstance(doc, dict) and doc.get('format') == 'MODEL-lock/1':
            require(
                args.against and doc == manifest(ref),
                'lock requires matching --against source',
            )
            print(
                json.dumps(dict(status='VERIFIED', kind='lock'))
                if args.json
                else 'VERIFIED module lock',
            )
            return
        data = replay(doc)
        if args.against:
            require(
                certificate(ref)['payload'] == data,
                'certificate does not match source',
            )
        if args.json:
            print(
                json.dumps(
                    dict(
                        status='VERIFIED',
                        claims=len(data['claims']),
                        against_source=bool(args.against),
                    ),
                ),
            )
            return
        print(
            'VERIFIED',
            len(data['claims']),
            'claim(s)',
            'against source' if args.against else 'under embedded premises',
        )
        return
    program = checked(src, path)
    if args.action == 'compile':
        lock = manifest(program)
        output(path, '.modelir', dump_ir(program))
        output(path, '.modellock', lock)
        return
    if (
        args.action == 'export'
        and isinstance(program[1], Facts)
        and source_level(getattr(program[1], 'schema', {}).get('version')) >= 25
        and (
            program[1].schema.get('formulas')
            or 'natural_functions' in program[1].module.graph_blocks
        )
    ):
        from ..interop.lean import export_lean

        print(export_lean(src, path), end='')
        return
    facts = program[1]
    if (
        args.action == 'explain'
        and isinstance(facts, Facts)
        and getattr(facts, 'schema', {}).get('formulas')
    ):
        from ..logic.arguments import explain_arguments
        from ..logic.truth_tables import DEFAULT_MAX_ROWS

        require(args.fmt != 'latex', 'propositional explanations require text output')
        require(
            not program[3] and not facts.schema.get('induction'),
            'explain requires separate propositional and other proof requests',
        )
        limit = DEFAULT_MAX_ROWS if args.max_rows is None else args.max_rows
        result = explain_arguments(facts, formal=args.level == 'formal', max_rows=limit)
        print(json.dumps(dict(explanation=result)) if args.json else result)
        return
    if args.action == 'explain' and args.max_rows is not None:
        raise ValueError('--max-rows requires propositional formulas')
    if (
        args.action == 'export'
        and isinstance(facts, Facts)
        and getattr(facts, 'schema', {}).get('formulas')
    ):
        raise ValueError('legacy export supports signed Horn goals only')
    doc = certificate(program)
    if args.action == 'prove':
        output(path, '.modelproof', doc)
        print('PROVED', len(doc['payload']['claims']), 'claim(s)')
    else:
        from ..interop.lean_proofs import lean
        from ..presentation.explanations import explain

        if args.action == 'export':
            print(lean(doc['payload']))
            return
        result = explain(doc['payload'], args.level or 'beginner', args.fmt == 'latex')
        print(json.dumps(dict(explanation=result)) if args.json else result)


# !SECTION
