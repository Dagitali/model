"""
:mod:`modellang_core.cli.registry` module.

Register CLI adapters and resolve command names lazily.
"""

from importlib import import_module
from types import ModuleType

# SECTION: CONSTANTS


# Only import registered modules. Most handlers consume the command name here.
COMMAND_MODULES = {
    'capabilities': '.inspection',
    'dependencies': '.inspection',
    'find': '.inspection',
    'grammar': '.inspection',
    'map': '.inspection',
    'operators': '.inspection',
    'references': '.inspection',
    'show': '.inspection',
    'signature': '.inspection',
    'type': '.inspection',
    'diagnose': '.repairs',
    'explain-error': '.repairs',
    'fix': '.repairs',
    'guide': '.agents',
    'schema': '.agents',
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
    'sdk': '.sdk',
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
SUBCOMMANDS = ['repl', *COMMAND_MODULES, 'dictionary']


# !SECTION


# SECTION: FUNCTIONS


def command_module(
    action: str,
) -> ModuleType:
    """
    Resolve a registered CLI command relative to the CLI package.

    Parameters
    ----------
    action : str
        Registered command name.

    Returns
    -------
    ModuleType
        Lazily imported implementation of the registered command.
    """
    return import_module(COMMAND_MODULES[action], __package__)


# !SECTION
