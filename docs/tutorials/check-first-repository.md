<!--
check-first-repository.md
model/docs/tutorials

Copyright © 2026 Dagitali LLC.  All rights reserved.

First Popo check with deliberate Markdown link failures and recovery.

Maintainer Notes
- Verify the example and exit statuses with MODEL's locked Popo revision.
- Keep the failing example outside the repository.
- Check both reported line numbers after editing the sample files.
- Verify check limitations against the installed CLI.
-->

# Check a First Repository

Use MODEL's copy of Popo to diagnose two broken links.  One points to a heading in the same file.
The other points to a heading in a second file.  Run the commands in order in one POSIX shell,
starting at the MODEL repository root.  The exercise uses a temporary folder and needs no Git
history or Python project metadata there.

- [Install Popo](#install-popo)
- [Prepare the Files](#prepare-the-files)
- [Run the Check](#run-the-check)
- [Observe and Fix a Failure](#observe-and-fix-a-failure)
- [Choose the Next Check](#choose-the-next-check)

## Install Popo

Use Python 3.13 or 3.14 for the quality group.  Skip `make setup` if you already ran it.  Setup can
download dependencies.  The Markdown check reads local files only.

```sh
make setup
. .venv/bin/activate
popo --version
popo check-docs --help
```

## Prepare the Files

Create a temporary directory and write two files.  Keep the blank lines so the line numbers
match the diagnostics below.  The shell stays in the MODEL checkout.

```sh
guide=$(mktemp -d) &&
printf '%s\n' '# Example' '' '- [First Proof](#first-proof)' '' '## First Proof' '' \
  'Read the [Guide](guide.md#overview).' > "$guide/README.md" &&
printf '%s\n' '# Overview' '' 'Check the first proof.' > "$guide/guide.md"
```

In `README.md`, line 3 links to the heading on line 5.  Line 7 links to the first heading in
`guide.md`.

## Run the Check

```sh
popo check-docs --root "$guide"
```

Expect `PASS: local Markdown links are valid` and exit status `0`.  The explicit root selects the
temporary directory.  Keep the quotes around `$guide` for paths containing spaces.

Popo also checks local image paths and destinations in single-line reference definitions.  It
reports missing definitions for full references such as `[Guide][intro]` and collapsed references
such as `[Guide][]`.  A shortcut such as `[Guide]` can pass without a definition.  Review shortcut
links in the rendered document and check external URLs separately.

## Observe and Fix a Failure

Rename both headings and leave the links unchanged.  The last command should fail.

```sh
printf '%s\n' '# Example' '' '- [First Proof](#first-proof)' '' '## Updated Proof' '' \
  'Read the [Guide](guide.md#overview).' > "${guide:?}/README.md"
printf '%s\n' '# Introduction' '' 'Check the first proof.' > "$guide/guide.md"
popo check-docs --root "$guide"
```

Popo exits with status `1`.  Both diagnostics identify the file and line containing the link, even
when the missing heading belongs to another file.

| Diagnostic after the directory path | Where to look |
| --- | --- |
| `README.md:3: anchor does not exist: #first-proof` | The renamed heading in `README.md` |
| `README.md:7: anchor does not exist: guide.md#overview` | The renamed heading in `guide.md` |

Update both destinations in `README.md`.  Match the contents label to the new heading, but keep the
descriptive link text `Guide` in the paragraph.

```sh
printf '%s\n' '# Example' '' '- [Updated Proof](#updated-proof)' '' '## Updated Proof' '' \
  'Read the [Guide](guide.md#introduction).' > "${guide:?}/README.md"
popo check-docs --root "$guide"
```

Expect the original success message and exit status `0`.  Popo leaves both files unchanged.  You can
discard the temporary directory after the exercise.

## Choose the Next Check

Run `make docs` in MODEL to check the actual guides.  Compare the [file policy settings] with the
temporary folder, which used Popo’s defaults.  MODEL also checks [file headers], Title Case, and the
visible text of contents entries.  A heading inside a fenced example creates no anchor.  If the
pre-commit hook still fails, run `make guardrails` and follow the [diagnostic steps].

For a CI failure, start with the [repository runbook].  The [incident response guide] covers
failures across jobs.  For a first contribution, start with [Developer onboarding], then follow
[development] to run MODEL’s local checks.

[development]: ../../README.md#development
[file policy settings]: ../CONFIGURATION.md#file-policy-settings
[file headers]: ../file-policies.md#markdown-headers-and-titles
[diagnostic steps]: ../guardrails.md#inspection-and-results
[repository runbook]: ../runbooks/README.md#a-repository-check-fails
[Developer onboarding]: https://github.com/Dagitali/engineering/blob/main/development/onboarding.md
[Incident response guide]: https://github.com/Dagitali/engineering/blob/main/runbooks/repository-ci-incident.md
