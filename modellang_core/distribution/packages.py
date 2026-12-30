"""
:mod:`modellang_core.distribution.packages` module.

Project commands and immutable, project-local package installations.
"""

from __future__ import annotations

import argparse
import hashlib
import io
import re
import sys
import tempfile
import zipfile
from collections.abc import Iterator
from pathlib import Path
from typing import TYPE_CHECKING, Any, Self

from ..kernel import require
from ..logic.horn import Program
from ..ontology import STD
from .resolver import COMMIT as COMMIT
from .resolver import FILES, NAME, Package, Resolver, local, matches, origin
from .storage import FORMAT as FORMAT
from .storage import encoded as encoded
from .storage import folder as folder
from .storage import read_lock as read_lock
from .storage import safe as safe
from .storage import write as write

if TYPE_CHECKING:
    from ..syntax import Facts

# SECTION: CPROTECTED ONSTANTS


_ARCHIVE_LIMIT = 32 * 1024 * 1024


# !SECTION


# SECTION: CONSTANTS


COMMANDS = ('init', 'lock', 'sync', 'tree', 'test', 'build', 'install', 'docs')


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
        from ..validation import checked

        return checked(self.main.source.decode(), self.paths[self.main.name])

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
                for p in STD.glob('*.model')
            }
        return dict(
            standard=standard,
            format=FORMAT,
            root=self.main.name,
            packages={n: p.record() for n, p in self.packages.items()},
        )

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


# !SECTION


# SECTION: FUNCTIONS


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
        Optional SHA-256 digest as 64 hexadecimal digits.
    """
    require(
        not target.exists() and not target.is_symlink(),
        'install target already exists',
    )
    if expected is not None:
        require(
            re.fullmatch(r'[0-9a-fA-F]{64}', expected),
            'expected 64 hexadecimal digits for --sha256',
        )
    # Unpack exactly the bytes checked, even if the archive path changes.
    with archive.open('rb') as stream:
        blob = stream.read(_ARCHIVE_LIMIT + 1)
    require(len(blob) <= _ARCHIVE_LIMIT, 'archive exceeds 32 MiB')
    if expected is not None:
        require(
            hashlib.sha256(blob).hexdigest() == expected.lower(),
            'archive digest mismatch',
        )
    target.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=target.parent) as temp:
        root = Path(temp) / 'project'
        with zipfile.ZipFile(io.BytesIO(blob)) as z:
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


# !SECTION


# SECTION: FUNCTIONS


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


# !SECTION


# SECTION: PROTECTED FUNCTIONS


def _domain_requests(
    facts: Facts,
) -> Iterator[str]:
    """
    List entry requests that are handled outside the Horn command list.

    Parameters
    ----------
    facts : Facts
        Linked facts with the entry module and scoped declarations.

    Yields
    ------
    str
        A request label or expression without its result or evidence.
    """
    entry = facts.module
    schema = facts.schema
    scope = entry.namespace
    if evaluations := entry.graph_blocks.get('evaluate'):
        for label, _, _ in evaluations.mapping():
            yield f'evaluate {label}'
    for claim in sorted(
        entry.probability_proofs + entry.fuzzy_proofs,
        key=lambda row: row.line,
    ):
        yield f'prove {claim.text}'
    probability = schema.get('probability', {}).get(scope, {})
    for name, model in probability.get('bayesian', {}).items():
        yield f'infer {name} / {model['hypothesis']}'
    scoped = schema.get('scope_data', {}).get(scope, {})
    for name, context in scoped.get('contexts', {}).items():
        for goal in context['goals']:
            yield f'prove {name} / {goal}'
    for goal in schema.get('temporal_goals', []):
        yield f'temporal {goal}'
    frame = schema.get('modal', {}).get(scope, {})
    for world, goal in frame.get('goals', []):
        yield f'prove {world} / {goal}'
    for law in frame.get('laws', []):
        yield f'law {law}'
    for name, scenario in frame.get('scenarios', {}).items():
        for goal in scenario['infer']:
            yield f'scenario {name} / {goal}'
    for proof in schema.get('induction', {}).get(scope, {}).get('proofs', []):
        yield f'induction {proof['name']}'


# !SECTION


# SECTION: FUNCTIONS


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
    from ..syntax import Facts, compact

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
    requests = []
    for goal in goals:
        if goal[0] == 'select':
            columns, conditions = goal[1]
            projection = ', '.join(columns)
            where = ' ∧ '.join(map(compact, conditions))
            label = getattr(goal[1], 'label', '')
            prefix = f'{label}: ' if label else ''
            requests.append(f'{prefix}select {projection} where {where}')
        elif goal[0] == 'prove':
            requests.append(f'prove {compact(goal[1])}')
        else:
            requests.append(f'{goal[0]} {goal[1]}')
    requests.extend(_domain_requests(facts))
    sections = {
        'Classes': sorted(facts.declared),
        'Properties': [
            f'{name} : {sig.domain} → {sig.range}'
            for name, sig in sorted(facts.signatures.items())
        ],
        'Facts': list(map(compact, sorted(facts))),
        'Individuals': sorted(schema['individuals']),
        'Predicates': [
            f'{name}({', '.join(types)})'
            for name, types in sorted(schema.get('predicate_types', {}).items())
        ],
        'Propositions': schema.get('propositions', []),
        'Tentative Memberships': [
            f'{label}: {mode} {x} is_a {y}'
            for label, (mode, x, y) in schema.get('uncertain', {}).items()
        ],
        'Alignments': [f'{x} ≡ {y}' for _, x, y in schema.get('equivalent', [])],
        'Rules': list(map(str, rules)),
        'Named Formulas': [
            f'{kind} {name}' for kind, name, _ in schema.get('formulas', [])
        ],
        'Mathematical Definitions': sorted(schema.get('mathematics', {})),
        'Requests': requests,
    }
    for section, rows in sections.items():
        if rows:
            lines.extend(('', f'## {section}', ''))
            lines.extend(f'- `{row}`' for row in rows)
    write(project.root, 'dist/ontology.md', ('\n'.join(lines) + '\n').encode())
    print('dist/ontology.md')


# !SECTION


# SECTION: CLI DISPATCH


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
        cli.add_argument(
            '--sha256',
            metavar='HEX',
            help='require the archive SHA-256 digest to match 64 hexadecimal digits',
        )
    else:
        cli.add_argument('directory', nargs='?', type=Path, default=Path.cwd())
    if action == 'init':
        cli.add_argument(
            '--name',
            help='package name (defaults to the directory name in lowercase)',
        )
    if action in ('sync', 'lock'):
        cli.add_argument(
            '--offline',
            action='store_true',
            help='do not fetch dependencies from HTTPS Git repositories',
        )
    if action == 'sync':
        cli.add_argument(
            '--frozen',
            action='store_true',
            help='require an existing lock without changing it',
        )
    a = cli.parse_args(argv[1:])
    try:
        if action == 'install':
            install(a.archive, a.target, a.sha256)
            return 0
        root = a.directory.resolve()
        if action == 'init':
            name = root.name.lower() if a.name is None else a.name
            require(
                re.fullmatch(NAME, name),
                'use a lowercase package name starting with a letter',
            )
            require(
                not any(safe(root, k).exists() for k in (*FILES, 'model.lock')),
                'project files already exist',
            )
            source_dir = safe(root, 'src')
            require(
                not source_dir.exists() or source_dir.is_dir(),
                'src must be a directory',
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
                from ..execution import run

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
