"""
:mod:`modellang_core.packages` module.

Project commands and immutable, project-local package installations.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
import tempfile
import zipfile
from collections.abc import Iterator
from pathlib import Path
from typing import Any, Self

from .kernel import require
from .logic import Program
from .resolver import COMMIT, FILES, NAME, Package, Resolver, local, matches, origin

# SECTION: CONSTANTS


COMMANDS = ('init', 'lock', 'sync', 'tree', 'test', 'build', 'install', 'docs')
_ARCHIVE_LIMIT = 32 * 1024 * 1024
FORMAT = 'MODEL-packages/1'


# !SECTION


# SECTION: FUNCTIONS (1 of 2)


def encoded(
    doc: dict[str, Any],
) -> bytes:
    """
    Encode deterministic JSON for an archive or lock file.

    Parameters
    ----------
    doc : dict
        Record to serialize as JSON.

    Returns
    -------
    bytes
        UTF-8 bytes with stable key ordering.
    """
    return (
        json.dumps(doc, indent=2, sort_keys=True, ensure_ascii=False) + '\n'
    ).encode()


def safe(
    root: Path,
    relative: str,
) -> Path:
    """
    Resolve a relative path within the package root.

    Parameters
    ----------
    root : Path
        Project or package directory.
    relative : str
        Path relative to the package directory.

    Returns
    -------
    Path
        Validated path inside the project.
    """
    p = root
    for part in Path(relative).parts:
        require(part not in ('..', '.') and not Path(part).is_absolute(), 'unsafe path')
        p = p / part
        require(not p.is_symlink(), f'refusing symlink {p}')
    return p


def write(
    root: Path,
    relative: str,
    data: bytes,
) -> None:
    """
    Write package data beneath a validated root.

    Parameters
    ----------
    root : Path
        Project or package directory.
    relative : str
        Path relative to the package directory.
    data : bytes
        File contents to write.
    """
    p = safe(root, relative)
    p.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=p.parent, delete=False) as f:
        tmp = Path(f.name)
        f.write(data)
    try:
        tmp.replace(p)
    finally:
        tmp.unlink(missing_ok=True)


def folder(
    digest: str,
) -> str:
    """
    Derive a project-local package directory from a digest.

    Parameters
    ----------
    digest : str
        Content digest identifying the snapshot.

    Returns
    -------
    str
        Relative location of the cached snapshot.
    """
    require(
        isinstance(digest, str) and re.fullmatch('[0-9a-f]{64}', digest),
        'bad package hash',
    )
    return '.model/packages/' + digest


def read_lock(
    root: Path,
) -> dict[str, Any]:
    """
    Load the project's dependency lock.

    Parameters
    ----------
    root : Path
        Project or package directory.

    Returns
    -------
    dict
        Parsed lock data.
    """
    path = safe(root, 'model.lock')
    require(path.is_file(), 'missing model.lock, run model lock')
    doc = json.loads(path.read_bytes())
    require(
        isinstance(doc, dict)
        and doc.get('format') == FORMAT
        and isinstance(doc.get('packages'), dict),
        'invalid model.lock',
    )
    for name, item in doc['packages'].items():
        require(
            re.fullmatch(NAME, name)
            and isinstance(item, dict)
            and isinstance(item.get('commit'), str)
            and (not item['commit'] or COMMIT.fullmatch(item['commit'])),
            'invalid lock record',
        )
        folder(item.get('sha256'))
    return doc


# !SECTION


# SECTION: CLASSES


class Project:
    """Resolve imports against the packages installed for a project."""

    def __init__(
        self: Self,
        root: Path,
        main: Package,
        packages: dict[str, Package],
    ) -> None:
        """
        Index the main package and resolved dependencies by location.

        Parameters
        ----------
        root : Path
            Project or package directory.
        main : Package
            Entry package of the project.
        packages : dict
            Dependencies available to the project.
        """
        self.root = root
        self.main = main
        self.packages = packages
        self.paths = {
            n: (root if n == main.name else safe(root, folder(p.digest))) / FILES[1]
            for n, p in packages.items()
        }
        names: dict[str, str] = {}
        seen = set()

        def visit(
            name: str,
            stack: list[str],
        ) -> None:
            """
            Traverse dependencies while checking for cycles.

            Parameters
            ----------
            name : str
                Identifier to look up or declare.
            stack : sequence
                Active dependency path used to detect cycles.
            """
            require(
                name not in stack,
                'dependency cycle: ' + ' -> '.join(stack + [name]),
            )
            if name in seen:
                return
            p = packages[name]
            require(
                p.namespace not in names,
                f'duplicate namespace {p.namespace} in {names.get(p.namespace)} and {name}',
            )
            names[p.namespace] = name
            for child, dep in sorted(p.deps.items()):
                require(
                    child in packages
                    and matches(packages[child].version, dep['version']),
                    f'unsatisfied dependency {child}',
                )
                require(
                    bool(packages[child].commit) == ('git' in dep),
                    'dependency source mismatch',
                )
                visit(child, stack + [name])
            seen.add(name)

        visit(main.name, [])
        require(seen == set(packages), 'unreachable packages in lock')

    def lock(self: Self) -> dict[str, Any]:
        """
        Build the lock record for this dependency graph.

        Returns
        -------
        dict
            Dependency metadata and standard library hashes.
        """
        standard = {}
        if any(p.uses_std for p in self.packages.values()):
            standard = {
                p.stem: hashlib.sha256(p.read_bytes()).hexdigest()
                for p in Path(__file__).with_name('stdlib').glob('*.model')
            }
        return dict(
            standard=standard,
            format=FORMAT,
            root=self.main.name,
            packages={n: p.record() for n, p in self.packages.items()},
        )

    def files(self: Self) -> Iterator[tuple[str, bytes]]:
        """
        Yield the lock first, followed by the package files.

        Yields
        ------
        tuple
            Archive member path and byte contents.
        """
        yield 'model.lock', encoded(self.lock())
        for n, p in sorted(self.packages.items()):
            prefix = '' if n == self.main.name else folder(p.digest) + '/'
            yield prefix + FILES[0], p.manifest
            yield prefix + FILES[1], p.source

    def resolve(
        self: Self,
        file: Path,
        name: str,
    ) -> Path:
        """
        Resolve a package import relative to the importing file.

        Parameters
        ----------
        file : Path
            Source file to inspect.
        name : str
            Imported package name.

        Returns
        -------
        Path
            Path to the imported ontology.
        """
        parent = next((n for n, p in self.paths.items() if p == file), None)
        require(
            parent and name in self.packages[parent].deps,
            f'undeclared package {name}',
        )
        return self.paths[name]

    def store(
        self: Self,
        root: Path,
    ) -> None:
        """
        Store immutable dependency files in the project directory.

        Parameters
        ----------
        root : Path
            Project or package directory.
        """
        files = self.files()
        lock = next(files)  # Publish the lock only after every file is written.
        for name, data in files:
            write(root, name, data)
        write(root, *lock)

    def check(self: Self) -> Program:
        """
        Validate the installed program from its entry source.

        Returns
        -------
        Program
            Linked program after proof replay.

        Raises
        ------
        ValueError
            If the linked source fails validation or proof replay.
        """
        from .validation import checked

        return checked(self.main.source.decode(), self.paths[self.main.name])


# !SECTION


# SECTION: FUNCTIONS (2 of 2)


def installed(
    root: Path,
    restore: Resolver | None = None,
) -> Project:
    """
    Load and verify installed dependencies against the lock.

    Parameters
    ----------
    root : Path
        Project or package directory.
    restore : Resolver, optional
        Source of missing package contents, if available.

    Returns
    -------
    Project
        Verified project with local dependency paths.

    Raises
    ------
    ValueError
        If a locked package is absent or fails verification.
    """
    doc = read_lock(root)
    main = local(root)
    records = doc['packages']
    require(
        doc.get('root') == main.name and records.get(main.name) == main.record(),
        'project changed, run model lock',
    )
    packages = {main.name: main}

    # Preserve depth-first manifest order when restoring shared dependencies.
    pending = [(main, name) for name in reversed(main.deps)]
    while pending:
        parent, name = pending.pop()
        dep = parent.deps[name]
        if name in packages:
            continue
        require(name in records, 'missing lock record ' + name)
        record = records[name]
        path = safe(root, folder(record['sha256']))
        pkg: Package | None
        if path.exists():
            pkg = local(path, record['commit'])
            if restore and 'path' in dep:
                pkg.location = Path(origin(parent, dep)[1])
        else:
            if restore is None:
                raise ValueError(f'missing package {name}, run model sync')
            pkg = next(
                restore.candidates(origin(parent, dep), record['commit']),
                None,
            )
        if pkg is None or pkg.name != name or pkg.record() != record:
            raise ValueError(f'integrity mismatch for {name}')
        packages[name] = pkg
        pending.extend((pkg, child) for child in reversed(pkg.deps))

    project = Project(root, main, packages)
    require(doc == project.lock(), 'invalid project lock')
    return project


def sync(
    root: Path,
    update: bool = False,
    offline: bool = False,
) -> Project:
    """
    Resolve and install dependencies under the requested update policy.

    Parameters
    ----------
    root : Path
        Project or package directory.
    update : bool, optional
        Whether dependency choices may be refreshed.
    offline : bool, optional
        Whether resolution is restricted to local sources.

    Returns
    -------
    Project
        Project ready for offline imports.
    """
    with tempfile.TemporaryDirectory() as d:
        temp = Path(d)
        resolver = Resolver(temp, offline)
        if update:
            main = local(root)
            project = Project(root, main, resolver.solve(main))
        else:
            project = installed(root, resolver)
        staging = temp / 'test'
        project.store(staging)
        installed(staging).check()
        files = project.files()
        lock = next(files)
        for name, data in files:
            if name.startswith('.model/'):
                dest = safe(root, name)
                if dest.exists():
                    require(dest.read_bytes() == data, 'modified cache file ' + name)
                else:
                    write(root, name, data)
        if update:
            write(root, *lock)
    return installed(root)


def build(
    project: Project,
) -> None:
    """
    Build a distribution archive for the checked project.

    Parameters
    ----------
    project : Project
        Checked project and its resolved dependencies.
    """
    import io

    project.check()
    stream = io.BytesIO()
    with zipfile.ZipFile(stream, 'w') as archive:
        for key, data in sorted(project.files()):
            info = zipfile.ZipInfo(key, (1980, 1, 1, 0, 0, 0))
            info.create_system = 3
            info.external_attr = 0o100644 << 16
            archive.writestr(info, data)
    name = f'dist/{project.main.name}-{project.main.version}.modelpkg'
    blob = stream.getvalue()
    require(len(blob) <= _ARCHIVE_LIMIT, 'archive exceeds 32 MiB')
    write(project.root, name, blob)
    print(name, hashlib.sha256(blob).hexdigest())


def install(
    archive: Path,
    target: Path,
    expected: str | None,
) -> None:
    """
    Validate and unpack a package archive into its destination.

    Parameters
    ----------
    archive : Path
        Package archive to install.
    target : Path
        Installation directory.
    expected : str or None
        Optional SHA-256 digest of the archive.
    """
    require(
        not target.exists() and not target.is_symlink(),
        'install target already exists',
    )
    require(archive.stat().st_size <= _ARCHIVE_LIMIT, 'archive exceeds 32 MiB')
    if expected:
        require(
            hashlib.sha256(archive.read_bytes()).hexdigest() == expected,
            'archive digest mismatch',
        )
    target.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=target.parent) as temp:
        root = Path(temp) / 'project'
        with zipfile.ZipFile(archive) as z:
            seen = set()
            require(
                sum(i.file_size for i in z.infolist()) <= _ARCHIVE_LIMIT,
                'expanded package exceeds 32 MiB',
            )
            for i in z.infolist():
                key = i.filename
                require(
                    key not in seen
                    and re.fullmatch(
                        r'model[.]lock|(?:[.]model/packages/[0-9a-f]{64}/)?(?:model[.]toml|src/main[.]model)',
                        key,
                    ),
                    'unexpected archive entry ' + key,
                )
                require(
                    i.compress_type == zipfile.ZIP_STORED and not i.flag_bits & 1,
                    'unsupported archive encoding',
                )
                seen.add(key)
                write(root, key, z.read(i))
        project = installed(root)
        require(seen == {k for k, _ in project.files()}, 'unexpected package contents')
        project.check()
        root.rename(target)
    print('Installed', target)


def docs(
    project: Project,
) -> None:
    """
    Generate ontology documentation for the project.

    Parameters
    ----------
    project : Project
        Checked project and its resolved dependencies.

    Raises
    ------
    ValueError
        If the project lacks ontology declarations.
    """
    from .syntax import Facts, compact

    _, facts, rules, goals = project.check()
    if not isinstance(facts, Facts):
        raise ValueError('package documentation requires native ontology declarations')
    schema = facts.schema
    lines = [f'# {project.main.name} {project.main.version}', '', '## Packages', '']
    for name, package in sorted(project.packages.items()):
        deps = ', '.join(sorted(package.deps)) or 'none'
        lines.append(
            f'- `{name}` {package.version} · namespace `{package.namespace}` · dependencies {deps}',
        )
    sections = {
        'Classes': sorted(facts.declared),
        'Properties': [
            f'{name} : {sig.domain} → {sig.range}'
            for name, sig in sorted(facts.signatures.items())
        ],
        'Facts': list(map(compact, sorted(facts))),
        'Individuals': sorted(schema['individuals']),
        'Tentative memberships': [
            f'{mode} {x} is_a {y}'
            for mode, x, y in schema.get('uncertain', {}).values()
        ],
        'Alignments': [f'{x} ≡ {y}' for _, x, y in schema.get('equivalent', [])],
        'Rules': list(map(str, rules)),
        'Named formulas': [
            f'{kind} {name}' for kind, name, _ in schema.get('formulas', [])
        ],
        'Mathematical definitions': sorted(schema.get('mathematics', {})),
        'Requests': [
            f'prove {compact(goal[1])}'
            if goal[0] == 'prove'
            else f'{goal[0]} {goal[1]}'
            for goal in goals
        ],
    }
    for section, rows in sections.items():
        if rows:
            lines.extend(('', f'## {section}', ''))
            lines.extend(f'- `{row}`' for row in rows)
    write(project.root, 'dist/ontology.md', ('\n'.join(lines) + '\n').encode())
    print('dist/ontology.md')


def command(
    argv: list[str],
) -> int:
    """
    Run the packages command.

    Parameters
    ----------
    argv : list[str]
        Command-line arguments following the command name.

    Returns
    -------
    int
        Process exit status, with zero indicating success.
    """
    action = argv[0]
    cli = argparse.ArgumentParser(prog='model ' + action)
    if action == 'install':
        cli.add_argument('archive', type=Path)
        cli.add_argument('--target', type=Path, required=True)
        cli.add_argument('--sha256')
    else:
        cli.add_argument('directory', nargs='?', type=Path, default=Path.cwd())
    if action == 'init':
        cli.add_argument('--name')
    if action in ('sync', 'lock'):
        cli.add_argument('--offline', action='store_true')
    if action == 'sync':
        cli.add_argument('--frozen', action='store_true')
    a = cli.parse_args(argv[1:])
    try:
        if action == 'install':
            install(a.archive, a.target, a.sha256)
            return 0
        root = a.directory.resolve()
        if action == 'init':
            name = a.name or root.name.lower()
            require(
                re.fullmatch(NAME, name),
                'use a lowercase package name starting with a letter',
            )
            require(
                not any(safe(root, k).exists() for k in (*FILES, 'model.lock')),
                'project files already exist',
            )
            label = ''.join(x.capitalize() for x in re.split('[-_]', name))
            manifest = (
                f'[package]\nname = "{name}"\nversion = "0.1.0"\n\n[dependencies]\n'
            )
            write(root, FILES[0], manifest.encode())
            write(
                root,
                FILES[1],
                f'ontology: {label}\nversion: 1\nclasses:\n  - Example\n'.encode(),
            )
            print('Created', root)
        elif action in ('lock', 'sync'):
            update = action == 'lock' or (
                not a.frozen and not (root / 'model.lock').exists()
            )
            project = sync(root, update, a.offline)
            print('Verified', len(project.packages), 'package(s)')
        else:
            project = installed(root)
            if action == 'build':
                build(project)
            elif action == 'docs':
                docs(project)
            elif action == 'tree':
                for n, p in sorted(project.packages.items()):
                    print(n, p.version, '->', ', '.join(sorted(p.deps)) or '(leaf)')
            else:
                from .cli import run

                return int(
                    not run(
                        project.main.source.decode(),
                        project.paths[project.main.name],
                    ),
                )
        return 0
    except (OSError, ValueError, zipfile.BadZipFile, RecursionError) as exc:
        print('model ' + action + ': ' + str(exc), file=sys.stderr)
        return 2


# !SECTION
