"""
:mod:`tools.release_policy` module.

Validate MODEL release records and select an immutable GitFlow delivery.
"""

import argparse
import os
import re
import subprocess
from datetime import date
from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING or __package__:
    from .check_roadmap import validate
else:
    from check_roadmap import validate

# SECTION: CONSTANTS


NUMBER = r'(?:0|[1-9][0-9]*)'
STABLE = rf'{NUMBER}\.{NUMBER}\.{NUMBER}'
VERSION = rf'{STABLE}(?:-rc\.[1-9][0-9]*)?'


# !SECTION


# SECTION: FUNCTIONS


def read_version(
    root: Path,
) -> str:
    """
    Read the static version and normalize release candidates.

    Parameters
    ----------
    root : Path
        Repository root.

    Returns
    -------
    str
        Version used in public release notes.

    Raises
    ------
    ValueError
        If the project version is missing.
    """
    text = (root / 'pyproject.toml').read_text(encoding='utf8')
    m = re.search(r'^version = "([^"]+)"$', text, re.M)
    if not m:
        raise ValueError('Missing package version')
    return re.sub(r'rc([0-9]+)$', r'-rc.\1', m[1])


def records(
    root: Path,
    branch: str = '',
    release_version: str | None = None,
) -> str:
    """
    Validate release notes, dates, roadmap and branch identity.

    Parameters
    ----------
    root : Path
        Repository root.
    branch : str, optional
        Source branch for GitFlow version matching.
    release_version : str, optional
        Additional stable or candidate version to require in the changelog.

    Returns
    -------
    str
        Validated public version.

    Raises
    ------
    ValueError
        If records disagree or a release branch is invalid.
    """
    current = read_version(root)
    validate((root / 'ROADMAP.md').read_text(encoding='utf8'), current)
    seen = set()
    for line in (root / 'CHANGELOG.md').read_text(encoding='utf8').splitlines():
        if not line.startswith('## [') or line == '## [Unreleased]':
            continue
        match = re.fullmatch(rf'## \[v?({VERSION})\] - (\d{{4}}-\d{{2}}-\d{{2}})', line)
        if not match or match[1] in seen:
            raise ValueError(f'Invalid or duplicate release heading {line}')
        date.fromisoformat(match[2])
        version = match[1]
        record = root / 'docs' / 'releases' / f'v{version}.md'
        if (
            not record.resolve().is_relative_to(root.resolve())
            or not record.is_file()
            or f'# MODEL v{version}'
            not in record.read_text(encoding='utf8').splitlines()
        ):
            raise ValueError(f'Missing or invalid {record}')
        seen.add(version)
    if current not in seen:
        raise ValueError(f'Missing dated section for {current}')
    if release_version is not None and release_version.removeprefix('v') not in seen:
        raise ValueError(f'Missing dated section for {release_version}')
    if branch.startswith(('release/', 'hotfix/')):
        candidate = branch.split('/', 1)[1]
        if branch.startswith('release/'):
            candidate = candidate.removeprefix('prepare-')
        if candidate.removeprefix('v') != current or not re.fullmatch(STABLE, current):
            raise ValueError(
                'Release or hotfix branch must match the stable project version',
            )
    return current


def git(
    *args: str,
) -> str:
    """
    Read a Git command result from the current checkout.

    Parameters
    ----------
    *args : str
        Git subcommand and arguments.

    Returns
    -------
    str
        Standard output without surrounding whitespace.

    Raises
    ------
    subprocess.CalledProcessError
        If Git exits unsuccessfully.
    """
    return subprocess.check_output(['git', *args], text=True).strip()


def select(
    ref: str,
    sha: str,
    requested: str = '',
    *,
    event: str = 'push',
) -> tuple[str, str]:
    """
    Resolve the permitted delivery route for a GitHub event.

    Parameters
    ----------
    ref : str
        Fully qualified event reference.
    sha : str
        Checked out event commit.
    requested : str, optional
        Annotated tag requested by a manual dispatch.
    event : str, optional
        GitHub event name, either push or workflow_dispatch.

    Returns
    -------
    tuple
        Delivery mode and tag, empty when no tag is needed.

    Raises
    ------
    ValueError
        If the route, tag or commit is invalid.
    subprocess.CalledProcessError
        If Git cannot verify release ancestry.
    """
    if event == 'workflow_dispatch':
        if ref != 'refs/heads/main' or not requested:
            raise ValueError(
                'Manual delivery requires main and an explicit release tag',
            )
        tag = requested
    elif event != 'push':
        raise ValueError('Unsupported delivery event')
    elif requested:
        raise ValueError('Push events cannot supply a manual release tag')
    elif ref == 'refs/heads/develop':
        return 'develop', ''
    elif ref == 'refs/heads/main':
        tags = [
            t
            for t in git('tag', '--points-at', sha).splitlines()
            if re.fullmatch('v' + STABLE, t)
            and git('cat-file', '-t', 'refs/tags/' + t) == 'tag'
        ]
        if not tags:
            return 'skip', ''
        if len(tags) != 1:
            raise ValueError('Expected one annotated stable tag')
        tag = tags[0]
    elif ref.startswith('refs/tags/'):
        tag = ref.removeprefix('refs/tags/')
    else:
        raise ValueError('Use develop for development builds or main for a release')
    if not re.fullmatch('v' + STABLE, tag):
        raise ValueError('Expected vMAJOR.MINOR.PATCH')
    target = 'refs/tags/' + tag
    if (
        git('cat-file', '-t', target) != 'tag'
        or git('rev-parse', target + '^{commit}') != sha
    ):
        raise ValueError('Tag must be annotated and point at the triggering commit')
    subprocess.run(
        ['git', 'merge-base', '--is-ancestor', sha, 'refs/remotes/origin/main'],
        check=True,
    )
    return 'release', tag


def development_version(
    version: str,
    run: str,
    attempt: str,
) -> str:
    """
    Compute an isolated development version for a workflow run.

    Parameters
    ----------
    version : str
        Current public version.
    run : str
        Positive workflow run identifier.
    attempt : str
        Attempt number from one through 9999.

    Returns
    -------
    str
        Development version for the upcoming release.

    Raises
    ------
    ValueError
        If a version or workflow identifier is invalid.
    """
    if (
        not re.fullmatch(VERSION, version)
        or not re.fullmatch(r'[1-9]\d*', run)
        or not re.fullmatch(r'[1-9]\d{0,3}', attempt)
    ):
        raise ValueError('Invalid version or workflow run identity')
    major, minor, patch = map(int, version.split('-')[0].split('.'))
    # An RC already names the next target. After a stable release advance the patch.
    if '-rc.' not in version:
        patch += 1
    return f'{major}.{minor}.{patch}.dev{run}{int(attempt):04d}'


def prepare(
    root: Path,
    version: str,
    new: str,
) -> None:
    """
    Update version literals in a disposable delivery checkout.

    Parameters
    ----------
    root : Path
        Repository root.
    version : str
        Current public version.
    new : str
        Version for the development build.

    Raises
    ------
    ValueError
        If a required version literal cannot be found.
    """
    py = version.replace('-rc.', 'rc')
    for name, before, after in [
        ('pyproject.toml', f'version = "{py}"', f'version = "{new}"'),
        ('modellang_core/cli.py', 'MODEL ' + version, 'MODEL ' + new),
        ('modellang_core/server.py', f"'version': '{version}'", f"'version': '{new}'"),
    ]:
        path = root / name
        text = path.read_text(encoding='utf8')
        if before not in text:
            raise ValueError('Unexpected version in ' + name)
        path.write_text(text.replace(before, after), encoding='utf8')


def main() -> None:
    """
    Validate records or route the current delivery event.

    Raises
    ------
    ValueError
        If validation fails or event metadata disagrees with Git.
    """
    parser = argparse.ArgumentParser(
        description=(
            'Validate MODEL release records and select an immutable GitFlow delivery.'
        ),
    )
    parser.add_argument('mode', choices=['records', 'delivery', 'prepare'])
    parser.add_argument('--branch', default='')
    parser.add_argument('--release-version', help='Require a dated changelog section')
    args = parser.parse_args()
    if args.release_version is not None and args.mode != 'records':
        parser.error('--release-version requires records mode')
    root = Path.cwd()
    if args.mode == 'records':
        try:
            version = records(root, args.branch, args.release_version)
        except ValueError as error:
            parser.error(str(error))
        print('Validated release records for', args.release_version or version)
        return
    version = records(root, args.branch)
    env = os.environ
    if args.mode == 'prepare':
        new = development_version(
            version,
            env['GITHUB_RUN_ID'],
            env['GITHUB_RUN_ATTEMPT'],
        )
        prepare(root, version, new)
        if output := env.get('GITHUB_OUTPUT'):
            with open(output, 'a', encoding='utf8') as out:
                print(f'version={new}', file=out)
        print('Development build', new)
        return
    ref = env['GITHUB_REF']
    sha = env['GITHUB_SHA']
    if git('rev-parse', 'HEAD') != sha:
        raise ValueError('Checkout differs from event SHA')
    mode, tag = select(
        ref,
        sha,
        env.get('REQUESTED_TAG', ''),
        event=env['GITHUB_EVENT_NAME'],
    )
    if tag and tag != 'v' + version:
        raise ValueError('Release tag and project version disagree')
    if mode == 'develop':
        version = development_version(
            version,
            env['GITHUB_RUN_ID'],
            env['GITHUB_RUN_ATTEMPT'],
        )
    with open(env['GITHUB_OUTPUT'], 'a', encoding='utf8') as out:
        print(f'mode={mode}\ntag={tag}\nversion={version}', file=out)


# !SECTION


# SECTION: MAIN ENTRY POINT


if __name__ == '__main__':
    main()


# !SECTION
