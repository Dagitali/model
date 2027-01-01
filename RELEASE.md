<!--
RELEASE.md
model

Copyright © 2026 Dagitali LLC.  All rights reserved.

Reproduce release checks and interpret the resulting evidence.

Maintainer Notes
- Keep measured results in the dated release note.
-->

# MODEL Release Verification

Use this guide to repeat the checks for a particular revision.  The [release checklist] links to
each note with its scope, migration advice, rollback steps, and recorded evidence.

- [How to Reproduce the Checks](#how-to-reproduce-the-checks)
- [Documentation Audit](#documentation-audit)
- [Audit Results and Limits](#audit-results-and-limits)
- [Validation History](#validation-history)
- [Rechecking the Release](#rechecking-the-release)

## How to Reproduce the Checks

Use a clean checkout, Python 3.13 or 3.14, Node.js 22 or later, and npm.  Follow [development] for
the remaining prerequisites.  Run these commands from the repository root in a POSIX shell.  The
temporary output directory keeps previous builds out of the verification run.

```sh
make setup
make docs
make check
make coverage
(cd tools/client && npm ci --ignore-scripts)
node tools/client/build.cjs
git diff --exit-code HEAD -- editors/vscode/extension.js editors/vscode/THIRD_PARTY.md
export PYTHON_DIST_DIR="$(mktemp -d)"
make check-release
uv run --no-sync node sdk/node/test.mjs
uv run --no-sync node tools/client/test.cjs
```

The editor build rewrites the bundle and license notices.  If the diff reports changes, stop and
reconcile them with the release commit before packaging.  A clean diff confirms that rebuilding with
the locked dependencies reproduced both checked-in files.

`make check-release` builds and verifies all four packages and exercises both Python installations.
The Node.js tests use the checkout CLI on the managed environment's PATH.  The editor test needs the
locked dependencies under `tools/client`.  Keep `PYTHON_DIST_DIR` for the review and run
`unset PYTHON_DIST_DIR` when you want subsequent builds to use `dist/` again.

For installed packages, run `model self-test --json`.  The delivery workflow includes the wheel,
source archive, Python runtime inventory, and `SHA256SUMS` in its artifact.  Stable releases also
include the VSIX, Node.js archive, and `editor-sbom.json`.  To reproduce the editor inventory after
the build, run `bash tools/client/sbom.sh "$PYTHON_DIST_DIR"` with jq, unzip, shasum, and npm
installed.  The inventory lists production dependencies and records the SHA-256 digest of that exact
VSIX in `metadata.component.hashes`.  Compare that digest with the VSIX entry in `SHA256SUMS`.
Download all seven stable assets together.  On macOS, verify them with `shasum -a 256 -c SHA256SUMS`
in the downloaded artifact directory.  These hashes detect changes.  They do not authenticate the
publisher.

## Documentation Audit

Review the exact release candidate in a clean checkout.  Keep a checklist of tracked guides from
`git ls-files '*.md'` and record the revision and results in the dated note.

1. Stage the dated note, version files, and synchronized indexes together before the final
   `make docs` run.  The index check reads untracked notes, while Popo checks reference order only
   in Git-tracked Markdown.  Sort by destination, then label, using case-sensitive order.  See
   [Markdown discovery] for the file sets each check uses.  Review the release summary, badge,
   installation instructions, and migration guidance against the candidate artifacts.  Check
   external destinations separately.
2. Compare the CLI reference, language specification, SDK contracts, and editor guide with the
   implementation and public tests.  Check contributor commands against Make and the workflows.
3. Follow tutorials in order in disposable directories.  Use the installed clients for user
   examples.  Compare results, diagnostics, and exit codes, including expected failures and
   inconclusive outcomes.  Review commands that publish or modify hosted resources without running
   them.
4. Add regression coverage for each new class of discrepancy and repeat the affected checks.  Record
   unresolved differences, unavailable platforms, and skipped examples explicitly.

## Audit Results and Limits

The structural grammar check traverses reachable productions, checking references, unique names,
and balanced delimiters.  It does not certify grammar completeness or absence of ambiguity.  The
[portable cases] specify request parameters and required result fields or diagnostic codes, covering
source headers, malformed input, and semantic distinctions.  [SDK cases] exercise the v1 contract.

The [compatibility baseline] captures the expected validation summary, proof exit code, and verdict
counts for each example.  Compare individual verdicts, including unknown outcomes.  A successful
process exit alone cannot establish that two runs agree.  Matching counts cannot ensure every
individual proof has identical content.

## Validation History

Read the Validation section of the matching note in the [release checklist].  Record the tested
revision, platform, tool versions, measured results, and skipped checks there.  Keep local results
separate from hosted runs and publication evidence.

## Rechecking the Release

Follow the [release checklist] against the exact proposed commit.  Keep the commit ID, workflow run,
compatibility results, and artifact digests with the review.  For a partial upload or digest
mismatch, follow the [delivery runbook].

[development]: DEVELOPMENT.md
[Markdown discovery]: docs/file-policies.md#markdown-discovery
[release checklist]: docs/releases/README.md
[delivery runbook]: docs/runbooks/README.md
[compatibility baseline]: spec/compatibility-baseline.json
[portable cases]: spec/conformance.json
[SDK cases]: spec/sdk-v1-cases.json
