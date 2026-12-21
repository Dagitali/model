"""Public Python API for MODEL."""

from .explorer import explore, explorer_html
from .construct import ProofSession
from .repl import Repl
from .database import Database
from .analogy import suggest_analogies, verify_analogy, transfer_analogy
from .document import review_document, build_document, trace_document
from .lean import export_lean, import_lean, verify_lean, roundtrip as lean_roundtrip
from .search import search_proofs
from .discovery import analyze as discover
from .probability_language import (
    encode as encode_probability,
    decode as decode_probability,
)
from .modal_language import encode as encode_modal, decode as decode_modal
from .time_language import compile_time, decode_time
from .advanced import compile_passage, equivalent, decode as decode_passage
from .concept_language import (
    encode as encode_concepts,
    decode as decode_concepts,
    reasons,
)
from .cli import decode, encode, run
from .language import compile_text, render_text, translate, suggest
from .semantics import normalize, compare, review
from .logic import close, verify
from .syntax import dump_ir, parse, serialize

__all__ = [
    "Database",
    "ProofSession",
    "Repl",
    "explore",
    "explorer_html",
    "suggest_analogies",
    "verify_analogy",
    "transfer_analogy",
    "review_document",
    "build_document",
    "trace_document",
    "export_lean",
    "import_lean",
    "verify_lean",
    "lean_roundtrip",
    "search_proofs",
    "discover",
    "encode_probability",
    "decode_probability",
    "encode_modal",
    "decode_modal",
    "compile_time",
    "decode_time",
    "compile_passage",
    "equivalent",
    "decode_passage",
    "encode_concepts",
    "decode_concepts",
    "reasons",
    "compile_text",
    "render_text",
    "translate",
    "suggest",
    "normalize",
    "compare",
    "review",
    "close",
    "decode",
    "dump_ir",
    "encode",
    "parse",
    "run",
    "serialize",
    "verify",
]
