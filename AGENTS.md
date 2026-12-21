# Working on MODEL

Read [CONTRIBUTING.md](CONTRIBUTING.md) and inspect `git status --short` before editing.  Preserve
unrelated work.  Keep generated bundles, archives and locks in sync with their sources.  Do not
stage, commit, push, tag or publish without authorization.

## Boundaries

- Follow [the change impact map](docs/architecture/change-impact-map.md) to select tests.  Preserve
  language headers, proof outcomes, diagnostic locations and SDK v1 contracts.
- Keep the standalone proof kernel independent of the installed package.  Treat solver uncertainty
  as uncertainty.  Add a counterexample or an inconclusive case for reasoning changes.
- Keep the distribution name `modellang-core`, import `modellang_core` and CLI `model` distinct.
  Edit runtime ranges in `pyproject.toml`, mirror them in `requirements.txt` and refresh `uv.lock`.
- Preserve Python 3.10 support.  Use Ruff for import order and formatting.  Edit
  `editors/vscode/client.js` before regenerating the extension bundle.
- Keep CI actions pinned to full SHAs and publication credentials confined to CD upload jobs.  Never
  put credentials, private inputs or unredacted logs in examples or reports.

## Verification

Run `make setup` and `make check` from the repository root.  For workflow changes run
`make workflows` with actionlint installed.  For packaging changes run `make build` and
`.venv/bin/python tools/test_dist.py dist` with a fresh output directory.  See
[development](DEVELOPMENT.md) for the editor and optional Lean checks.

Update examples, public documentation and the unreleased changelog when behavior changes.  Summarize
the change, checks run, skipped checks and remaining compatibility risks.
