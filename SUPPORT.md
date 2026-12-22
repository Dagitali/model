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

See the [manual] for the CLI and the [API guide] for the Python SDK.  The [compatibility policy]
covers file dialects, proof outcomes and SDK contracts.

### Supported Versions

Run `model --version` and `model self-test` to check your installation.  Compare the result with the
[release notes].  The [workflow map] lists the Python versions and operating systems tested in CI.

## Where to Get Help

- Start with the [README] and [documentation index].
- Use the [issue forms] for bugs and feature requests.
- Follow the [security policy] for suspected vulnerabilities.
- Follow the [Code of Conduct] in community spaces.

## What to Include

Include the exact command, version, platform, smallest shareable input, expected outcome and
actual output.  For a proof, include the assumptions and the verdict you expected.  Remove
credentials, private paths and confidential input before posting.

## Maintenance Expectations

The [compatibility policy] distinguishes release candidates from stable releases.  See
[maintenance and disclosure] for security reports.

[release notes]: CHANGELOG.md
[workflow map]: CI-CD-WORKFLOWS.md
[Code of Conduct]: CODE_OF_CONDUCT.md
[compatibility policy]: COMPATIBILITY.md
[manual]: MANUAL.md
[README]: README.md
[security policy]: SECURITY.md
[maintenance and disclosure]: SECURITY.md#maintenance-and-disclosure
[documentation index]: docs/README.md
[API guide]: docs/api/README.md
[issue forms]: https://github.com/Dagitali/model/issues/new/choose
