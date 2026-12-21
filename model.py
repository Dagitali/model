"""Compatibility launcher for source checkouts."""

from modellang_core import close, decode, encode, parse, run, verify
from modellang_core.cli import main

__all__ = ['close', 'decode', 'encode', 'parse', 'run', 'verify']
if __name__ == '__main__':
    raise SystemExit(main())
