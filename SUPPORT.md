<!--
SUPPORT.md
model

Copyright © 2026 Dagitali LLC.  All rights reserved.

Help channels, supported interfaces, and maintenance expectations.

Maintainer Notes
- Keep claims grounded in repository sources and preserve consumer-owned policy.
- Link to detailed guidance rather than maintaining competing copies.
-->

# Support

- [Support Boundary](#support-boundary)
  - [Supported Surface](#supported-surface)
  - [Supported Versions](#supported-versions)
- [Where to Get Help](#where-to-get-help)
- [What to Include](#what-to-include)
- [Maintenance Expectations](#maintenance-expectations)

## Support Boundary

### Supported Surface

See the [manual] for the CLI, the [API guide] for Python calls and the [SDK guide] for the versioned
protocol.  Use documented result fields and status codes for automation.  The [compatibility policy]
covers file dialects, proof outcomes and SDK contracts.  Private helpers, exact diagnostic wording
and proof step order can change.

### Supported Versions

Run `model --version` and `model self-test` to check your installation.  Compare the result with the
notes for your version in the [release archive].  See the [changelog] for later changes.

The [package metadata] declares the supported Python versions and dependency ranges.  The
[workflow map] lists the Python versions and operating systems tested in CI.  See
[Maintenance Expectations](#maintenance-expectations) for how the release stage affects support.

## Where to Get Help

- Start with the [README] and [documentation index].
- For environment and installation issues, see [Python and repository tooling lessons].
- Use the [issue forms] for reproducible bugs and feature requests.  See [ways to contribute]
  to propose a fix or improve a guide.
- Follow the [security policy] for suspected vulnerabilities.
- Follow the [Code of Conduct] in community spaces.

Before posting, remove credentials, personal information, private paths and confidential inputs from
examples, diagnostics and logs.

## What to Include

Choose **MODEL Defect** from the [issue forms].  State whether you used a checkout, wheel or source
distribution.  For a checkout, include the commit.

| Field | Details to include |
| --- | --- |
| MODEL, Python and OS Versions | Output of `model --version`, Python version, operating system and installation method |
| Minimal Ontology and Reproduction Steps | Smallest shareable input, dialect header, relevant imports and exact commands |
| Expected and Actual Results | Expected outcome and actual output or diagnostic.  For proofs, include assumptions, expected verdict and proof output. |

For installation or editor issues, use the [configuration reference] to identify the active
interpreter and CLI.  Compare the executable selected by the [editor settings] with the one in your
shell.  Report the versions and whether the problem also occurs with a saved file in the CLI.

For a feature request, choose **MODEL Enhancement**.  Give an example command or syntax, the result
you expect and how the change would affect existing dialects, CLI users and SDK callers.

## Maintenance Expectations

The first 1.0 release candidate is for validation.  The [version boundaries] describe which
guarantees take effect with stable 1.0.0.  Review the [release policy] for the steps between
validation and publication.  See [maintenance and disclosure] for security reports.

[changelog]: CHANGELOG.md
[workflow map]: CI-CD-WORKFLOWS.md
[Code of Conduct]: CODE_OF_CONDUCT.md
[compatibility policy]: COMPATIBILITY.md
[version boundaries]: COMPATIBILITY.md#version-boundaries
[release policy]: CONTRIBUTING.md#release-policy
[ways to contribute]: CONTRIBUTING.md#ways-to-contribute
[editor settings]: EDITOR.md#set-up-the-tools
[manual]: MANUAL.md
[README]: README.md
[SDK guide]: SDK.md#interface-guarantees
[security policy]: SECURITY.md
[maintenance and disclosure]: SECURITY.md#maintenance-and-disclosure
[configuration reference]: docs/CONFIGURATION.md#configuration-sources
[documentation index]: docs/README.md
[API guide]: docs/api/README.md
[release archive]: docs/releases/README.md
[Python and repository tooling lessons]: https://github.com/Dagitali/engineering/blob/main/learnings/python-and-repository-tooling.md
[issue forms]: https://github.com/Dagitali/model/issues/new/choose
[package metadata]: pyproject.toml
