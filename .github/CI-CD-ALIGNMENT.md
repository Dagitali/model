# Popo alignment

Based on Dagitali/popo v0.25.1.  The source and deployment responsibilities follow Popo's GitFlow
model.  MODEL uses its own locked uv environment, standard-library test runner, Python package
metadata, SDK fixtures and editor extension.

- The local [setup action](actions/setup-python-project/action.yml) selects an interpreter, freezes
  dependency resolution and optionally installs the project.  Third-party actions use immutable
  commit IDs.
- [PR Gates](workflows/pr.yml) checks release records starting with the first repository candidate.
  MODEL enforces the suggested same-repository release and hotfix route into main by default.
- [CI](workflows/ci.yml) retains MODEL's supported matrix and editor tests.  Locked runtime checks
  replace Popo-specific requirements and Make targets.  Disposable installations test both Python
  formats independently.
- [Dependabot](dependabot.yml) targets develop for Actions, uv and the bundled editor client.  The
  pre-commit ecosystem covers shared hooks.  Review dependency changes against the lockfiles.
- [Release categories](release.yml) and [ownership](CODEOWNERS) follow Popo.  Local issue forms and
  a PR template add MODEL-specific reproduction and proof fields to Dagitali's generic review
  guidance.
- [CD](workflows/cd.yml) uses separate build and publication jobs.  The static project version is
  adapted only for ephemeral development builds.  See [deployment routes](../docs/publishing.md).

The [guardrails profile](../docs/guardrails.md) runs Popo from the locked quality group.  MODEL uses
the same Make target in pre-commit, CI and PR checks.  The deployment, audit and SBOM jobs install
runtime dependencies only.  Python 3.10 remains the minimum.  The native release checker covers
release candidates and roadmap milestones.

Keep routing restrictions and publisher bindings under review.  This configuration does not modify
branch protections, grant package ownership or approve a merge.

The [source policy](../docs/python-style.md) adds strict checks in stages.  The artifact job checks
a typed client outside the source tree against both Python formats.  Scheduled security jobs audit
the runtime and quality dependencies independently.  The registry audit excludes Popo's own Git
installation and retains its registry dependencies.
