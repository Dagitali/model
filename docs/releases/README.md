# Release records

- [MODEL v1.0.0-rc.1](v1.0.0-rc.1.md)

Keep pending changes in [Unreleased](../../CHANGELOG.md#unreleased).  For each release, add a dated
changelog heading, update the latest delivered [roadmap](../../ROADMAP.md) milestone and create
`docs/releases/vVERSION.md` with the heading `# MODEL vVERSION`.  Include compatibility, migration
steps, evidence and known limitations.  Add the note to this index.

Run `make records`, `make check`, then `make build` in a clean checkout.  Run
`.venv/bin/python tools/test_dist.py dist` and check the SDK and editor tests.  Review
[delivery routes](../publishing.md) separately before any tag or publication.
