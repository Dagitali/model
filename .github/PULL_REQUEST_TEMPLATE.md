## Scope

What changes for MODEL users or maintainers? Link the issue, if any.

## GitFlow and compatibility

- [ ] The base is `develop` for ordinary work. Only same-repository release or hotfix branches target `main`.
- [ ] I checked the effect on ontology dialects, proof outcomes, the CLI and SDK v1.
- [ ] I updated the relevant documentation, tests and release records.

## Evidence

List commands and results. Identify checks still pending or inapplicable. For a changed reasoning rule, include a minimal example and expected verdict. For delivery changes, identify the trigger, environment and permissions.

## Rollback and deployment

Describe recovery and any migration. Merging to `develop` triggers TestPyPI delivery once CD is present. A PR does not authorize a release tag or production upload.
