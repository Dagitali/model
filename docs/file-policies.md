<!--
file-policies.md
model/docs

Copyright © 2026 Dagitali LLC.  All rights reserved.

File headers, required paths, and preservation rules.

Maintainer Notes
- Keep exceptions aligned with fixtures and generated artifacts.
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

Four files keep their original opening lines.  GitHub copies the PR template into pull requests, the
geometry input preserves parser locations, the lesson ontology is generated, and the VS Code license
file carries third-party notices.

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
[generated client]: ../DEVELOPMENT.md
[pyproject.toml]: ../pyproject.toml
