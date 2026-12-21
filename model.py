"""Compatibility launcher for source checkouts."""

from model_lang import close, decode, encode, parse, run, verify
from model_lang.cli import main

__all__ = ["close", "decode", "encode", "parse", "run", "verify"]
if __name__ == "__main__":
    raise SystemExit(main())
