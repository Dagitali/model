<!--
check-first-repository.md
model/docs/tutorials

Copyright © 2026 Dagitali LLC.  All rights reserved.

First Popo check with a deliberate Markdown anchor failure and recovery.

Maintainer Notes
- Verify the example and exit statuses with MODEL's locked Popo revision.
- Keep the failing example outside the repository.
-->

# Check a First Repository

Use MODEL's copy of Popo to diagnose a broken contents link.  Run the commands in one POSIX shell,
starting at the repository root.  The exercise writes one file in a temporary directory.

- [Install Popo](#install-popo)
- [Prepare the Files](#prepare-the-files)
- [Run the Check](#run-the-check)
- [Observe and Fix a Failure](#observe-and-fix-a-failure)
- [Choose the Next Check](#choose-the-next-check)

## Install Popo

Use Python 3.13 or 3.14 for the quality group.  The first setup can download dependencies.  If you
already ran `make setup`, skip the first command.

```sh
make setup
. .venv/bin/activate
popo --version
```

## Prepare the Files

Create a temporary directory and write a small guide.  The link on line 3 points to the heading on
line 5.  The shell stays in the MODEL checkout.

```sh
guide=$(mktemp -d) &&
printf '%s\n' '# Example' '' '- [First Proof](#first-proof)' '' '## First Proof' > "$guide/README.md"
```

## Run the Check

```sh
popo check-docs --root "$guide"
```

Expect `PASS: local Markdown links are valid` and exit status 0.  The explicit root selects the
temporary directory, which has no Git history or MODEL configuration.

## Observe and Fix a Failure

Rename the heading while leaving the link unchanged.  Run the check again.

```sh
printf '%s\n' '# Example' '' '- [First Proof](#first-proof)' '' '## Updated Proof' > "$guide/README.md"
popo check-docs --root "$guide"
```

Popo exits with status 1 and reports `README.md:3: anchor does not exist: #first-proof`.  The line
number identifies the link.  Update both the destination and the visible label.

```sh
printf '%s\n' '# Example' '' '- [Updated Proof](#updated-proof)' '' '## Updated Proof' > "$guide/README.md"
popo check-docs --root "$guide"
```

The check should pass again.  You can discard the temporary directory after the exercise.

## Choose the Next Check

Run `make docs` in MODEL to check the actual guides.  Compare the [file policy settings] with the
temporary guide, which used Popo’s defaults.  MODEL also checks [file headers], Title Case and the
visible text of contents entries.  A heading inside a fenced example creates no anchor.  If the
pre-commit hook still fails, run `make guardrails` and follow the [diagnostic steps].

See [development] for the full set of local checks.

[development]: ../../README.md#development
[file policy settings]: ../CONFIGURATION.md#file-policy-settings
[file headers]: ../file-policies.md#markdown-headers-and-titles
[diagnostic steps]: ../guardrails.md#inspection-and-results
