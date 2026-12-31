"""
:mod:`modellang_core.language.loading` module.

Resolve imports, cache dependencies, and retain source locations.
"""

from __future__ import annotations

import re
from collections.abc import Mapping
from contextvars import ContextVar
from pathlib import Path
from types import MappingProxyType

from ..diagnostics import SourceError
from ..lexical import ID
from ..ontology import STD
from ..ontology.standard_library import STANDARD_LEVELS as STANDARD_LEVELS
from .declarations import bind
from .module_syntax import split
from .records import Module
from .source import CURRENT_HEADERS, Node, normalize_newlines, tree

# SECTION: CONSTANTS


BUFFERS: ContextVar[Mapping[Path, str]] = ContextVar(
    'editor_buffers',
    default=MappingProxyType({}),
)


# !SECTION


# SECTION: PROTECTED FUNCTIONS


def _read_import(
    dest: Path,
    rel: str,
    version: str,
    node: Node,
) -> str:
    """
    Read a resolved import using the importing module's language version.

    Parameters
    ----------
    dest : Path
        Resolved module path.
    rel : str
        Import spelling from the source.
    version : str
        Language header of the importing module.
    node : Node
        Import declaration for missing file diagnostics.

    Returns
    -------
    str
        Module text with local editor overlays or legacy standard headers.
    """
    editable = rel.endswith('.model')
    buffered = BUFFERS.get().get(dest) if editable else None
    node.check(
        buffered is not None or dest.is_file(),
        f'missing module {rel}',
    )
    imported = (
        normalize_newlines(buffered)
        if buffered is not None
        else dest.read_text(encoding='utf8')
    )
    # Keep the original standard-library source and proof hashes for
    # callers using compatibility headers.
    if rel.startswith('std.') and not editable and version not in CURRENT_HEADERS:
        level = STANDARD_LEVELS[rel]
        imported = imported.replace(
            'version: 1',
            f'version: 0.{level}',
            1,
        )
    return imported


# !SECTION


# SECTION: FUNCTIONS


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
    namespaces: dict[str, Module] = {}
    active: list[Path | None] = []
    root = path.parent if path else None
    project = None

    def visit(
        text: str,
        file: Path | None,
    ) -> Module:
        """
        Link a module and cache it after resolving all its imports.

        Parameters
        ----------
        text : str
            Source text to interpret.
        file : Path
            Source file to inspect.

        Returns
        -------
        Module
            Linked module.

        Raises
        ------
        ValueError
            If an import is cyclic or the dependency is invalid.
        SourceError
            If a dependency fails validation at its own source location.
        """
        nonlocal project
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
                first = namespaces[ns]
                raise ValueError(
                    f'line {module.namespace_line}: duplicate namespace {ns}'
                    f' (first declared at {first.path or '<input>'}:{first.namespace_line})',
                )
            namespaces[ns] = module
            if 'imports' in blocks:
                if file is None or root is None:
                    raise ValueError('imports require an input file path')
                for alias, rel, node in blocks['imports'].mapping():
                    node.check(
                        re.fullmatch(ID, alias) and rel,
                        'expected alias: relative/path.model',
                    )
                    package = None
                    if rel.startswith('pkg.') and not rel.endswith('.model'):
                        from ..distribution.packages import installed

                        node.check(
                            module.minor >= 12 and root.name == 'src',
                            'package imports require a typed entry under src/',
                        )
                        if project is None:
                            project = installed(root.parent)
                        dest = project.resolve(file, rel[4:])
                        package = project.packages[rel[4:]]
                    elif rel.startswith('std.') and not rel.endswith('.model'):
                        node.check(
                            module.minor >= 7 and rel in STANDARD_LEVELS,
                            f'unknown standard module {rel}',
                        )
                        dest = STD / (rel[4:] + '.model')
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
                    dependency = cache.get(dest)
                    if dependency is None:
                        if dest in active:
                            chain = ' -> '.join(p.name for p in (*active, dest) if p)
                            node.fail('import cycle: ' + chain)
                        node.check(len(active) < 64, 'import depth exceeds 64')

                        # Bind the exact snapshot checked by the package loader.
                        imported = (
                            normalize_newlines(package.source.decode())
                            if package is not None
                            else _read_import(dest, rel, module.version, node)
                        )
                        dependency = visit(imported, dest)
                        if package is not None and project is not None:
                            record = package.record(project.bindings[package.name])
                            record.pop('dependencies')
                            dependency.package_record = dict(record, name=package.name)
                    node.check(
                        dependency.minor <= module.minor,
                        'cannot import a newer language version',
                    )
                    module.imports[alias] = dependency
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
    return path.read_text(encoding='utf8') if text is None else normalize_newlines(text)


# !SECTION
