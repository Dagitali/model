# Popo alignment

Based on Dagitali/popo v0.25.1. The source and deployment responsibilities follow Popo's GitFlow model. MODEL uses its own locked uv environment, standard-library test runner, Python package metadata, SDK fixtures and editor extension.

- The local [setup action](actions/setup-python-project/action.yml) selects an interpreter, freezes dependency resolution and optionally installs the project. Third-party actions use immutable commit IDs.
- [PR Gates](workflows/pr.yml) checks release records starting with the first repository candidate. MODEL enforces the suggested same-repository release and hotfix route into main by default.
- [CI](workflows/ci.yml) retains MODEL's supported matrix and editor tests. Locked runtime checks replace Popo-specific requirements and Make targets. Disposable installations test both Python formats independently.
- [Dependabot](dependabot.yml) targets develop for Actions, uv and the bundled editor client. MODEL has no pre-commit package manifest. Review dependency changes against the lockfiles.
- [Release categories](release.yml) and [ownership](CODEOWNERS) follow Popo. Local issue forms and a PR template add MODEL-specific reproduction and proof fields to Dagitali's generic review guidance.
- [CD](workflows/cd.yml) uses separate build and publication jobs. The static project version is adapted only for ephemeral development builds. See [deployment routes](../docs/publishing.md).

Keep routing restrictions and publisher bindings under review. This configuration does not modify branch protections, grant package ownership or approve a merge.
