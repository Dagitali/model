"""
:mod:`modellang_core.interactive.registry` module.

Resolve shared domain engines without starting a shell or loading CLI parsers.
"""

from collections.abc import Callable
from importlib import import_module

from ..logic.horn import Program

# SECTION: CONSTANTS


COMMAND_MODULES = {
    'astronomy': '..science.astronomy',
    'category': '..math.category',
    'causal': '..math.causal',
    'computer-science': '..tech.computer_science',
    'fuzzy': '..logic.fuzzy',
    'geology': '..science.geology',
    'information': '..math.information',
    'meteorology': '..science.meteorology',
}


# !SECTION


# SECTION: PROTECTED CONSTANTS


_DESCRIBE = frozenset({'causal', 'fuzzy', 'information'})


# !SECTION


# SECTION: FUNCTIONS


def evaluate(
    action: str,
    terms: list[str],
    program: Program | None = None,
) -> str:
    """
    Run a registered domain operation on a file or a live program.

    Parameters
    ----------
    action : str
        Command name without the shell prefix.
    terms : list of str
        Ordered operation and operands.
    program : Program, optional
        Current ontology, omitted for standalone calculations.

    Returns
    -------
    str
        Formatted result from the selected engine.

    Raises
    ------
    KeyError
        If the name is outside the registry.
    """
    engine = import_module(COMMAND_MODULES[action], __package__)
    if action in _DESCRIBE:
        describe: Callable[[Program | None, list[str]], str] = engine.describe
        return describe(program, terms)
    calculate: Callable[[list[str], Program | None], str] = engine.evaluate
    return calculate(terms, program)


# !SECTION
