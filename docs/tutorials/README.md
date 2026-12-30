<!--
README.md
model/docs/tutorials

Copyright © 2026 Dagitali LLC.  All rights reserved.

End-to-end learning paths for MODEL users and repository contributors.

Maintainer Notes
- Keep tutorials reproducible and separate from contributor setup.
- State prerequisites, expected outcomes, and check limitations.
- Verify example paths and distinguish file creation from read-only checks.
-->

# Tutorials

Follow the [installation instructions], then try the [CLI quickstart] from any directory.  The first
tutorial needs only the installed Python package.  For examples that use files under `examples/`,
run commands from the repository root.  See the [configuration reference] to select a different
interpreter or editor path.

- [Prove Your First Ontology] shows how to inspect two proofs and use Python to find all objects
  known to be outside the class of circles.  The query returns `Tile`.
- [Try the Three-Package Lesson] builds and installs a local package.  Look for the proof that S is
  a polygon using rules imported from geometry.
- [Construct a Proof] walks through two geometry claims.  Export the certificate to a new file and
  replay it with the standalone verifier.
- [MODEL SDK v1] compares Python and Node.js calls.  Both clients should return `DISPROVED` for the
  circle question.

For repository contributors, [Check a First Repository] uses the quality tools installed by
`make setup`.  Rename headings in two temporary files, diagnose a broken contents link and a broken
link between files, then verify both repairs with `popo check-docs`.  The checker leaves the files
unchanged.  See [Markdown Discovery] for the additional checks that apply once Git tracks a guide in
MODEL.

[installation instructions]: ../../README.md#installation
[CLI quickstart]: ../../README.md#quickstart
[MODEL SDK v1]: ../../SDK.md
[configuration reference]: ../CONFIGURATION.md
[Try the Three-Package Lesson]: ../distribution/README.md#try-the-three-package-lesson
[Markdown Discovery]: ../file-policies.md#markdown-discovery
[Construct a Proof]: ../interactive/construction.md
[Check a First Repository]: check-first-repository.md
[Prove Your First Ontology]: first-ontology.md
