"""
:mod:`modellang_core.language.domains` module.

Register domain extensions in their required declaration phases.
"""

from __future__ import annotations

from .records import Module
from .source import Node

# SECTION: FUNCTIONS


def install(
    module: Module,
    blocks: dict[str, Node],
) -> None:
    """
    Install reasoning and math extensions after signatures are known.

    Parameters
    ----------
    module : Module
        Module receiving the domain declarations.
    blocks : dict
        Original source sections with diagnostic locations.
    """
    if module.minor >= 19:
        from ..logic import contexts, spatial, temporal

        locations: dict[tuple[str, str], Node] = {}
        module.contexts = contexts.collect(blocks, locations=locations)
        module.context_results = contexts.evaluate(module.contexts, locations=locations)
        temporal.install(module, blocks)
        if 'spatial' in blocks:
            spatial.install(module, blocks['spatial'])
    if module.minor >= 5:
        from ..math.expressions.validation import setup as setup_expressions

        setup_expressions(module, blocks)
    if module.minor >= 6:
        from ..math import algebra

        algebra.setup(module, blocks)


def register(
    module: Module,
    blocks: dict[str, Node],
) -> None:
    """
    Read subject blocks that can introduce names before schema checks.

    Parameters
    ----------
    module : Module
        Module receiving the domain declarations.
    blocks : dict
        Original source sections with diagnostic locations.
    """
    if 'categories' in blocks:
        from ..math.category import read_block as read_categories

        module.categories = read_categories(module, blocks['categories'])
    if 'computer_science' in blocks:
        from ..tech.computer_science import read_block as read_searches

        module.search_runs = read_searches(module, blocks['computer_science'])
    if 'astronomy' in blocks:
        from ..science.astronomy import read_block as read_astronomy

        module.astronomy = read_astronomy(module, blocks['astronomy'])
    if 'meteorology' in blocks:
        from ..science.meteorology import read_block as read_weather

        module.weather = read_weather(module, blocks['meteorology'])
    if 'geology' in blocks:
        from ..science.geology import read_block as read_geology

        module.geology_results = read_geology(module, blocks['geology'])
    if 'biology' in blocks:
        from ..science.biology import read_block as read_biology

        read_biology(module, blocks['biology'])
    if 'chemistry' in blocks:
        from ..science.chemistry import read_block as read_chemistry

        module.chemistry_results = read_chemistry(module, blocks['chemistry'])
    if 'physics' in blocks:
        from ..science.physics import read_block

        module.physics_symbols, module.physics_results = read_block(
            blocks['physics'],
        )


# !SECTION
