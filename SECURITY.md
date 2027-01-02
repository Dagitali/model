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

Use GitHub’s [private reporting form] when available.  If you cannot access the form, ask a
maintainer for a private channel.  A public request should say only that you need a confidential way
to contact the maintainers.  Keep the affected component, reproduction steps, and evidence out of
public issues, pull requests, and workflow logs.

If a credential was exposed, revoke or rotate it through its provider.  Omit the value from your
report.  Use the [support guide] for routine troubleshooting with sanitized examples.

## What to Include

Include the affected version or revision, operating system, exact command, impact, and a sanitized
minimal example.  Describe relevant settings, which inputs the process could access, and any known
mitigation.  Remove credentials, proprietary ontologies, private paths, and identifying information.
Share sensitive evidence only through the agreed private channel.

## Security Model

A proof result describes a claim under stated assumptions.  It provides no assurance about the
safety of an executable adapter or dependency.  See [trust boundaries] for the scope of proof
verification and the [workflow map] for dependency audits, package inventories, and publication
permissions.

## Consumer Responsibilities

Treat third-party projects, adapters, solver inputs, and editor workspaces as untrusted.  Review
dependencies before installation.  Run unfamiliar inputs with limited permissions and resource
limits.

Keep [reasoning services] local.  A REST token authorizes all operations on one listener.  Use
separate servers for different trust groups.  Keep MCP pipes private to the launching client.  Do
not proxy these interfaces to the public Internet.  Worker deadlines and input limits leave memory
isolation to the host.

For third-party dictionaries, obtain approved digests or publisher keys independently.  Keep your
[dictionary policy] outside the project you are checking.  Set `MODEL_TRUST_FILE` before
synchronizing dependencies or verifying a certificate against source.  A successful standalone
replay checks the derivation under its embedded premises and leaves publisher identity unchecked.

## Maintenance and Disclosure

Coordinate disclosure and mitigation with maintainers.  Follow the [community standards] when
reporting issues.  See [compatibility] for interface guarantees and the [release policy] and
[publication controls] for delivery safeguards.  No fixed response or backport window is promised.

[trust boundaries]: ARCHITECTURE.md#trust-boundaries
[workflow map]: CI-CD-WORKFLOWS.md
[compatibility]: COMPATIBILITY.md
[community standards]: CONTRIBUTING.md#community-standards
[release policy]: CONTRIBUTING.md#release-policy
[reasoning services]: SDK.md#bounded-reasoning-services
[support guide]: SUPPORT.md
[dictionary policy]: docs/distribution/README.md#verify-dictionary-provenance
[publication controls]: docs/publishing.md
[private reporting form]: https://github.com/Dagitali/model/security/advisories/new
