"""
:mod:`model` module.

Launch MODEL from a source checkout.

Notes
-----
The wrapper also exposes the original parsing, inference, and proof functions.
"""

from modellang_core import close, decode, encode, parse, run, verify
from modellang_core.cli import main

# SECTION: EXPORTS / PACKAGE API


__all__ = ['close', 'decode', 'encode', 'parse', 'run', 'verify']


# !SECTION


# SECTION: MAIN ENTRY POINT


if __name__ == '__main__':
    raise SystemExit(main())


# !SECTION
