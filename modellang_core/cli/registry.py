"""
:mod:`modellang_core.cli.registry` module.

Resolve registered commands lazily and forward their arguments.
"""

from collections.abc import Callable
from importlib import import_module
from types import ModuleType

# SECTION: CONSTANTS


# Only import registered modules. Most handlers consume the command name here.
COMMAND_MODULES = {
    'repl': '..interactive.repl',
    'si': '.si',
    'physics': '.physics',
    'chemistry': '.chemistry',
    'biology': '.biology',
    'geology': '.geology',
    'meteorology': '.meteorology',
    'astronomy': '.astronomy',
    'computer-science': '.computer_science',
    'category': '.category',
    'causal': '.causal',
    'fuzzy': '.fuzzy',
    'information': '.information',
    'infer': '.reasoning',
    'truth-table': '.truth_tables',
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
    'probability': '.probability',
    'modal': '.modal',
    'understand': '.passages',
    'equivalent': '.passages',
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
    handler: Callable[[list[str]], int] = command_module(action).command
    if action in {'understand', 'equivalent', 'discover', 'conjecture', 'refute'}:
        return handler(argv)
    return handler(argv[1:])


# !SECTION
