"""
:mod:`modellang_core` package.

Expose the public Python API for MODEL.

Notes
-----
The package exports the parser, reasoning tools, and proof sessions. Use
:mod:`modellang_core.v1` for the versioned SDK.
"""

from .advanced import compile_passage, equivalent
from .advanced import decode as decode_passage
from .analogy import suggest_analogies, transfer_analogy, verify_analogy
from .cli import decode, encode, run
from .concept_language import (
    decode as decode_concepts,
)
from .concept_language import (
    encode as encode_concepts,
)
from .concept_language import (
    reasons,
)
from .construct import ProofSession
from .database import Database
from .discovery import analyze as discover
from .document import build_document, review_document, trace_document
from .explorer import explore, explorer_html
from .language import compile_text, render_text, suggest, translate
from .lean import export_lean, import_lean, verify_lean
from .lean import roundtrip as lean_roundtrip
from .logic.horn import close, verify
from .logic.modal_language import decode as decode_modal
from .logic.modal_language import encode as encode_modal
from .logic.search import search_proofs
from .probability_language import (
    decode as decode_probability,
)
from .probability_language import (
    encode as encode_probability,
)
from .repl import Repl
from .semantics import compare, normalize, review
from .syntax import dump_ir, parse, serialize
from .time_language import compile_time, decode_time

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


# !SECTION
