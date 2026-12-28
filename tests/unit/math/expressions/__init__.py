"""
:mod:`tests.unit.math.expressions` package.

Run expression cases with a shared ontology header.
"""

from functools import partial

from tests.support.cli import execute

# SECTION: CONSTANTS


BASE = 'ontology: T\nversion: 1\n'
run_math = partial(execute, header=BASE)


# !SECTION
