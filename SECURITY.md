<!--
SECURITY.md
model

Copyright © 2026 Dagitali LLC.  All rights reserved.

Private reporting guidance and trust boundaries for MODEL projects.

Maintainer Notes
- Keep claims grounded in repository sources and preserve consumer-owned policy.
- Link to detailed guidance rather than maintaining competing copies.
-->

# Security Policy

- [Reporting a Vulnerability](#reporting-a-vulnerability)
- [What to Include](#what-to-include)
- [Security Model](#security-model)
- [Consumer Responsibilities](#consumer-responsibilities)
- [Maintenance and Disclosure](#maintenance-and-disclosure)

## Reporting a Vulnerability

Report suspected vulnerabilities privately to the maintainers.  Use GitHub private vulnerability
reporting if available.  Otherwise ask for a private channel without disclosing sensitive details.
Keep exploit details and confidential evidence out of public issues and pull requests.

## What to Include

Include the affected revision, operating system, command, impact and a sanitized minimal example.
Remove credentials, proprietary ontologies, private paths and identifying information.

## Security Model

A proof result describes a claim under stated assumptions.  It provides no assurance about the
safety of an executable adapter or dependency.  See the [workflow map] for dependency audits,
package inventories and publication permissions.

## Consumer Responsibilities

Treat third-party projects, adapters, solver inputs and editor workspaces as untrusted.  Review
dependencies before installation.  Run unfamiliar inputs with limited permissions and resource
limits.

## Maintenance and Disclosure

Coordinate disclosure and mitigation with maintainers.  See [compatibility] and
[publication controls].  No fixed response or backport window is promised.

[workflow map]: CI-CD-WORKFLOWS.md
[compatibility]: COMPATIBILITY.md
[publication controls]: docs/publishing.md
