<!--
release-contracts.md
model/docs

Copyright © 2026 Dagitali LLC.  All rights reserved.

Release evidence, source fingerprints, and artifact checks for MODEL.

Maintainer Notes
- Check the required evidence against release policy and artifact verification.
- Separate local build evidence from registry verification and publication.
- Keep the recorded source revision tied to the artifacts under review.
-->

# Release Contracts

Use `make records` to check the release documents and `make check-release` to build and test
distributions locally.  For a published build, compare the registry files with the original workflow
artifacts.

- [Release Evidence](#release-evidence)
- [Source Fingerprints](#source-fingerprints)
- [Artifact Contracts](#artifact-contracts)
- [Delivery Verification](#delivery-verification)
- [Adoption and Verification Boundaries](#adoption-and-verification-boundaries)

## Release Evidence

The [release policy] checks the static project version against the delivered roadmap and the dated
changelog entries.  Each dated entry needs a valid calendar date, a unique version, and a matching
`docs/releases/vVERSION.md` file with the title `# MODEL vVERSION`.

Use the [release checklist] to update the records and [archive] together.  Run `make records` before
preparing artifacts.  For release and hotfix branches, the [release record gate] also compares the
source branch with the stable project version.  A release candidate does not authorize a stable tag.

After `make setup`, run `make records` for a read-only check of the current branch, dated records,
the editable project in `uv.lock`, and both client manifests against `pyproject.toml`.  It runs the
checkout CLI and sends a language server initialization request.  To check an intended tag before
creating it, set `RELEASE_TAG` to the full tag name and run
`make records RELEASE_TAG="$RELEASE_TAG"`.  The pull request gate runs the static checks without
installing MODEL.  CD separately verifies tag identity and ancestry.  No distribution directory is
required for the source checks.

CLI help, `model --version`, and the language server's `initialize` response share one version
reader.  Source and editable runs use `project.version` beside the imported package.  Wheel and
source archive installations use `modellang-core` distribution metadata.  A Python candidate such as
`0.1.0rc2` appears as `0.1.0-rc.2` in the CLI, server, and release records.  Development builds
retain their `.dev` suffix.  The SDK protocol and ontology header versions remain independent.

## Source Fingerprints

From the repository root in the [quality environment], capture the full commit ID once and use it
for both [source inventory] formats.

```sh
revision=$(git rev-parse HEAD)
popo source-inventory --revision "$revision" --name MODEL
popo source-inventory --revision "$revision" --name MODEL --format spdx
```

Compare the commit and file checksums using the [inventory output contracts].  Both commands read
committed Git objects.  A build from a modified checkout can include staged, unstaged, or untracked
files that these reports omit.  Keep the build's own artifact hashes with the review.

## Artifact Contracts

Run `make check-release` from a clean checkout with a fresh `dist/` directory, the development
tools, and npm installed.  The [release verifier] inspects the archives before the
[installation tests] exercise the Python clients.

| Artifact | What to verify |
| --- | --- |
| Python wheel | Distribution name and version, CLI entry points, SDK types, `py.typed`, and bundled resources |
| Python source archive | SDK types, `py.typed`, examples, tests, and a roadmap matching the checkout |
| Node archive | The packaged client, manifest, and README match the files in `sdk/node/`. |
| VSIX | Extension version, bundled client, license notices, commands, grammars, and snippets |

The verifier rejects missing or additional builds of each package format.  It checks the versions
inside the Node.js package, the VSIX JSON and XML manifests, and both Python metadata records.  The
Python source archive must also carry the matching project version, lockfile, and client manifests.

Both archives must contain one matching copy of each Python module, including nested package
initializers, the `py.typed` marker, standard ontologies, `vocabulary.model`, `elements.csv`, and
`explorer.html`.  The [release verifier] and [installation tests] share the [Python archive checks].
These checks compare the files byte for byte with the checkout and reject extra Python modules in
either archive.  In the source archive, the checks also compare the unit and integration suites for
`cli`, `editor`, `interactive`, and `sdk` with the checkout by full path and content.  The archive
checks also verify the selected [worked examples] and saved certificates before installation.

Documentation tests match tracked root Markdown files and indexed guides to the archive inventory.
The source archive must contain exactly one regular file for each root document, `docs/README.md`,
and every guide in its Domain and Subsystem Guides section.  Each file must match the checkout byte
for byte at its original path.  The verifier rejects unexpected root Markdown files, including
retired forwarding pages.  The archive also includes matching copies of `.editorconfig` and
`.gitattributes` so the file policy references resolve after extraction.

Each distribution gets its own temporary environment outside the checkout.  The [typed client]
checks [domain imports], validates the chemistry example, and asks SDK v1 about a conjunction and an
exclusive disjunction.  It also checks the language server version, English and Spanish vocabulary,
the declaration and line for `StdGeometry.Square`, and both alternatives for ambiguous `square`.

The typed client compares `model explore` and `:graph` output with Python rendering through
`explore` and `explorer_html`.  It also sends an unsaved document to the language server and checks
that `model/graph` renders the open buffer.  All four paths use the installed template.

The [installation tests] compare the public exports of `modellang_core`, `modellang_core.v1`, and
`modellang_core.contracts` with the checkout.  Each installation calls the public `run` function on
a successful query and an unknown claim.  The typed client checks both console scripts, sends an
initialization request to `model-lsp`, and verifies in a fresh interpreter that displaying CLI help
leaves command adapters unloaded.  It also resolves each registered command from the installation.

For each archive, the harness sends the requests from `spec/sdk-v1-cases.json` to three processes in
the same temporary directory.  The reference interpreter runs `python -m modellang_core sdk` with
the checkout on `PYTHONPATH`.  The installed console script runs `model sdk` and the installed
interpreter runs `python -I -m modellang_core sdk`.  All three must exit successfully, return one
JSON reply per request, and agree on the decoded replies and standard error.

The installed CLI runs logic, math, science, and tech examples from the source archive, including
modus ponens and modus tollens.  It also locks a temporary chemistry project offline, runs
`sync --frozen --offline`, and tests the project.  The lock must remain byte-for-byte unchanged.

`make check-release` also runs strict mypy on the client against each installation.  To repeat the
same installed-client checks without rebuilding, run
`uv run --no-sync python tools/test_dist.py dist --check-types` from the project root after
`make setup`.  Replace `dist` with the build directory if you set `PYTHON_DIST_DIR`.

The client runs the installed `kernel.py` directly with `python -IS` for every saved certificate and
checks the number of verified claims.  To replay one certificate from the checkout, run

```sh
python -IS modellang_core/kernel.py examples/proofs/squares.modelproof
```

The [release verifier] and [installation tests] require both Python archives to declare
`License-Expression: MIT` and `License-File: LICENSE`.  Each archive must contain one copy of the
[MIT License] at its expected path, byte-for-byte identical to the checkout.  The release verifier
compares the packaged JavaScript and [bundled client licenses] byte for byte with the checkout.
That comparison can pass when the checked-in files are stale.  Follow the [reproduction steps] to
rebuild both files from the npm lockfile and compare them with the release commit.

## Delivery Verification

The [delivery workflow] records SHA-256 hashes for the wheel, source archive, and Python CycloneDX
inventory in `SHA256SUMS`.  Stable builds also hash the VSIX, Node.js archive, and
`editor-sbom.json`.  Before generating checksums, CD verifies that the editor inventory records the
selected version and the SHA-256 digest of the exact VSIX being released.  Both clients include the
project license.  Keep `sdk/node/LICENSE` identical to the root `LICENSE`.  The stable build
installs the Node.js archive offline and uses the installed Python CLI to prove a sample claim.

Each downstream job checks the manifest against its build digest before verifying the files.
The registry receives only the wheel and source archive.  After upload, the workflow compares
both registry hashes with the build.

For both indexes, [published wheel verification] downloads the exact wheel, compares its bytes with
the build, and installs it in a fresh environment.  It checks dependencies, the installed version,
both CLI entry points, the SDK v1 import, and the self-test.

Keep the source revision, artifact hashes, and validation output with the review.  See [publishing]
for promotion and [recovery] if evidence differs.

## Adoption and Verification Boundaries

A local `make check-release` run ends before publication.  To confirm delivery, compare the registry
files with the manifest from the original workflow run.  If only one file arrived or a digest
differs, follow the [retry instructions] before attempting another upload.

[delivery workflow]: ../.github/workflows/cd.yml
[release record gate]: ../CONTRIBUTING.md#release-record-gate
[MIT License]: ../LICENSE
[reproduction steps]: ../RELEASE.md#how-to-reproduce-the-checks
[bundled client licenses]: ../editors/vscode/THIRD_PARTY.md
[typed client]: ../tests/e2e/test_e_typed_client.py
[release policy]: ../tools/release_policy.py
[installation tests]: ../tools/test_dist.py
[Python archive checks]: ../tools/verify_distributions.py
[release verifier]: ../tools/verify_release.py
[quality environment]: REPOSITORY_TOOLS.md
[domain imports]: api/README.md#domain-imports
[publishing]: publishing.md
[published wheel verification]: publishing.md#published-wheel-verification
[retry instructions]: publishing.md#retrying-a-delivery-job
[archive]: releases/README.md
[release checklist]: releases/README.md#release-checklist
[recovery]: runbooks/README.md
[source inventory]: source-inventory.md#invocation
[inventory output contracts]: source-inventory.md#output-contracts
[worked examples]: worked-examples.md
