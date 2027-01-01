"""
:mod:`tools.verify_distributions` module.

Verify Python distribution metadata and contents before installation.

Notes
-----
The release verifier and installation harness share these checks. The
harness runs the verified examples against each installed distribution.
"""

import json
import tarfile
import tomllib
import xml.etree.ElementTree as ET
from collections import Counter
from email.parser import BytesHeaderParser
from pathlib import Path
from typing import TYPE_CHECKING
from zipfile import ZipFile

if TYPE_CHECKING or __package__:
    from .release_version import CLIENTS, require_version
else:
    from release_version import CLIENTS, require_version

# SECTION: CONSTANTS


ROOT = Path(__file__).resolve().parents[1]

# Required repository-relative paths shared with the guide index check.
CYCLE_BASELINE = 'tests/meta/repository/runtime_cycles.json'
ROOT_DOCUMENTS = (
    'AGENTS.md',
    'ARCHITECTURE.md',
    'CHANGELOG.md',
    'CI-CD-WORKFLOWS.md',
    'CODE_OF_CONDUCT.md',
    'COMPATIBILITY.md',
    'CONTRIBUTING.md',
    'DESIGN.md',
    'DEVELOPMENT.md',
    'MANUAL.md',
    'README.md',
    'RELEASE.md',
    'ROADMAP.md',
    'SDK.md',
    'SECURITY.md',
    'SUPPORT.md',
)
GUIDES = (
    'docs/analogy/README.md',
    'docs/api/README.md',
    'docs/api/benchmarks.md',
    'docs/cli/README.md',
    'docs/discovery/README.md',
    'docs/discovery/learning.md',
    'docs/distribution/README.md',
    'docs/documents/README.md',
    'docs/editor/README.md',
    'docs/interactive/construction.md',
    'docs/interactive/explorer.md',
    'docs/interactive/repl.md',
    'docs/interop/README.md',
    'docs/interop/lean.md',
    'docs/language/README.md',
    'docs/language/legacy.md',
    'docs/language/modules.md',
    'docs/logic/README.md',
    'docs/logic/advanced.md',
    'docs/logic/agents.md',
    'docs/logic/fuzzy.md',
    'docs/logic/modal.md',
    'docs/logic/proofs.md',
    'docs/logic/reasoning.md',
    'docs/logic/search.md',
    'docs/logic/temporal.md',
    'docs/math/README.md',
    'docs/math/algebra.md',
    'docs/math/category.md',
    'docs/math/causal.md',
    'docs/math/induction.md',
    'docs/math/information.md',
    'docs/math/probability.md',
    'docs/natural-language/README.md',
    'docs/natural-language/advanced.md',
    'docs/natural-language/semantics.md',
    'docs/ontology/concepts.md',
    'docs/presentation/README.md',
    'docs/reasoning/README.md',
    'docs/runtime/README.md',
    'docs/science/README.md',
    'docs/science/astronomy.md',
    'docs/science/biology.md',
    'docs/science/chemistry.md',
    'docs/science/geology.md',
    'docs/science/meteorology.md',
    'docs/science/physics.md',
    'docs/science/si.md',
    'docs/sdk/README.md',
    'docs/storage/README.md',
    'docs/tech/computer-science.md',
    'docs/verification/README.md',
)

# Each fragment identifies a result, beyond a successful parse or exit.
EXECUTION_FIXTURES = (
    'examples/legacy/unknown.model',
    'examples/logic/affirming-the-consequent.model',
    'examples/reasoning.model',
    'spec/sdk-v1-cases.json',
)
EXAMPLES = {
    'advanced/mathematics': 'PROVED theorem Example.goals_1',
    'algebra/divisibility': 'greatest_common_factor = 12',
    'algebra/induction': 'PROVED theorem ConsecutiveIntegers.even_product',
    'algebra/polynomials': 'zeros = {2, 3}',
    'discovery/relations': 'Connections | 5 facts, 2 rules, 7 inferred',
    'induction/trees': 'PROVED leaf_count [structural induction]',
    'induction/triangular': 'PROVED triangular_formula [mathematical induction]',
    'logic/modus-tollens': 'PROVED theorem ModusTollens.conclusion',
    'logic/propositions': 'PROVED theorem ModusPonens.conclusion',
    'math/category': 'PROVED goal Diagrams.Chain is a StdCategory.VerifiedCategory',
    'negation': 'PROVED Tile is a NonCircularSquare',
    'probability/information': 'shared = 1/2 [exact Shannon expressions in bits]',
    'proofs/deductions': 'PROVED theorem Deductions.both',
    'proofs/squares': 'PROVED theorem Shapes.square_is_quadrilateral',
    'sciences/astronomy': 'PROVED goal SolarSystem.Sun is a StdAstronomy.Star',
    'sciences/biology': 'PROVED goal CatAnatomy.Luna is a StdBiology.Vertebrate',
    'sciences/chemistry': 'ChemistryLesson.Water is a StdChemistry.ChemicalSubstance',
    'sciences/computer_science': 'BinarySearch for 13 in Primes',
    'sciences/geology': 'PROVED goal Outcrop.Base is a StdGeology.SedimentaryRock',
    'sciences/meteorology': 'Weather.Local is a StdMeteorology.Observation',
    'sciences/physics': 'MATCH second_law',
    'sciences/si': 'PROVED goal StdSI.Meter is a StdSI.LengthUnit',
}


# !SECTION


# SECTION: FUNCTIONS


def release_artifact(
    folder: Path,
    expected: str,
    suffix: str,
) -> Path:
    """
    Reject stale or ambiguous distribution filenames.

    Parameters
    ----------
    folder : Path
        Distribution output directory.
    expected : str
        Versioned artifact filename.
    suffix : str
        File extension for the package format.

    Returns
    -------
    Path
        Unique release artifact.

    Raises
    ------
    ValueError
        If the expected file is missing or another build is present.
    """
    names = sorted(p.name for p in folder.glob('*' + suffix) if p.is_file())
    if names != [expected]:
        raise ValueError(f'{folder}: expected only {expected}, found {names}')
    return folder / expected


def verify_client_version(
    artifact: Path,
    member: str,
    data: bytes,
    expected: str,
) -> None:
    """
    Compare a bundled JSON or VSIX manifest with its intended release.

    Parameters
    ----------
    artifact : Path
        Client package being verified.
    member : str
        Path in the archive.
    data : bytes
        Manifest contents.
    expected : str
        Client version in SemVer notation.

    Raises
    ------
    ValueError
        If the version is missing, malformed, or stale.
    """
    location = f'{artifact.name}/{member}'
    try:
        if member.endswith('.vsixmanifest'):
            identity = ET.fromstring(data).find('.//{*}Identity')
            actual = identity.get('Version') if identity is not None else None
        else:
            actual = json.loads(data).get('version')
    except (ET.ParseError, ValueError, AttributeError) as error:
        raise ValueError(f'{location}: invalid manifest') from error
    require_version(location, actual, expected)


def verify_metadata(
    wheel: Path,
    source: Path,
    version: str,
) -> None:
    """
    Check both archives before installation can regenerate metadata.

    Parameters
    ----------
    wheel : pathlib.Path
        Built wheel.
    source : pathlib.Path
        Source distribution from the same build.
    version : str
        Expected Python package version from the project metadata.

    Raises
    ------
    ValueError
        If metadata is missing, ambiguous, or inconsistent with the project.
    """
    license_text = (ROOT / 'LICENSE').read_bytes()
    if not license_text.strip():
        raise ValueError('Empty project LICENSE')
    prefix = f'modellang_core-{version}'
    with ZipFile(wheel) as package:
        names = [n for n in package.namelist() if n.endswith('.dist-info/METADATA')]
        if names != [f'{prefix}.dist-info/METADATA']:
            raise ValueError(f'Expected one matching METADATA in {wheel.name}')
        wheel_data = package.read(names[0])
        notice = f'{prefix}.dist-info/licenses/LICENSE'
        if (
            package.namelist().count(notice) != 1
            or package.read(notice) != license_text
        ):
            raise ValueError(f'Expected one matching LICENSE in {wheel.name}')
    with tarfile.open(source, 'r:gz') as archive:
        entries = [
            m
            for m in archive
            if m.name.count('/') == 1 and m.name.endswith('/PKG-INFO')
        ]
        if (
            len(entries) != 1
            or entries[0].name != f'{prefix}/PKG-INFO'
            or not entries[0].isfile()
        ):
            raise ValueError(f'Expected one matching PKG-INFO in {source.name}')
        stream = archive.extractfile(entries[0])
        if stream is None:
            raise ValueError(f'Unreadable PKG-INFO in {source.name}')
        with stream:
            source_data = stream.read()
        notices = [m for m in archive if m.name == f'{prefix}/LICENSE']
        if len(notices) != 1 or not notices[0].isfile():
            raise ValueError(f'Expected one regular LICENSE in {source.name}')
        stream = archive.extractfile(notices[0])
        if stream is None:
            raise ValueError(f'Unreadable LICENSE in {source.name}')
        with stream:
            if stream.read() != license_text:
                raise ValueError(f'Incorrect LICENSE in {source.name}')
    description = (ROOT / 'docs/PYPI.md').read_text(encoding='utf8').strip()
    for path, data in ((wheel, wheel_data), (source, source_data)):
        metadata = BytesHeaderParser().parsebytes(data)
        for field, expected in (
            ('Name', 'modellang-core'),
            ('Version', version),
            ('Description-Content-Type', 'text/markdown'),
            ('License-Expression', 'MIT'),
            ('License-File', 'LICENSE'),
        ):
            if metadata.get_all(field) != [expected]:
                raise ValueError(f'Expected {field}: {expected} in {path.name}')
        body = data.decode('utf8').replace('\r\n', '\n').partition('\n\n')[2]
        if body.strip() != description:
            raise ValueError(f'Expected docs/PYPI.md as the description in {path.name}')


def verify_payload(
    wheel: Path,
    source: Path,
    version: str,
) -> dict[str, bytes]:
    """
    Compare both package trees and read the source archive's examples.

    Parameters
    ----------
    wheel : Path
        Wheel built from this checkout.
    source : Path
        Corresponding source distribution.
    version : str
        Version identifying the source archive root.

    Returns
    -------
    dict[str, bytes]
        Checked example and certificate bytes keyed by relative path.

    Raises
    ------
    ValueError
        If a file is missing, duplicated, stale, or an extra module.
    """
    package = ROOT / 'modellang_core'
    paths = {
        path.relative_to(ROOT).as_posix()
        for path in package.rglob('*')
        if path.suffix in {'.py', '.csv', '.html', '.model', '.typed'}
        and path.is_file()
    }

    if 'modellang_core/py.typed' not in paths:
        raise ValueError('Missing modellang_core/py.typed in checkout')
    fixtures = {f'examples/{stem}.model' for stem in EXAMPLES}
    fixtures.update(EXECUTION_FIXTURES)
    fixtures.update(
        path.relative_to(ROOT).as_posix()
        for path in (ROOT / 'examples').rglob('*.modelproof')
    )
    client_suites = {
        path.relative_to(ROOT).as_posix()
        for layer in ('unit', 'integration')
        for service in ('cli', 'editor', 'interactive', 'sdk')
        for path in (ROOT / 'tests' / layer / service).rglob('*.py')
    }
    prefix = f'modellang_core-{version}/'
    examples: dict[str, bytes] = {}
    with ZipFile(wheel) as whl, tarfile.open(source, 'r:gz') as archive:
        wheel_counts = Counter(whl.namelist())
        source_counts = Counter(archive.getnames())
        for member in source_counts:
            name = member.removeprefix(prefix)
            if '/' not in name and name.endswith('.md') and name not in ROOT_DOCUMENTS:
                raise ValueError(f'{source.name}: unexpected root document {member}')
        for artifact, counts, base in (
            (wheel, wheel_counts, ''),
            (source, source_counts, prefix),
        ):
            for member in counts:
                name = member.removeprefix(base)
                if (
                    name.startswith('modellang_core/')
                    and name.endswith('.py')
                    and name not in paths
                ):
                    raise ValueError(f'{artifact.name}: unexpected module {member}')
        for name in (
            *sorted(paths | fixtures),
            *ROOT_DOCUMENTS,
            'docs/README.md',
            CYCLE_BASELINE,
            *GUIDES,
            *sorted(client_suites),
            '.editorconfig',
            '.gitattributes',
            'pyproject.toml',
            'uv.lock',
            *CLIENTS,
        ):
            expected = (ROOT / name).read_bytes()
            if name in paths and (
                wheel_counts[name] != 1 or whl.read(name) != expected
            ):
                raise ValueError(f'{wheel.name}: expected one matching {name}')
            member = prefix + name
            if source_counts[member] != 1 or not archive.getmember(member).isfile():
                raise ValueError(f'{source.name}: expected one regular {name}')
            stream = archive.extractfile(member)
            if stream is None:
                raise ValueError(f'{source.name}: unreadable {name}')
            with stream:
                data = stream.read()
            if name == 'pyproject.toml':
                project = tomllib.loads(data.decode())['project']
                require_version(
                    f'{source.name}/{name}',
                    project.get('version'),
                    version,
                )
            elif data != expected:
                raise ValueError(f'{source.name}: stale {name}')
            if name in fixtures:
                examples[name] = data
    return examples


# !SECTION
