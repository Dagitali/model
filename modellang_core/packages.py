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
from .resolver import FILES, NAME, Package, Resolver, local, matches, origin

# SECTION: CONSTANTS


COMMANDS = ('init', 'lock', 'sync', 'tree', 'test', 'build', 'install', 'docs')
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
            and (
                not item['commit']
                or re.fullmatch('[a-f0-9]{40}|[a-f0-9]{64}', item['commit'])
            ),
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
        names = {}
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
        Enumerate archive paths and their byte contents.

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
        for name, data in self.files():
            if name != 'model.lock':
                write(root, name, data)
        write(root, 'model.lock', encoded(self.lock()))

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
    restore : object, optional
        Source of missing package contents, if available.

    Returns
    -------
    Project
        Verified project with local dependency paths.
    """
    doc = read_lock(root)
    main = local(root)
    records = doc['packages']
    require(
        doc.get('root') == main.name and records.get(main.name) == main.record(),
        'project changed, run model lock',
    )
    packages = {main.name: main}

    def visit(
        parent: Package,
    ) -> None:
        """
        Visit the dependencies declared by a parent package.

        Parameters
        ----------
        parent : Package
            Package declaring the dependency.
        """
        for name, dep in parent.deps.items():
            if name in packages:
                continue
            require(name in records, 'missing lock record ' + name)
            record = records[name]
            path = safe(root, folder(record['sha256']))
            if path.exists():
                pkg = local(path, record['commit'])
                if restore and 'path' in dep:
                    pkg.location = Path(origin(parent, dep)[1])
            else:
                require(restore, 'missing package ' + name + ', run model sync')
                pkg = next(
                    restore.candidates(origin(parent, dep), record['commit']),
                    None,
                )
            require(
                pkg and pkg.name == name and pkg.record() == record,
                'integrity mismatch for ' + name,
            )
            packages[name] = pkg
            visit(pkg)

    visit(main)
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
        for name, data in project.files():
            if name.startswith('.model/'):
                dest = safe(root, name)
                if dest.exists():
                    require(dest.read_bytes() == data, 'modified cache file ' + name)
                else:
                    write(root, name, data)
        if update:
            write(root, 'model.lock', encoded(project.lock()))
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
    require(len(blob) <= 32 * 1024 * 1024, 'archive exceeds 32 MiB')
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
    expected : object
        Value required by the caller.
    """
    require(
        not target.exists() and not target.is_symlink(),
        'install target already exists',
    )
    require(archive.stat().st_size <= 32 * 1024 * 1024, 'archive exceeds 32 MiB')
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
                sum(i.file_size for i in z.infolist()) <= 32 * 1024 * 1024,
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
    """
    from .syntax import compact

    _, facts, rules, goals = project.check()
    lines = [f'# {project.main.name} {project.main.version}', '', '## Packages', '']
    for n, p in sorted(project.packages.items()):
        lines.append(
            f'- `{n}` {p.version} · namespace `{p.namespace}` · dependencies '
            + (', '.join(sorted(p.deps)) or 'none'),
        )
    for section, rows in [
        ('Classes', sorted(facts.declared)),
        (
            'Properties',
            [
                f'{n} : {s.domain} → {s.range}'
                for n, s in sorted(facts.signatures.items())
            ],
        ),
        ('Facts', [compact(a) for a in sorted(facts)]),
        ('Individuals', sorted(facts.schema['individuals'])),
        (
            'Tentative memberships',
            [
                f'{mode} {x} is_a {y}'
                for mode, x, y in facts.schema.get('uncertain', {}).values()
            ],
        ),
        (
            'Alignments',
            [f'{x} ≡ {y}' for _, x, y in facts.schema.get('equivalent', [])],
        ),
        ('Rules', [str(r) for r in rules]),
        (
            'Named formulas',
            [f'{kind} {name}' for kind, name, _ in facts.schema.get('formulas', [])],
        ),
        ('Mathematical definitions', sorted(facts.schema.get('mathematics', {}))),
        (
            'Requests',
            [
                f'{kind} {compact(arg) if kind == 'prove' else arg}'
                for kind, arg in goals
            ],
        ),
    ]:
        if rows:
            lines.extend(['', '## ' + section, '', *['- `' + r + '`' for r in rows]])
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
