<!--
file-policies.md
model/docs

Copyright © 2026 Dagitali LLC.  All rights reserved.

File headers, required paths, and preservation rules.

Maintainer Notes
- Keep exceptions aligned with fixtures and generated artifacts.
- Keep header examples consistent with the repository checks.
-->

# File Policies

- [Required Files](#required-files)
- [Header Configuration](#header-configuration)
- [Markdown Headers and Titles](#markdown-headers-and-titles)
  - [Rules and Templates](#rules-and-templates)
  - [Directives and Comment Formats](#directives-and-comment-formats)
- [Python Headers](#python-headers)
- [Preservation](#preservation)
- [Commands and Adoption](#commands-and-adoption)

## Required Files

The `tool.popo.files.required` list in [pyproject.toml] names exact paths relative to the repository
root.  Update the list when moving a required file.

## Header Configuration

MODEL checks file headers in its [Markdown header check] and [Python policy tests].  Popo uses
`tool.popo.docs-style` for heading capitalization, preserved names and reference definitions.  The
Markdown header and style checks inspect Git-tracked `*.md` files.  A passing run therefore does not
verify the header of an untracked guide.

## Markdown Headers and Titles

Use Title Case for headings and match contents labels to the visible headings.  Preserve package
names, version identifiers and code spelling.  Place reference definitions at the end of the
document, sorted by destination and then by label.

### Rules and Templates

Use this template for `docs/example-guide.md`.  Replace the filename, directory, purpose and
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

## Check the File

Run `model check examples/standard.model` and look for `VALID` on the last line.
```

### Directives and Comment Formats

Keep YAML front matter first, as in the [Mermaid instructions].  Place the HTML comment immediately
after the front matter or at the start of a file without it.  Keep the document title outside the
comment so GitHub renders it.

The [Markdown header check] excludes four files.

| File | Reason |
| --- | --- |
| [Pull request template] | GitHub copies the template into the pull request body. |
| [Geometry input] | The parser fixture depends on source locations. |
| [Lesson ontology] | The project build generates this document. |
| [Client licenses] | Third-party authors supply the license notices. |

## Python Headers

Keep a descriptive module docstring at the start of each maintained Python package or tool module.
Preserve shebangs and encoding directives.

## Preservation

[EditorConfig] supplies indentation and whitespace defaults.  [Git attributes] preserve binary
artifacts.  Keep byte-sensitive examples, source offsets and ontology headers stable.  Never run a
blanket whitespace rewrite across fixtures.  Update the source before rebuilding any
[generated client].

## Commands and Adoption

Run `make check-required-files` for required paths and `make check-file-headers` for Markdown and
Python headers.  After renaming a section, update its contents entry and incoming links, then run
`make docs`.  The [repository tutorial] shows how to reproduce and fix a broken anchor.

[EditorConfig]: ../.editorconfig
[Git attributes]: ../.gitattributes
[Pull request template]: ../.github/PULL_REQUEST_TEMPLATE.md
[Mermaid instructions]: ../.github/instructions/mermaid.instructions.md
[generated client]: ../DEVELOPMENT.md
[Client licenses]: ../editors/vscode/THIRD_PARTY.md
[Geometry input]: ../examples/documents/geometry.md
[Lesson ontology]: ../projects/artifacts/ontology.md
[pyproject.toml]: ../pyproject.toml
[Markdown header check]: ../tests/meta/repository/test_m_documentation.py
[Python policy tests]: ../tests/meta/repository/test_m_python_policy.py
[repository tutorial]: tutorials/check-first-repository.md#observe-and-fix-a-failure
