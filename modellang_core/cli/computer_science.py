"""
:mod:`modellang_core.cli.computer_science` module.

Handle computer science arguments, terminal output, and exit status.
"""

import argparse

from ..commands import file_operations, run_report
from ..tech import computer_science as engine

# SECTION: FUNCTIONS


def command(
    argv: list[str],
) -> int:
    """
    Run the computer_science command.

    Parameters
    ----------
    argv : list[str]
        Command-line arguments following the command name.

    Returns
    -------
    int
        Process exit status, with zero indicating success.
    """
    from ..language.validation import checked_file

    parser = argparse.ArgumentParser(
        prog='model computer-science',
        description='Check finite binary and linear search traces.',
    )
    operations = file_operations(
        parser,
        report='show results and probe bounds',
        trace='show the interval and index for every probe',
    )
    operations['trace'].add_argument('terms', action='append', metavar='name')
    return run_report(
        parser,
        argv,
        lambda args: engine.evaluate([args.op, *args.terms], checked_file(args.file)),
    )


# !SECTION
