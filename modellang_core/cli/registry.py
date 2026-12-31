"""
:mod:`modellang_core.cli.registry` module.

Resolve registered commands lazily and forward their arguments.
"""

from importlib import import_module
from types import ModuleType

# SECTION: CONSTANTS


# Only import registered modules. Most handlers consume the command name here.
COMMAND_MODULES = {
    'repl': '..interactive.repl',
    'si': '.si',
    'physics': '..science.physics',
    'chemistry': '..science.chemistry',
    'biology': '..science.biology',
    'geology': '..science.geology',
    'meteorology': '..science.meteorology',
    'astronomy': '..science.astronomy',
    'computer-science': '..tech.computer_science',
    'category': '..math.category',
    'causal': '.causal',
    'fuzzy': '..logic.fuzzy',
    'information': '..math.information',
    'infer': '.reasoning',
    'truth-table': '..logic.truth_tables',
    'sdk': '..protocol',
    'self-test': '.selftest',
    'construct': '..interactive.construct',
    'explore': '..interactive.explorer',
    'analogy': '.analogy',
    'document': '.documents',
    'lean': '..interop.lean',
    'search': '.search',
    'discover': '.discovery',
    'conjecture': '.discovery',
    'refute': '.discovery',
    'probability': '..natural_language.probability',
    'modal': '..natural_language.modal',
    'understand': '..natural_language.passages',
    'equivalent': '..natural_language.passages',
    'db': '.database',
}
SUBCOMMANDS = [*COMMAND_MODULES, 'dictionary']


# !SECTION


# SECTION: FUNCTIONS


def command_module(
    action: str,
) -> ModuleType:
    """
    Resolve a registered CLI or shell command relative to the CLI package.

    Parameters
    ----------
    action : str
        Command name without the shell's leading colon.

    Returns
    -------
    ModuleType
        Lazily imported implementation of the registered command.
    """
    return import_module(COMMAND_MODULES[action], __package__)


def dispatch(
    argv: list[str],
) -> int:
    """
    Invoke a registered adapter, retaining verbs for shared handlers.

    Parameters
    ----------
    argv : list of str
        Registered command followed by its arguments.

    Returns
    -------
    int
        Exit status returned by the adapter.
    """
    action = argv[0]
    handler = command_module(action).command
    if action in {'understand', 'equivalent', 'discover', 'conjecture', 'refute'}:
        return handler(argv)
    return handler(argv[1:])


# !SECTION
