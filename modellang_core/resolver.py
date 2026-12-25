"""
:mod:`modellang_core.resolver` module.

Stable release constraints and backtracking resolution of immutable source
snapshots.
"""

from __future__ import annotations

import hashlib
import os
import re
import subprocess
import tomllib
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Self
from urllib.parse import urlsplit

from .kernel import require

# SECTION: CONSTANTS


NAME = r'[a-z][a-z0-9_-]{0,62}'
VERSION = r'(?:0|[1-9][0-9]*)[.](?:0|[1-9][0-9]*)[.](?:0|[1-9][0-9]*)'
FILES = ('model.toml', 'src/main.model')


# !SECTION


# SECTION: FUNCTIONS (1 of 2)


def version(
    s: str,
) -> tuple[int, int, int]:
    """
    Parse the numeric components of a package version.

    Parameters
    ----------
    s : str
        Source text to interpret.

    Returns
    -------
    tuple
        Numeric version components.
    """
    require(
        isinstance(s, str) and re.fullmatch(VERSION, s),
        f'expected stable MAJOR.MINOR.PATCH, got {s!r}',
    )
    return tuple(map(int, s.split('.')))


def matches(
    v: str,
    spec: str,
) -> bool:
    """
    Check a candidate version against the supplied constraints.

    Parameters
    ----------
    v : object
        Version under consideration.
    spec : object
        Definition or constraint to apply.

    Returns
    -------
    bool
        Whether the version satisfies the constraints.
    """
    v = version(v)
    if spec == '*':
        return True
    ok = True
    for part in spec.split(','):
        m = re.fullmatch(r'(>=|<=|>|<|=|\^|~)?\s*(' + VERSION + ')', part.strip())
        require(m, f'invalid constraint {spec!r}')
        op, w = m[1] or '=', version(m[2])
        if op in ('^', '~'):
            i = 1 if op == '~' else next((i for i, x in enumerate(w) if x), 2)
            ok &= w <= v and v[: i + 1] == w[: i + 1]
        else:
            ok &= {'=': v == w, '<': v < w, '>': v > w, '>=': v >= w, '<=': v <= w}[op]
    return ok


# !SECTION


# SECTION: DATA CLASSES


@dataclass
class Package:
    """
    Describe an immutable package snapshot and its origin.

    Attributes
    ----------
    manifest : bytes
        Original package manifest bytes.
    source : bytes
        Original ontology source bytes.
    location : Path or None
        Directory containing the snapshot, when available locally.
    commit : str
        Git revision identifying a version-controlled snapshot.
    """

    manifest: bytes
    source: bytes
    location: Path | None = None
    commit: str = ''

    def __post_init__(self: Self) -> None:
        """Validate the package manifest and index its metadata."""
        from .modules import split

        data = tomllib.loads(self.manifest.decode())
        info = data.get('package')
        require(
            set(data) <= {'package', 'dependencies'}
            and isinstance(info, dict)
            and set(info) == {'name', 'version'},
            'expected [package] name and version',
        )
        self.name = info['name']
        require(
            isinstance(self.name, str) and re.fullmatch(NAME, self.name),
            'invalid package name',
        )
        self.version = info['version']
        version(self.version)
        self.deps = data.get('dependencies', {})
        require(isinstance(self.deps, dict), 'expected [dependencies]')
        for name, d in self.deps.items():
            require(
                re.fullmatch(NAME, name)
                and isinstance(d, dict)
                and set(d) in ({'version', 'path'}, {'version', 'git'})
                and all(isinstance(x, str) and x.strip() for x in d.values()),
                f'{name}: expected version and one path or git source',
            )
            matches('0.0.0', d['version'])
            if 'git' in d and '://' in d['git']:
                url = urlsplit(d['git'])
                require(
                    url.scheme == 'https'
                    and url.hostname
                    and url.username is None
                    and not url.query
                    and not url.fragment,
                    'use a credential-free HTTPS Git URL',
                )
            if self.commit:
                require(
                    'git' in d and d['git'].startswith('https://'),
                    'Git packages may depend only on HTTPS Git sources',
                )
        module, blocks = split(self.source.decode())
        self.namespace = module.namespace
        self.uses_std = False
        if 'imports' in blocks:
            for _, rel, node in blocks['imports'].mapping():
                self.uses_std |= rel.startswith('std.')
                node.check(
                    (rel.startswith('std.') and not rel.endswith('.model'))
                    or (rel.startswith('pkg.') and rel[4:] in self.deps),
                    'package imports must be declared pkg.NAME or std.NAME',
                )
        self.digest = hashlib.sha256(self.manifest + b'\0' + self.source).hexdigest()

    def record(self: Self) -> dict[str, Any]:
        """
        Summarize the package identity for the lock file.

        Returns
        -------
        dict
            Version, identity and origin metadata.
        """
        return dict(
            version=self.version,
            namespace=self.namespace,
            sha256=self.digest,
            commit=self.commit,
            dependencies=self.deps,
        )


# !SECTION


# SECTION: FUNCTIONS (2 of 2)


def local(
    folder: Path,
    commit: str = '',
) -> Package:
    """
    Read a package snapshot from a local directory.

    Parameters
    ----------
    folder : Path
        Directory containing a local package.
    commit : str, optional
        Revision identifying the package contents.

    Returns
    -------
    Package
        Snapshot with the original file contents.

    Raises
    ------
    OSError
        If the manifest or source file cannot be read.
    """
    paths = [folder / f for f in FILES]
    require(
        not (folder / 'src').is_symlink()
        and all(p.is_file() and not p.is_symlink() for p in paths),
        f'incomplete or linked package at {folder}',
    )
    return Package(*(p.read_bytes() for p in paths), folder, commit)


def git(
    repo: Path,
    *args: str,
) -> bytes:
    """
    Run Git in the selected repository and capture its output.

    Parameters
    ----------
    repo : Path
        Working directory for the Git command.
    *args : str
        Operands in the order supplied by the caller.

    Returns
    -------
    bytes
        Standard output from Git.

    Raises
    ------
    ValueError
        If Git times out or the command fails.
    """
    env = dict(os.environ, GIT_TERMINAL_PROMPT='0', GIT_ALLOW_PROTOCOL='https:file')
    try:
        proc = subprocess.run(
            ['git', '-C', str(repo), '-c', 'core.hooksPath=' + os.devnull, *args],
            env=env,
            capture_output=True,
            timeout=90,
        )
    except subprocess.TimeoutExpired:
        raise ValueError('Git request timed out') from None
    require(
        proc.returncode == 0,
        'Git failed: ' + proc.stderr.decode(errors='replace')[:400],
    )
    return proc.stdout


def origin(
    parent: Package,
    dep: dict[str, Any],
) -> tuple[str, str]:
    """
    Resolve a dependency to its source kind and location.

    Parameters
    ----------
    parent : Package
        Package declaring the dependency.
    dep : dict
        Dependency declaration from the manifest.

    Returns
    -------
    tuple
        Source kind and repository location.
    """
    if 'git' in dep and dep['git'].startswith('https://'):
        return ('git', dep['git'])
    kind = 'git' if 'git' in dep else 'path'
    return kind, str((parent.location / dep[kind]).resolve())


# !SECTION


# SECTION: CLASSES


class Resolver:
    """Search package snapshots for a compatible dependency graph."""

    def __init__(
        self: Self,
        tmp: Path,
        offline: bool = False,
    ) -> None:
        """
        Initialize the snapshot cache and network policy.

        Parameters
        ----------
        tmp : Path
            Temporary directory for resolver work.
        offline : bool, optional
            Whether resolution is restricted to local sources.
        """
        self.tmp = tmp
        self.offline = offline
        self.repos = {}
        self.errors = []

    def candidates(
        self: Self,
        source: tuple[str, str],
        pin: str | None = None,
    ) -> Iterator[Package]:
        """
        Enumerate snapshots compatible with the requested pin.

        Parameters
        ----------
        source : object
            Source kind and repository or directory location.
        pin : object, optional
            Locked revision or constraint to honor.

        Yields
        ------
        Package
            One available package snapshot.
        """
        kind, url = source
        if kind == 'path':
            yield local(Path(url))
            return
        if url.startswith('https://'):
            require(not self.offline, 'offline resolution needs a cached lock')
        else:
            require(Path(url).is_dir(), 'missing Git repository ' + url)
        if url not in self.repos:
            repo = self.tmp / str(len(self.repos))
            git(
                self.tmp,
                'clone',
                '--bare',
                '--no-local',
                '--quiet',
                '--',
                url,
                str(repo),
            )
            self.repos[url] = repo
        repo = self.repos[url]
        if pin:
            require(
                re.fullmatch(r'[a-f0-9]{40}|[a-f0-9]{64}', pin),
                'invalid Git commit',
            )
            refs = [(None, pin)]
        else:
            tags = git(repo, 'tag', '--list').decode().splitlines()
            refs = sorted(
                (
                    (version(t.removeprefix('v')), t)
                    for t in tags
                    if re.fullmatch('v?' + VERSION, t)
                ),
                reverse=True,
            )
        for v, ref in refs:
            commit = git(repo, 'rev-parse', ref + '^{commit}').decode().strip()
            try:
                p = Package(
                    *(git(repo, 'show', commit + ':' + f) for f in FILES),
                    commit=commit,
                )
                require(
                    v is None or version(p.version) == v,
                    'tag and manifest versions disagree',
                )
            except ValueError as exc:
                self.errors.append(f'{ref}: {exc}')
                continue
            yield p

    def solve(
        self: Self,
        root: Package,
    ) -> dict[str, Package]:
        """
        Resolve a consistent dependency set for the root package.

        Parameters
        ----------
        root : Package
            Project whose dependencies must be resolved.

        Returns
        -------
        dict
            Selected packages indexed by name.
        """

        def search(
            chosen: dict[str, Package],
            origins: dict[str, tuple[str, str]],
            edges: list[tuple[Package, str, dict[str, Any]]],
        ) -> dict[str, Package] | None:
            """
            Try compatible candidates and backtrack on dependency conflicts.

            Parameters
            ----------
            chosen : dict
                Candidate packages selected so far.
            origins : dict
                Known locations for each dependency.
            edges : object
                Relationships in the dependency or ordering graph.

            Returns
            -------
            dict or None
                Consistent selection, or None to trigger backtracking.
            """
            if not edges:
                return chosen
            parent, name, dep = edges[0]
            source = origin(parent, dep)
            candidates = [chosen[name]] if name in chosen else self.candidates(source)
            for p in candidates:
                if name in origins and source != origins[name]:
                    continue
                if name != p.name or not matches(p.version, dep['version']):
                    continue
                if name in chosen:
                    return search(chosen, origins, edges[1:])
                new = [(p, k, d) for k, d in sorted(p.deps.items())]
                try:
                    result = search(
                        chosen | {name: p},
                        origins | {name: source},
                        edges[1:] + new,
                    )
                except ValueError as exc:
                    self.errors.append(str(exc))
                    continue
                if result is not None:
                    return result
            self.errors.append(
                f'{parent.name} requires {name} {dep['version']} at {source[1]}',
            )
            return None

        result = search(
            {root.name: root},
            {root.name: ('path', str(root.location))},
            [(root, k, d) for k, d in sorted(root.deps.items())],
        )
        require(result, 'no compatible package set: ' + ' / '.join(self.errors[-6:]))
        return result


# !SECTION
