"""
:mod:`modellang_core` package.

Expose the public Python API for MODEL.

Notes
-----
The package exports the parser, reasoning tools, and proof sessions. Use
:mod:`modellang_core.v1` for the versioned SDK.
"""

from typing import TYPE_CHECKING

from .analogy import suggest_analogies, transfer_analogy, verify_analogy
from .documents.review import build_document, review_document
from .documents.tracing import trace_document
from .interactive.construct import ProofSession
from .interactive.explorer import explore, explorer_html
from .interop.lean import export_lean, import_lean, verify_lean
from .interop.lean import roundtrip as lean_roundtrip
from .language.syntax import dump_ir, parse, serialize
from .logic.horn import close, verify
from .logic.proofs.search import search_proofs
from .natural_language.basic import decode, encode
from .natural_language.concepts import (
    decode as decode_concepts,
)
from .natural_language.concepts import (
    encode as encode_concepts,
)
from .natural_language.concepts import (
    reasons,
)
from .natural_language.modal import decode as decode_modal
from .natural_language.modal import encode as encode_modal
from .natural_language.passages import compile_passage, equivalent
from .natural_language.passages import decode as decode_passage
from .natural_language.probability import (
    decode as decode_probability,
)
from .natural_language.probability import (
    encode as encode_probability,
)
from .natural_language.time import compile_time, decode_time
from .natural_language.translation import (
    compare,
    compile_text,
    normalize,
    render_text,
    review,
    suggest,
    translate,
)

if TYPE_CHECKING:
    from .discovery.analysis import analyze as discover
    from .interactive.repl import Repl
    from .runtime.execution import run
    from .storage.database import Database

# SECTION: EXPORTS / PACKAGE API


__all__ = [
    'Database',
    'ProofSession',
    'Repl',
    'explore',
    'explorer_html',
    'suggest_analogies',
    'verify_analogy',
    'transfer_analogy',
    'review_document',
    'build_document',
    'trace_document',
    'export_lean',
    'import_lean',
    'verify_lean',
    'lean_roundtrip',
    'search_proofs',
    'discover',
    'encode_probability',
    'decode_probability',
    'encode_modal',
    'decode_modal',
    'compile_time',
    'decode_time',
    'compile_passage',
    'equivalent',
    'decode_passage',
    'encode_concepts',
    'decode_concepts',
    'reasons',
    'compile_text',
    'render_text',
    'translate',
    'suggest',
    'normalize',
    'compare',
    'review',
    'close',
    'decode',
    'dump_ir',
    'encode',
    'parse',
    'run',
    'serialize',
    'verify',
]


def __dir__() -> list[str]:
    """
    Include deferred public names in package introspection.

    Returns
    -------
    list of str
        Sorted module attributes and deferred public names.
    """
    return sorted(set(globals()).union(__all__))


if not TYPE_CHECKING:

    def __getattr__(
        name: str,
    ) -> object:
        """
        Load database, discovery, REPL, and runner exports only when requested.

        Parameters
        ----------
        name : str
            Missing package attribute.

        Returns
        -------
        object
            Original class or function from its defining module.

        Raises
        ------
        AttributeError
            If the name is not a deferred export.
        """
        if name == 'Database':
            from .storage.database import Database

            globals()[name] = Database
            return Database
        if name == 'Repl':
            from .interactive.repl import Repl

            globals()[name] = Repl
            return Repl
        if name == 'discover':
            from .discovery.analysis import analyze

            globals()[name] = analyze
            return analyze
        if name == 'run':
            from .runtime.execution import run

            globals()[name] = run
            return run
        raise AttributeError(f'module {__name__!r} has no attribute {name!r}')


# !SECTION
