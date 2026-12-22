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
- [Markdown Headers and Titles](#markdown-headers-and-titles)
- [Python Headers](#python-headers)
- [Preservation](#preservation)

## Required Files

Run `make check-required-files` to verify the paths listed under `tool.popo.files` in
[pyproject.toml].  Run `make check-file-headers` to check Markdown and Python
headers.

## Markdown Headers and Titles

Start each maintained guide with an HTML comment like the one in this file.  Put any YAML front
matter first.  Include the filename, repository directory (for example, `model/docs`), copyright
notice, a short purpose statement and a **Maintainer Notes** list.

Use Title Case for headings and match contents labels to the visible headings.  Preserve package
names, version identifiers and code spelling.  Run `make docs` to check headers, titles and links.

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

[EditorConfig]: ../.editorconfig
[Git attributes]: ../.gitattributes
[Pull request template]: ../.github/PULL_REQUEST_TEMPLATE.md
[generated client]: ../DEVELOPMENT.md
[Client licenses]: ../editors/vscode/THIRD_PARTY.md
[Geometry input]: ../examples/documents/geometry.md
[Lesson ontology]: ../projects/artifacts/ontology.md
[pyproject.toml]: ../pyproject.toml
[Markdown header check]: ../tests/meta/repository/test_m_documentation.py
