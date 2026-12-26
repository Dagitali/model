"""
:mod:`tools.release_policy` module.

Prepare MODEL manifests, validate records, and select a GitFlow delivery.
"""

import argparse
import os
import re
import subprocess
from datetime import date
from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING or __package__:
    from .check_roadmap import validate, visible_markdown
    from .prepare_release import prepare
    from .release_records import STABLE, VERSION, render_records
    from .release_version import (
        project_version,
        public_version,
        require_version,
        verify_manifests,
        verify_runtime,
    )
else:
    from check_roadmap import validate, visible_markdown
    from prepare_release import prepare
    from release_records import STABLE, VERSION, render_records
    from release_version import (
        project_version,
        public_version,
        require_version,
        verify_manifests,
        verify_runtime,
    )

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
    return public_version(project_version(root))


def records(
    root: Path,
    branch: str = '',
    release_version: str | None = None,
    *,
    tag: str = '',
) -> str:
    """
    Validate release notes, dates, roadmap, and branch identity.

    Parameters
    ----------
    root : Path
        Repository root.
    branch : str, optional
        Source branch for GitFlow version matching.
    release_version : str, optional
        Additional stable or candidate version to require in the changelog.
    tag : str, optional
        Exact Git release tag supplied by the caller.

    Returns
    -------
    str
        Validated public version.

    Raises
    ------
    ValueError
        If records disagree or a release branch is invalid.
    """
    version = project_version(root)
    current = public_version(version)
    if not re.fullmatch(VERSION, current):
        raise ValueError(f'pyproject.toml: invalid release version {version!r}')
    require_version('pyproject.toml', version, current.replace('-rc.', 'rc'))
    if tag:
        require_version('Git tag', tag, 'v' + current)
    verify_manifests(root, version)
    validate((root / 'ROADMAP.md').read_text(encoding='utf8'), current)
    seen = set()
    changelog = (root / 'CHANGELOG.md').read_text(encoding='utf8')
    for line in visible_markdown(changelog).splitlines():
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
    render_records(root, current, check=True)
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
                f'Branch {branch!r} must match stable pyproject.toml version {current}',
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
        If the route, tag, or commit is invalid.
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
    Derive a unique development build from the declared release target.

    Parameters
    ----------
    version : str
        Project version with an optional release candidate suffix.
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
    target = version.partition('-rc.')[0]
    return f'{target}.dev{run}{int(attempt):04d}'


def main() -> None:
    """
    Prepare manifests, validate records, or route the delivery event.

    Raises
    ------
    ValueError
        If validation fails or event metadata disagrees with Git.
    """
    parser = argparse.ArgumentParser(
        allow_abbrev=False,
        description=(
            'Prepare MODEL manifests, validate records, and select a GitFlow delivery.'
        ),
    )
    parser.add_argument(
        'mode',
        choices=['records', 'delivery', 'prepare', 'sync-records'],
    )
    parser.add_argument('--branch', default='')
    parser.add_argument('--tag', default='', help='Expected Git release tag')
    parser.add_argument('--runtime', action='store_true', help='Probe CLI and server')

    parser.add_argument(
        '--release-version',
        help='Stable or candidate version to check or prepare',
    )
    parser.add_argument(
        '--development',
        action='store_true',
        help='Use GitHub run identity in a disposable checkout',
    )
    parser.add_argument(
        '--write',
        action='store_true',
        help='Apply the manifest or release record diff',
    )
    args = parser.parse_args()
    if args.mode != 'records' and (args.runtime or args.tag):
        parser.error('--runtime and --tag require records mode')
    if args.mode == 'sync-records':
        if args.development or args.release_version is not None or args.branch:
            parser.error(
                'sync-records reads the project version and accepts only --write',
            )
        try:
            render_records(Path.cwd(), read_version(Path.cwd()), write=args.write)
        except (OSError, ValueError) as error:
            parser.error(str(error))
        return
    if args.mode != 'prepare' and (args.write or args.development):
        parser.error('--write and --development require prepare mode')
    if args.release_version is not None and (
        args.mode == 'delivery' or args.development
    ):
        parser.error(
            '--release-version requires records or non-development preparation',
        )
    root = Path.cwd()
    env = os.environ
    if args.mode == 'prepare':
        try:
            if args.development:
                current = read_version(root)
                base = re.sub(r'\.dev[0-9]+$', '', current)
                if current == base:
                    records(root, args.branch)
                new = development_version(
                    base,
                    env.get('GITHUB_RUN_ID', ''),
                    env.get('GITHUB_RUN_ATTEMPT', ''),
                )
            else:
                requested = (
                    args.release_version
                    if args.release_version is not None
                    else read_version(root)
                )
                version = public_version(requested.removeprefix('v'))
                if not re.fullmatch(VERSION, version):
                    raise ValueError('Expected MAJOR.MINOR.PATCH with optional -rc.N')
                new = version.replace('-rc.', 'rc')
            prepare(root, new, write=args.write)
        except (ValueError, OSError, subprocess.CalledProcessError) as error:
            parser.error(str(error))
        if args.development and args.write and (output := env.get('GITHUB_OUTPUT')):
            with open(output, 'a', encoding='utf8') as out:
                print(f'version={new}', file=out)
        return
    if args.mode == 'records':
        try:
            branch = args.branch
            tag = args.tag or env.get('RELEASE_TAG', '')
            if args.runtime:
                branch = branch or env.get('GITHUB_HEAD_REF', '')
                ref = env.get('GITHUB_REF', '')
                if ref.startswith('refs/tags/'):
                    require_version('Git tag', tag or ref[10:], ref[10:])
                    tag = ref[10:]
                elif ref.startswith('refs/heads/'):
                    branch = branch or ref.removeprefix('refs/heads/')
                if not branch and (root / '.git').exists():
                    branch = git('branch', '--show-current')
            version = records(root, branch, args.release_version, tag=tag)
            if args.runtime:
                verify_runtime(root, version)
        except (OSError, ValueError, subprocess.SubprocessError) as error:
            parser.error(str(error))
        print('Validated release records for', args.release_version or version)
        return
    version = records(root, args.branch)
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
