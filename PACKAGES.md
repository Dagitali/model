<!--
PACKAGES.md
model

Copyright © 2026 Dagitali LLC.  All rights reserved.

Ontology packages, dependency resolution, and project examples.

Maintainer Notes
- Keep the lesson manifests and lockfiles synchronized.
-->

# Ontology Packages

A MODEL project has a package name, a stable release version, a public ontology in `src/main.model`
and zero or more dependencies.  The Python wheel installs the language tools.  A `.modelpkg`
installs an ontology project for use with those tools.

- [Try the Three-Package Lesson](#try-the-three-package-lesson)
- [Start a Project](#start-a-project)
- [Sources and Version Constraints](#sources-and-version-constraints)
- [Commands and Workflow](#commands-and-workflow)
- [Integrity and Distribution](#integrity-and-distribution)

## Try the Three-Package Lesson

Run from the extracted MODEL directory.  The first uv sync installs the Python dependencies.  The
ontology commands below use local packages only.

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

```sh
uv run model init workshop
uv run model lock workshop
uv run model test workshop
```

Edit workshop/model.toml and workshop/src/main.model.  A package version describes a release.  The
ontology's `version` field controls parsing independently of the package version.

```toml
[package]
name = "workshop"
version = "1.0.0"

[dependencies]
geometry = { path = "../projects/geometry", version = "~0.4.0" }
base = { path = "../projects/base", version = "^1.0.0" }
```

```yaml
ontology: Workshop
version: 1
imports:
  g: pkg.geometry
  b: pkg.base
instances:
  S: g.Square
proofs:
  - S is_a b.Polygon
```

Run lock again and then test.  A dependency key must match the dependency's declared package name.
Use lowercase ASCII letters, digits, underscores, and hyphens, starting with a letter, up to 63
characters.  Import aliases follow MODEL identifier rules.  The package name, local alias, and
ontology namespace serve distinct purposes.  Each package declares its own direct dependencies.  A
transitive dependency cannot be addressed by alias unless declared directly.

## Sources and Version Constraints

Each dependency has a version string and one source key.  Local paths resolve from the declaring
manifest's directory.  A git value accepts a local repository path or a credential-free HTTPS URL.
For example, a local repository declared as
`geometry = { git = "../geometry-repo", version = "^1.2.0" }` must have a tagged commit containing
model.toml and src/main.model at its root.  Git packages can reference other repositories through
HTTPS.  Relative dependency paths inside Git packages are unsupported.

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
| `model sync DIR` | Use the lock if present. Otherwise resolve and lock. Restore missing snapshots from declared sources. |
| `model sync DIR --frozen --offline` | Require the current lock and prohibit HTTPS fetches. Local paths and local Git repositories remain available. |
| `model tree DIR` | Print each package, its selected version, and immediate dependencies. |
| `model test DIR` | Execute the root ontology including its proof obligations and queries. Imported proof requests do not execute. |
| `model docs DIR` | Generate dist/ontology.md with package dependencies, declarations, facts, rules, and requests. |
| `model build DIR` | Validate the locked project and write dist/NAME-VERSION.modelpkg. Prints the archive SHA-256. Run test separately to check proof results. |
| `model install FILE --target DIR [--sha256 HEX]` | Verify and install the archive into a new directory. No remote resolution or install scripts run. |

Run the ordinary file commands on src/main.model after sync.  For example, prove with --certificate
works for projects in the portable proof fragment.  Run test in each dependency's own project to
execute its own proof requests.

## Integrity and Distribution

- Commit model.toml, model.lock, and src/main.model.  Exclude .model/packages/ and dist/.  The JSON
  lock includes root and dependency snapshots, namespace, version, dependencies, Git commits, and
  SHA-256 digests.  Each package digest covers the manifest bytes, a zero byte, and the source
  bytes.  If a package imports a standard ontology, the lock also pins the bundled standard library
  by file content.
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
- An internal checksum does not authenticate a publisher.  Compare --sha256 with a digest obtained
  independently from a trusted publisher.  Only resolve manifests from sources you trust.  The lock
  retains declared source locations.  Prefer relative paths and keep credentials out of manifests.
- This release supports one public source file per package, std imports, and declared pkg imports.
  Use ordinary relative imports in standalone projects.  Package registries, publication, native
  binaries, lifecycle scripts, and automatic signing are outside this release.

[portable package]: projects/artifacts/lesson-1.0.0.modelpkg
[generated documentation]: projects/artifacts/ontology.md
[lock]: projects/lesson/model.lock
[manifest]: projects/lesson/model.toml
