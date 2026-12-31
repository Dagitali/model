<!--
file-policies.md
model/docs

Copyright © 2026 Dagitali LLC.  All rights reserved.

Required files, header checks, and preservation rules for MODEL.

Maintainer Notes
- Keep exceptions aligned with fixtures and generated artifacts.
- Keep header examples consistent with the repository checks.
- Match the Markdown style settings to pyproject.toml.
- Distinguish Popo's read-only checks from MODEL's header tests.
-->

# File Policies

- [Required Files](#required-files)
- [Header Configuration](#header-configuration)
- [Markdown Headers and Titles](#markdown-headers-and-titles)
- [Rules and Templates](#rules-and-templates)
- [Directives and Comment Formats](#directives-and-comment-formats)
- [Python Headers](#python-headers)
- [Discovery and Preservation](#discovery-and-preservation)
  - [Markdown Discovery](#markdown-discovery)
  - [Header Exceptions](#header-exceptions)
  - [Preservation](#preservation)
- [Commands and Adoption](#commands-and-adoption)

## Required Files

The `tool.popo.files.required` list in [pyproject.toml] names exact paths relative to the repository
root.  For example, these three entries cover contributor guidance, documentation, and the Python
typing marker.  The full list also covers release tools, tests, and other project files.

```toml
[tool.popo.files]
required = ["CONTRIBUTING.md", "docs/README.md", "modellang_core/py.typed"]
```

Use one unique path per file with forward slashes.  Directories and glob patterns cannot stand in
for files.  Update the list when moving a required file.

`make check-required-files` reports missing files and paths that resolve outside the repository.
Run the header and documentation checks separately to validate their contents.

## Header Configuration

MODEL runs its [Markdown header check] and [Python policy tests] through `make check-file-headers`.
Popo reads the following settings from [pyproject.toml] when checking Markdown style.

```toml
[tool.popo.docs-style]
title-case = true
reference-order = true
reference-footer = true
brands = ["rc", "v1", "lesson", "npm"]
```

The `brands` list preserves the spelling of release and SDK identifiers, the generated lesson name,
and npm.  See the [validation rules] for accepted setting types and common errors.

## Markdown Headers and Titles

Start the header comment with the filename and repository directory on separate lines.  Follow the
copyright notice with a short purpose statement and at least one bullet under `Maintainer Notes`.
Use the [guide template](#rules-and-templates) for spacing and field order.

Use Title Case for headings.  Preserve package names, version identifiers, and code spelling.  Place
the contents list before the first section.  Link each section with its visible heading text and
indent subsections by two spaces.  Keep reference definitions at the end of the document, sorted by
destination and then by label.  Compare both strings case-sensitively.  Preserve the original path,
fragment, and URL encoding when sorting.  Put each definition on one line so Popo can check its
order and placement.

For example, changing `## First proof` to `## First Proof` preserves the anchor `#first-proof`.
Update the contents label to `First Proof` as well.  If two headings produce the same anchor, the
second gets a numeric suffix such as `#first-proof-1`.  Check incoming links after reordering them.

`make docs` checks existing contents links and labels.  Compare the list with the headings in order
to catch missing sections and incorrect nesting.

## Rules and Templates

Use this template for `docs/example-guide.md`.  Replace the filename, directory, purpose, and
maintainer notes for each guide.  Use `model` for the repository root and include the full directory
for nested guides, such as `model/docs/tutorials`.

```markdown
<!--
example-guide.md
model/docs

Copyright © 2026 Dagitali LLC.  All rights reserved.

Check the standard ontology from the repository root.

Maintainer Notes
- Keep the command in sync with the example path.
-->

# Checking an Ontology

- [Check the File](#check-the-file)
  - [Prove the Claims](#prove-the-claims)

## Check the File

Run `model check examples/standard.model` and look for `VALID` on the last line.

### Prove the Claims

Run `model prove examples/standard.model` and look for five lines beginning with `PROVED theorem`.
```

## Directives and Comment Formats

Keep YAML front matter first, as in the [Mermaid instructions].  Place the HTML comment immediately
after the front matter or at the start of a file without it.  Keep the document title outside the
comment so GitHub renders it.

## Python Headers

Keep a descriptive module docstring at the start of each maintained Python package or tool module.
Preserve shebangs and encoding directives.

## Discovery and Preservation

### Markdown Discovery

`make docs` can report a broken link in a new guide before Git tracks it.  Popo checks local links
and Markdown style.  MODEL's tests check the file headers and contents labels.

| Check | Files inspected |
| --- | --- |
| Local links and anchors | `*.md` files under the repository root, including untracked guides. Popo skips directories such as `build/`, `dist/`, and `.venv/`. |
| Title Case, reference order, and footer placement | Git-tracked `*.md` files |
| Contents labels and file headers | Git-tracked `*.md` files, with the four exceptions below applying only to headers |
| MODEL examples | Complete ontologies in tracked Markdown, including checks for mislabeled fences |
| Other code examples | Python, JSON, and TOML syntax in tracked Markdown and direct MODEL command names in tracked `sh` and `bash` fences |
| Root Markdown files | Tracked root documents must match the links in `docs/README.md` and `ROOT_DOCUMENTS` in `tools/verify_distributions.py`. |
| Domain and subsystem guides | All Markdown files under each indexed topic or subpackage directory, including untracked files, compared with the index in `docs/README.md` and `GUIDES` in `tools/verify_distributions.py` |
| Release indexes | The README, changelog, roadmap, and release archive against the project version and all matching `docs/releases/v*.md` notes, including untracked notes |
| Python package exports | The Package Exports table in `docs/api/README.md` against `modellang_core.__all__` |

When moving a root document into a guide directory, remove its old path from `ROOT_DOCUMENTS`,
update its reference in `docs/README.md`, and add the new path to `GUIDES`.  Keep a reference to
each remaining root document in the index.

List cross-package topics in the first table under Domain and Subsystem Guides.  Each topic label
maps to its lowercase directory, such as API to `docs/api/`.  In the second table, give each direct
Python subpackage one row and put its name in backticks.  Replace underscores with hyphens in
directory names.  For example, `natural_language` maps to `docs/natural-language/`.  Link each guide
once in its row and use its full repository-relative path in `GUIDES`.  Stage the move, inbound
links, index, and archive inventory together.  Run `make docs` to check the inventory and
`make check-release` to verify the files in the built source archive.

Use a `model` fence for a complete ontology and `text` for a fragment.  Each complete example is
checked with `v1.check` and executed with `model run` in its own temporary directory.  The analogy
and package guides also use local dependencies.  When adding an example with relative imports,
provide its files in `test_model_examples`.  Check exact output and expected failures separately.
The syntax and command-name checks do not execute Python or shell snippets.

For a new guide, repeat `make docs` once Git tracks the file.  Use the [repository tutorial] to
practice fixing a broken anchor in a temporary directory.

### Header Exceptions

The [Markdown header check] excludes four files.

| File | Reason |
| --- | --- |
| [Pull request template] | GitHub copies the template into the pull request body. |
| [Geometry input] | The parser fixture depends on source locations. |
| [Lesson ontology] | The project build generates this document. |
| [Client licenses] | Third-party authors supply the license notices. |

### Preservation

[EditorConfig] supplies indentation and whitespace defaults.  [Git attributes] preserve binary
artifacts.  Keep byte-sensitive examples, source offsets, and ontology headers stable.  Never run a
blanket whitespace rewrite across fixtures.  Update the source before rebuilding any
[generated client].

The editor build writes [Client licenses] from the installed language client and its dependencies.
It wraps each license in a fenced text block so headings inside a license stay out of the document
outline.  Preserve the generated line breaks.  Exclude this file from manual paragraph reflow.

## Commands and Adoption

Run these checks from the repository root after `make setup`.

| Command | What Runs |
| --- | --- |
| `make check-required-files` | Popo checks the configured paths with `popo check-required-files`. |
| `make check-file-headers` | MODEL runs its Markdown and Python header tests. |
| `make docs` | `popo check-docs` checks links and style, then MODEL runs its documentation tests. |

MODEL has no `[tool.popo.headers]` policy.  Before moving header checks to Popo, compare the results
for the [guide template](#rules-and-templates), front matter, and every
[header exception](#header-exceptions).  Follow the [adoption playbook] to verify the locked version
against the existing tests.

[EditorConfig]: ../.editorconfig
[Git attributes]: ../.gitattributes
[Pull request template]: ../.github/PULL_REQUEST_TEMPLATE.md
[Mermaid instructions]: ../.github/instructions/mermaid.instructions.md
[generated client]: ../DEVELOPMENT.md#language-server-and-client
[Client licenses]: ../editors/vscode/THIRD_PARTY.md
[Geometry input]: ../examples/documents/geometry.md
[Lesson ontology]: ../projects/artifacts/ontology.md
[pyproject.toml]: ../pyproject.toml
[Markdown header check]: ../tests/meta/repository/test_m_documentation.py
[Python policy tests]: ../tests/meta/repository/test_m_python_policy.py
[validation rules]: CONFIGURATION.md#validation-rules
[adoption playbook]: playbooks/adopt-popo.md
[repository tutorial]: tutorials/check-first-repository.md#observe-and-fix-a-failure
