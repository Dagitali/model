"""
:mod:`modellang_core.module_loading` module.

Resolve imports, cache dependencies, and retain source locations.
"""

from __future__ import annotations

import re
from collections.abc import Mapping
from contextvars import ContextVar
from pathlib import Path
from types import MappingProxyType

from .declarations import Module, bind
from .diagnostics import SourceError
from .logic.horn import ID
from .module_syntax import split
from .source_syntax import CURRENT_HEADERS, tree

# SECTION: CONSTANTS


# Original parser level of each bundled module for compatibility imports.
STANDARD_LEVELS = {
    f'std.{name}': level
    for level, names in {
        7: 'logic sets numbers algebra geometry',
        10: 'functions relations statistics probability number_theory',
        27: (
            'si physics chemistry biology geology meteorology '
            'astronomy computer_science category'
        ),
    }.items()
    for name in names.split()
}
BUFFERS: ContextVar[Mapping[Path, str]] = ContextVar(
    'editor_buffers',
    default=MappingProxyType({}),
)


# !SECTION


# SECTION: FUNCTIONS


def read_buffer(
    path: Path,
) -> str:
    """
    Prefer unsaved editor text, falling back to the UTF-8 file.

    Parameters
    ----------
    path : Path
        Location of the source or artifact.

    Returns
    -------
    str
        Source text, including an intentionally empty editor buffer.
    """
    text = BUFFERS.get().get(path.resolve())
    return path.read_text(encoding='utf8') if text is None else text


def load(
    source: str,
    path: Path | None,
) -> tuple[Module, list[Module]]:
    """
    Load the entry module and its transitive dependencies.

    Parameters
    ----------
    source : str
        Source text to interpret.
    path : Path
        Location of the source or artifact.

    Returns
    -------
    tuple
        Entry module and all loaded modules.
    """
    cache: dict[Path | None, Module] = {}
    namespaces: dict[str, Path | None] = {}
    active: list[Path | None] = []
    root = path.parent if path else None
    project = None

    def visit(
        text: str,
        file: Path | None,
    ) -> Module:
        """
        Load a dependency once and detect import cycles.

        Parameters
        ----------
        text : str
            Source text to interpret.
        file : Path
            Source file to inspect.

        Returns
        -------
        Module
            Cached or newly parsed dependency.

        Raises
        ------
        ValueError
            If an import is cyclic or the dependency is invalid.
        SourceError
            If a dependency fails validation at its own source location.
        """
        nonlocal project
        if file in active:
            raise ValueError(
                'import cycle: '
                + ' -> '.join(f.name for f in active + [file] if f is not None),
            )
        if file in cache:
            return cache[file]
        if len(active) >= 64:
            raise ValueError('import depth exceeds 64')
        active.append(file)
        try:
            module, blocks = split(text)
            module.path = file
            if 'analogy' in blocks:
                blocks['analogy'].check(
                    len(active) == 1
                    and {k for k, _, _ in tree(text).mapping()}
                    == {'ontology', 'version', 'analogy'},
                    'analogy plans must be standalone',
                )
            ns = module.namespace
            if ns in namespaces:
                raise ValueError(f'duplicate namespace {ns}')
            namespaces[ns] = file
            if 'imports' in blocks:
                if file is None or root is None:
                    raise ValueError('imports require an input file path')
                for alias, rel, node in blocks['imports'].mapping():
                    node.check(
                        re.fullmatch(ID, alias) and rel,
                        'expected alias: relative/path.model',
                    )
                    if rel.startswith('pkg.') and not rel.endswith('.model'):
                        from .packages import installed

                        node.check(
                            module.minor >= 12 and root.name == 'src',
                            'package imports require a typed entry under src/',
                        )
                        if project is None:
                            project = installed(root.parent)
                        dest = project.resolve(file, rel[4:])
                    elif rel.startswith('std.') and not rel.endswith('.model'):
                        node.check(
                            module.minor >= 7 and rel in STANDARD_LEVELS,
                            f'unknown standard module {rel}',
                        )
                        dest = (
                            Path(__file__).resolve().parent
                            / 'stdlib'
                            / (rel[4:] + '.model')
                        )
                    else:
                        node.check(
                            rel.endswith('.model') and not Path(rel).is_absolute(),
                            'expected alias: relative/path.model',
                        )
                        dest = (file.parent / rel).resolve()
                        node.check(
                            file.is_relative_to(root)
                            and dest.is_relative_to(root)
                            and dest.suffix == '.model',
                            'import outside project directory',
                        )
                    editable = not rel.startswith(('std.', 'pkg.')) or rel.endswith(
                        '.model',
                    )
                    buffered = BUFFERS.get().get(dest) if editable else None
                    node.check(
                        buffered is not None or dest.is_file(),
                        f'missing module {rel}',
                    )
                    imported = (
                        buffered
                        if buffered is not None
                        else dest.read_text(encoding='utf8')
                    )
                    # Keep the original standard-library source and proof hashes for
                    # callers using compatibility headers.
                    if (
                        rel.startswith('std.')
                        and not editable
                        and module.version not in CURRENT_HEADERS
                    ):
                        level = STANDARD_LEVELS[rel]
                        imported = imported.replace(
                            'version: 1',
                            f'version: 0.{level}',
                            1,
                        )
                    module.imports[alias] = visit(imported, dest)
            if any(d.minor > module.minor for d in module.imports.values()):
                raise ValueError('cannot import a newer language version')
            bind(module, blocks)
            cache[file] = module
            return module
        except SourceError:
            raise
        except ValueError as e:
            raise SourceError(file, text, str(e)) from None
        finally:
            active.pop()

    entry = visit(source, path)
    return entry, list(cache.values())


# !SECTION
