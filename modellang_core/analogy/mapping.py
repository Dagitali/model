"""
:mod:`modellang_core.analogy.mapping` module.

Bind and substitute symbols and serialize proposed mappings.
"""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path
from typing import cast

from ..kernel import require
from .theory import Term, Theory

# SECTION: FUNCTIONS


def bind(
    a: Theory,
    b: Theory,
    pairs: dict[str, str],
    complete: bool,
) -> dict[str, str]:
    """
    Complete the symbol mapping subject to the pinned pairs.

    Parameters
    ----------
    a : Theory
        Source theory.
    b : Theory
        Target theory.
    pairs : dict
        Target symbol for each pinned source symbol.
    complete : bool
        Whether all required symbols must be mapped.

    Returns
    -------
    dict
        Source symbols paired with target symbols.

    Raises
    ------
    ValueError
        If the mapping is ambiguous or pairs incompatible symbols.
    """
    mapping = {a.qualify(x): b.qualify(y) for x, y in pairs.items()}
    require(len(set(mapping.values())) == len(mapping), 'mapping must be injective')
    for x, y in mapping.items():
        require(
            a.types[x] == b.types[y],
            'incompatible symbol kinds for ' + x + ' and ' + y,
        )
        if a.types[x] == 'attribute':
            require(
                a.prover.signatures[x].range == b.prover.signatures[y].range,
                'incompatible attribute types',
            )
    missing = a.types.keys() - mapping.keys()
    require(
        not complete or not missing,
        'unmapped symbols: ' + ', '.join(sorted(missing)),
    )
    return mapping


def plan_text(
    source: Path,
    target: Path,
    mapping: dict[str, str],
    path: Path,
) -> str:
    """
    Serialize a proposed mapping as a MODEL analogy plan.

    Parameters
    ----------
    source : Path
        Source theory file.
    target : Path
        Target theory file.
    mapping : dict
        Substitutions keyed by the original symbols.
    path : Path
        Location of the source or artifact.

    Returns
    -------
    str
        Complete plan text with pinned pairs.
    """
    lines = [
        'ontology: ProposedAnalogy',
        'version: 1',
        'analogy:',
        '  source: ' + relative(source, path),
        '  target: ' + relative(target, path),
        '  map:',
    ]
    return (
        '\n'.join(lines + [f'    {x}: {y}' for x, y in sorted(mapping.items())]) + '\n'
    )


def relative(
    file: Path,
    base: Path,
) -> str:
    """
    Express an ontology path relative to the plan directory.

    Parameters
    ----------
    file : Path
        Source file to inspect.
    base : Path
        Directory from which the path is resolved.

    Returns
    -------
    str
        Path spelling used inside the plan.
    """
    path = Path(file).resolve()
    root = Path(base).resolve().parent
    require(
        path.is_relative_to(root) and path.suffix == '.model',
        'place output in the same directory as, or above, its .model inputs',
    )
    name = path.relative_to(root).as_posix()
    require(
        not name.startswith(('std.', 'pkg.')) and not any(c in name for c in '#\n\r\t'),
        'unsupported relative filename',
    )
    return name


def replace[T: Term](
    t: T,
    mapping: dict[str, str],
) -> T:
    """
    Substitute mapped symbols throughout a nested expression.

    Parameters
    ----------
    t : object
        Term or expression subtree being processed.
    mapping : dict
        Substitutions keyed by the original symbols.

    Returns
    -------
    object
        Expression with the same tuple shape and renamed string leaves.
    """
    # Substitution preserves tuple positions and changes only strings.
    if isinstance(t, tuple):
        return cast(T, tuple(replace(a, mapping) for a in t))
    if isinstance(t, str):
        return cast(T, mapping.get(t, t))
    return t


def symbols(
    term: Term,
) -> Iterator[str]:
    """
    Walk the string leaves of a nested term in source order.

    Parameters
    ----------
    term : Term
        Structural feature or premise to inspect.

    Yields
    ------
    str
        Candidate names for lookup in the caller's vocabulary.
    """
    if isinstance(term, tuple):
        for child in term:
            yield from symbols(child)
    elif isinstance(term, str):
        yield term


# !SECTION
