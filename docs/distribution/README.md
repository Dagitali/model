<!--
README.md
model/docs/distribution

Copyright © 2026 Dagitali LLC.  All rights reserved.

Ontology packages, dependency resolution, and project examples.

Maintainer Notes
- Keep the lesson manifests and lockfiles synchronized.
-->

# Ontology Packages

A MODEL project has a package name, a stable release version, a public ontology in `src/main.model`,
and zero or more dependencies.  The Python wheel installs the language tools.  A `.modelpkg`
installs an ontology project for use with those tools.

- [Try the Three-Package Lesson](#try-the-three-package-lesson)
- [Start a Project](#start-a-project)
- [Document Entry Requests](#document-entry-requests)
- [Distribute Ontology Dictionaries](#distribute-ontology-dictionaries)
  - [Publish a Dictionary](#publish-a-dictionary)
  - [Choose Sources and Replay Offline](#choose-sources-and-replay-offline)
  - [Share a Dictionary Across Dependencies](#share-a-dictionary-across-dependencies)
  - [Verify Dictionary Provenance](#verify-dictionary-provenance)
- [Sources and Version Constraints](#sources-and-version-constraints)
- [Commands and Workflow](#commands-and-workflow)
- [Integrity and Distribution](#integrity-and-distribution)

## Try the Three-Package Lesson

Run from a checkout or extracted MODEL source distribution.  The first `uv sync` installs the Python
dependencies.  The ontology commands below use local packages only.  MODEL’s `--offline` flag
applies to ontology dependencies.  It does not control uv’s network access.

```sh
uv sync
uv run model sync projects/lesson --frozen --offline
uv run model tree projects/lesson
uv run model test projects/lesson
uv run model docs projects/lesson
uv run model build projects/lesson
uv run model install projects/lesson/dist/lesson-1.0.0.modelpkg --target lesson-copy
uv run model prove lesson-copy/src/main.model
```

The lesson imports geometry and base.  Geometry also imports base.  The resolver selects a single
base package satisfying both requirements.  Geometry states that every square is a polygon.  The
lesson states that S is a square.  MODEL proves that S is a polygon across the two namespaces.

Inspect the [manifest], [lock], [generated documentation], and [portable package].  Use a fresh
target for each installation.  Building the installed lesson again produces the same package bytes.

The lesson and geometry need compatible versions of base.  Follow both paths to see why `model.lock`
contains just one base entry.  Version 1.2.0 satisfies both constraints.

```mermaid
flowchart TD
    L["lesson 1.0.0"] -->|requires ~0.4.0| G["geometry 0.4.2"]
    L -->|at least 1.1.0 and below 2.0.0| B["base 1.2.0"]
    G -->|requires ^1.0.0| B
    B --> F["Shared namespace Foundation"]
```

## Start a Project

Run these commands from the repository root or the root of the extracted source archive.  Keep
`workshop/` next to `projects/` so the manifest below can resolve both local dependencies.

```sh
uv run model init workshop
uv run model lock workshop
uv run model test workshop
```

By default, `init` lowercases the directory name.  Use `--name workshop` to supply an explicit name,
for example when the directory contains spaces.  An empty name or an existing regular file named
`src` prevents initialization.  Use strict declarations in a package entry file.  Omit
`declarations: implicit`, even when copying a standalone example.

The starter manifest uses package version `0.1.0`.  Replace `workshop/model.toml` and
`workshop/src/main.model` with the following examples.  The workshop package uses `1.0.0` here.  The
ontology's `version: 1` controls parsing independently of either package version.

```toml
[package]
name = "workshop"
version = "1.0.0"

[dependencies]
geometry = { path = "../projects/geometry", version = "~0.4.0" }
base = { path = "../projects/base", version = "^1.0.0" }
```

```model
ontology: Workshop
version: 1
imports:
  g: pkg.geometry
  b: pkg.base
instances:
  S: g.Square
proofs:
  - S is_a b.Polygon
queries:
  polygons:
    select: ?shape
    where:
      - ?shape is_a g.Square
      - ?shape is_a b.Polygon
evaluate:
  quarter: 1 / 4
```

Refresh the lock after editing either file, then generate the documentation and run the requests.

```sh
uv run model lock workshop --offline
uv run model docs workshop
uv run model test workshop
```

The Requests section of `workshop/dist/ontology.md` lists the proof, the `polygons` query with both
conditions, and `evaluate quarter`.  MODEL resolves the aliases `g` and `b` to `Geometry` and
`Foundation` in the query.  The test command proves the membership, returns `Workshop.S` for
`?shape`, and evaluates `quarter` to `1/4`.

A dependency key must match the dependency's declared package name.
Use lowercase ASCII letters, digits, underscores, and hyphens, starting with a letter, up to 63
characters.  Import aliases follow MODEL identifier rules.  The package name, local alias, and
ontology namespace serve distinct purposes.  Each package declares its own direct dependencies.  A
transitive dependency cannot be addressed by alias unless declared directly.

## Document Entry Requests

Run `model docs` after locking the project.  The generated guide lists packages and linked
declarations, then describes the entry ontology’s requests.  It omits calculated values, proof
verdicts, and requests belonging only to dependencies.  The Predicates section lists qualified names
and argument types in declaration order within each signature.  Attributes and relations appear
under Properties.  Named lemmas and theorems appear under Named Formulas.

For example, copy the [forecast ontology] into a fresh project to document a mix of information,
probability, and fuzzy membership requests.

```sh
uv run model init forecast
cp examples/reasoning.model forecast/src/main.model
uv run model lock forecast --offline
uv run model docs forecast
uv run model test forecast
```

Under Requests, `forecast/dist/ontology.md` lists `evaluate uncertainty`, `evaluate forecast`, and
`evaluate warmth`, followed by these proof requests.

```text
prove entropy(Sunny) = 2 * probability(Sunny)
prove degree(Warm, 24) = 3/5
```

For scoped proofs the guide includes the context or world.  It also identifies modal laws,
counterfactual scenarios, interval comparisons, Bayesian inference targets, and induction proofs.
Use `model test` to see the results.

## Distribute Ontology Dictionaries

The [Field Club dictionary] names mice and mammals.  The [Nature Museum dictionary] names animals.
Each publisher can maintain its own repository.  The [Jerry project] imports both dictionaries and
supplies the instance and the two rules that prove Jerry is an animal.  Neither publisher supplies a
premise.

Run these commands from the repository root.  The example uses sibling directories so the initial
sync works offline.  The proof and lookup commands read the locked snapshots.

```sh
uv run model sync projects/jerry --frozen --offline
uv run model dictionary --project projects/jerry --define mice --json
uv run model dictionary --project projects/jerry --module pkg.fauna animal
uv run model prove projects/jerry/src/main.model --certificate
uv run model verify projects/jerry/src/main.modelproof --against projects/jerry/src/main.model
```

The first lookup returns `Rodents.Mouse`, its original declaration, localized forms, and
attribution.  Search covers the project itself if it is a dictionary and its direct dictionary
dependencies.  Use `--define Rodents.Mouse` or restrict the module when a spelling is ambiguous.
Without `--project`, discovery searches the bundled standard library.

### Publish a Dictionary

Use a standalone `src/main.model` containing declarations and localized vocabulary.  Add
`kind = "dictionary"` and a `publisher` ID to the usual name and version in `[package]`.  Publisher
IDs follow package naming rules.  Start with a lowercase ASCII letter and use up to 63 lowercase
letters, digits, underscores, or hyphens in total.  Dictionaries cannot declare dependencies, import
modules, or supply facts or rules.  Run `model lock` after editing a package.

```sh
uv run model sync projects/rodents --frozen --offline
uv run model build projects/rodents
```

Share the resulting `projects/rodents/dist/rodents-1.0.0.modelpkg` or tag the package repository at
`v1.0.0`.  A publisher ID records the author's claim.  Verify the source and any independently
provided digest before trusting a package.

### Choose Sources and Replay Offline

Declare each source explicitly in the consumer's `[dependencies]`.  To use the archive instead of
the directory, replace the rodents entry in `projects/jerry/model.toml` with this line.

```toml
rodents = { archive = "../rodents/dist/rodents-1.0.0.modelpkg", version = "^1.0.0", publisher = "field-club" }
```

Use `path` for a local directory, `archive` for a standalone dictionary package, or `git` for a
tagged repository.  For example, two publishers could give you these independent locations.  Replace
the illustrative URLs with the actual repository URLs.

```toml
[dependencies]
rodents = { git = "https://public.example/club/rodents.git", version = "^1.0.0", publisher = "field-club" }
fauna = { git = "https://private.example/museum/fauna.git", version = "^1.0.0", publisher = "nature-museum" }
```

Public and private repositories use the same HTTPS syntax.  Configure noninteractive access through
Git's credential helper for private sources.  Keep secrets out of URLs and manifests.  MODEL does
not search registries or fall back to another publisher.  An optional `publisher` constraint
requires a dictionary with that ID.

After changing sources, run `uv run model lock projects/jerry` while the sources are available.
Review the selected versions, publishers, content digests, and Git commits in `model.lock`.  Keep
the snapshots under `.model/packages/` for offline replay.  A lock alone cannot restore missing
remote contents offline.  To transfer the entire project, build and install its `.modelpkg` in a
fresh directory.  The archive includes both dictionaries, so share it only with recipients
authorized to receive all of its contents.

### Share a Dictionary Across Dependencies

A rules package can let its consumer choose where to obtain a dictionary.  For example, a
classification package that imports `pkg.rodents` can declare this requirement in its own
`model.toml` without publishing the location of the consumer's private repository.

```toml
[dependencies]
rodents = { source = "project", publisher = "field-club", version = "~1.0.0" }
```

The consuming project must declare `rodents` directly with the same publisher and an explicit
`path`, `archive`, or `git` source.  The [Jerry manifest] already supplies such a path.  Its
`^1.0.0` constraint and the rules package's `~1.0.0` constraint together select a compatible 1.0.x
release.  A missing declaration, different publisher, or incompatible version fails resolution.  A
package that delegates a source this way must be resolved through a consuming project.  A dictionary
itself remains a declaration-only leaf.

All explicit references to one package must agree on the source.  MODEL resolves relative paths from
the declaring manifest and records them relative to the project root.  HTTPS URLs retain their exact
spelling.  Once a source is selected, trying another version cannot redirect the lookup to a
different repository.  If a private dependency is unavailable, restore access to the original source
or supply the locked snapshots.

Each dictionary record in `model.lock` pins the publisher, namespace, exact version, source, and
SHA-256 digest of the manifest and ontology.  Git records also pin the commit.  A standalone
dictionary uses `path = "."` for its own root.  Regenerate older dictionary locks with
`model lock DIR` and rebuild their archives before distributing them.  Frozen sync checks the pins
without updating them.  Ordinary packages retain their existing lock format.

### Verify Dictionary Provenance

Use a policy controlled by the consumer.  The [tutorial policy] approves two specific example
snapshots.  In a real project, obtain digests or public keys independently and keep the policy
outside the publisher's checkout and archive.  MODEL never discovers trust settings from a package.

```sh
uv run model sync projects/jerry --frozen --offline
uv run model verify-dictionaries projects/jerry --trust projects/jerry/trust.toml
uv run model build projects/jerry
uv run model verify-dictionaries projects/jerry/dist/jerry-1.0.0.modelpkg --trust projects/jerry/trust.toml
```

Verification reads the locked graph, including transitive dictionaries, without running project
proofs, queries, or package commands.  It checks snapshot integrity, publisher authorization, the
exact license identifier, and a nonempty attribution in each dictionary's `[package]` table.  For
example, the Field Club declares `license = "MIT"` and `attribution = "Field Club glossary"`.  The
output gives the verification method, digest, license, and credit for each dictionary.  Use
`--sha256 HEX` with an independently obtained digest to cover the entire archive, including its
container and any ordinary packages.  Dictionary approval covers dictionary content only.

Each `[publishers.ID]` table has a `licenses` array and exactly one of these policies.

- **Reviewed snapshots.** List the approved lowercase SHA-256 values in `digests`.
- **Required signatures.** Set `public_key` to the trusted 32-byte Ed25519 public key in hex.  In
  `signatures`, map each lowercase digest to the publisher's detached 64-byte signature in hex.  The
  publisher signs the 32 raw digest bytes, obtained with `bytes.fromhex(digest)`.  A missing or
  invalid signature fails verification.  Combining a signing key with a digest allowlist also fails.

The digest covers the original manifest bytes, a zero byte, and the original ontology bytes.  For a
signed release, replace the placeholders below with independently verified key material and the
detached signature.  Private signing keys stay with the publisher.

```toml
[publishers.field-club]
licenses = ["MIT"]
public_key = "<64 hexadecimal digits>"

[publishers.field-club.signatures]
"<dictionary SHA-256>" = "<128 hexadecimal digits>"
```

Set `MODEL_TRUST_FILE` to enforce the policy on subsequent package operations and proofs.  Without a
policy, ordinary commands retain their integrity checks and do not authenticate publisher claims.
For `verify-dictionaries`, supply `--trust POLICY` or set `MODEL_TRUST_FILE`.  If you use both, the
project must pass the environment policy before MODEL checks the command-line policy.  The command
reports the verification method from the command-line policy.  The flag applies only to this
invocation.

A standalone proof can replay without access to any policy.  To check the proof against
authenticated imports, verify it against the source with the policy active.

```sh
export MODEL_TRUST_FILE="$PWD/projects/jerry/trust.toml"
uv run model prove projects/jerry/src/main.model --certificate
uv run model verify projects/jerry/src/main.modelproof --against projects/jerry/src/main.model
unset MODEL_TRUST_FILE
```

Before accepting a lock, MODEL compares term identifiers across every selected dictionary, including
dependencies the entry file does not import.  A shared spelling is allowed.  A reused URI reports
both declarations and any incompatible signatures.  Only imported modules contribute assumptions.
Run `model check DIR/src/main.model` to see which classes must be empty.  An inconsistency prevents
a new lock from replacing the previous one.

## Sources and Version Constraints

Each dependency has a version string and one source key.  Local paths resolve from the declaring
manifest's directory.  A git value accepts a local repository path or a credential-free HTTPS URL.
For example, a local repository declared as
`geometry = { git = "../geometry-repo", version = "^1.2.0" }` must have a tagged commit containing
model.toml and src/main.model at its root.  Git packages can name only HTTPS repositories directly.
They may also delegate a dictionary source to the consuming project with `source = "project"`.

| Constraint | Accepted stable releases |
| --- | --- |
| 1.2.3 or =1.2.3 | Exactly 1.2.3 |
| >=1.2.0,<2.0.0 | Both comparisons hold |
| ~1.2.3 | At least 1.2.3 and below 1.3.0 |
| ^1.2.3 | At least 1.2.3 and below 2.0.0 |
| ^0.4.2 | At least 0.4.2 and below 0.5.0 |
| ^0.0.3 | Exactly 0.0.3 |
| * | Any stable version |

Use three numeric components.  No prereleases, build metadata, OR syntax, or floating branch names.
Git tags must be X.Y.Z or vX.Y.Z and agree with the manifest.  The resolver tries higher numeric
versions first, following dependencies in deterministic name order.  It backtracks when a later
constraint conflicts.  One name must resolve to one source and version across the graph.  Cycles,
duplicate ontology namespaces, and incompatible requirements are errors.  The selected graph must
also pass the compiler.  Invalid ontology contents require correcting the package or its
constraints.

For example, if a project requires `base` at `^2.0.0` and its local copy is `1.0.0`, the resolver
reports the project's requirement and the path it checked.  Reusing the resolver for another project
starts a fresh conflict report.  Relative sources need a local parent directory.

## Commands and Workflow

The directory defaults to the current working directory.

| Command | Behavior |
| --- | --- |
| `model init DIR [--name NAME]` | Create the manifest and starter ontology, preserving existing project files. |
| `model lock DIR [--offline]` | Resolve current sources and write a new lock after validation. Use this after edits or to intentionally update dependencies. |
| `model sync DIR [--frozen] [--offline]` | Restore missing snapshots from the lock. Without a lock, resolve and create one unless `--frozen` is set. |
| `model verify-dictionaries DIR_OR_ARCHIVE [--trust POLICY] [--sha256 HEX]` | Check dictionaries offline. Omitting `--trust` requires `MODEL_TRUST_FILE`. Only archives accept `--sha256`. |
| `model tree DIR` | Print each package, its selected version, and immediate dependencies. |
| `model test DIR` | Run the entry ontology’s proofs, evaluations, and queries. Linking also validates imported declarations and can evaluate domain requests in dependencies. |
| `model docs DIR` | Write `dist/ontology.md` with dependencies, declarations, qualified propositions, predicate signatures, named formulas, facts, rules, and requests. Empty sections are omitted. |
| `model build DIR` | Validate the locked project and write dist/NAME-VERSION.modelpkg. Prints the archive SHA-256. Run test separately to check proof results. |
| `model install FILE --target DIR [--sha256 HEX]` | Verify and install the archive into a new directory. No remote resolution or install scripts run. |

Use `--frozen` to require an existing lock.  It still allows fetching missing snapshots.  Use
`--offline` to prohibit HTTPS fetches.  Local paths and local Git repositories remain available.
Combine the flags to restore the lesson without updating its lock or fetching over HTTPS.

For an HTTPS Git dependency, offline behavior depends on the command and local files.

| Command and state | Behavior |
| --- | --- |
| `lock --offline` with or without a lock | Resolving current tags requires HTTPS, so resolution fails. |
| `sync --offline` without a lock | Creating a lock requires resolving tags over HTTPS, so resolution fails. |
| `sync --frozen --offline` with an intact lock and snapshots | Verifies the installed files locally. |
| `sync --frozen --offline` with a missing HTTPS snapshot | Reports the missing snapshot. Run `sync --frozen` with network access to restore the pinned commit. |

If the root manifest or source changes, even an ordinary `sync` rejects the stale lock.  Run
`model lock DIR` to record the new inputs.

After synchronization, use the ordinary file commands on `src/main.model`.  For example,
`model prove DIR/src/main.model --certificate` works for the portable proof fragment.  Run `model test DIR`
separately for each package whose obligations you want to check.  In generated documentation,
tentative memberships appear separately from facts with their qualified claim labels.

## Integrity and Distribution

- Commit model.toml, model.lock, and src/main.model.  Exclude .model/packages/ and dist/.  The JSON
  lock includes root and dependency snapshots, namespace, version, dependencies, Git commits, and
  SHA-256 digests.  Each package digest covers the manifest bytes, a zero byte, and the source
  bytes.  If a package imports a standard ontology, the lock also pins the bundled standard library
  by file content.
- A local directory and a Git checkout with identical manifest and source bytes have the same
  package digest.  Switching a dependency from `path` to `git` changes the importing manifest's
  digest and records a Git commit in the lock.  The bundled module hashes stay the same.
- The root source is pinned too.  After changing it run lock.  Edits to an upstream local directory
  leave the installed snapshot unchanged until relocking.  Missing snapshots can be restored only
  when the original pinned inputs remain available.  A changed snapshot is an error.  Keep a copy
  for diagnosis and move the affected cache directory aside before restoring.
- The project lock is distinct from the .modellock proof-source manifest and the Python uv.lock.
  The interpreter itself is distributed separately.  Use the same MODEL release for repeatable
  results.  Preserve file bytes, including line endings, across machines.
- The package is a deterministic uncompressed ZIP with sorted paths, fixed timestamps, and fixed
  permissions.  It contains the root files, lock, and dependency snapshots.  Installation checks
  names, content hashes, dependencies, consistency, and a 32 MiB size limit before moving the staged
  tree to a new destination.  It rejects duplicate paths, unexpected entries, and existing targets.
- An internal checksum does not authenticate a publisher.  Supply `--sha256` with a digest obtained
  independently from a trusted publisher.  It must contain exactly 64 hexadecimal digits in either
  case.  An empty or mismatched value fails before installation.  Only resolve manifests from
  sources you trust.  The lock retains declared source locations.  Prefer relative paths and keep
  credentials out of manifests.
- This release supports one public source file per package, std imports, and declared pkg imports.
  Use ordinary relative imports in standalone projects.  Package registries, publication, native
  binaries, lifecycle scripts, and automatic signing are outside this release.

For example, set `LESSON_SHA256` to the expected archive digest and use a new target directory.  The
quoted argument preserves an empty value so that MODEL rejects it.

```sh
uv run model install projects/lesson/dist/lesson-1.0.0.modelpkg \
  --target verified-lesson --sha256 "$LESSON_SHA256"
```

[forecast ontology]: ../../examples/reasoning.model
[portable package]: ../../projects/artifacts/lesson-1.0.0.modelpkg
[generated documentation]: ../../projects/artifacts/ontology.md
[Nature Museum dictionary]: ../../projects/fauna/src/main.model
[Jerry manifest]: ../../projects/jerry/model.toml
[Jerry project]: ../../projects/jerry/src/main.model
[tutorial policy]: ../../projects/jerry/trust.toml
[lock]: ../../projects/lesson/model.lock
[manifest]: ../../projects/lesson/model.toml
[Field Club dictionary]: ../../projects/rodents/src/main.model
