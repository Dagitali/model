# policy.mk
# .make
#
# Copyright © 2026 Dagitali LLC. All rights reserved.
#
# Shared repository-policy entry points with consumer-selected command dispatch.
#
# Responsibilities
# - Expose self-checks, commit checks, documentation, and action-pin checks.
#
# Maintainer Notes
# - Configure PROJECT_TOOLS_COMMAND before inclusion to select the policy CLI.
# - Keep the literal guardrails target in the root Makefile for Popo.
# - Never choose a default goal, install tools, or modify hosted settings.

# SECTION: VARIABLES

PROJECT_TOOLS_COMMAND ?= popo
PRE_COMMIT_CHECK_TARGETS ?= self-check

# !SECTION

# SECTION: PHONY TARGETS

##@ Quality

.PHONY: check-pre-commit
check-pre-commit: $(PRE_COMMIT_CHECK_TARGETS) ## Run configured local pre-commit checks
	@test -n "$(strip $(PRE_COMMIT_CHECK_TARGETS))" || (echo "PRE_COMMIT_CHECK_TARGETS must select repository checks" >&2; exit 2)

.PHONY: check-upstream-manifests
check-upstream-manifests: ## Validate configured upstream provenance and copied bytes
	@$(PROJECT_TOOLS_COMMAND) check-upstream-manifests

.PHONY: github-actions-pins
github-actions-pins: ## Verify remote GitHub Actions use immutable commits
	@$(PROJECT_TOOLS_COMMAND) check-github-actions-pins

# Hosted inspection is an explicit read-only operation, never a routine dependency.
.PHONY: hosted-audit
hosted-audit: ## Audit configured GitHub settings (opt-in, read-only; requires gh)
	@$(PROJECT_TOOLS_COMMAND) audit-github-settings $(HOSTED_AUDIT_ARGS)

.PHONY: self-check
self-check: guardrails ## Run the configured repository self-check

##@ Documentation

.PHONY: docs-markdown
docs-markdown: ## Check Markdown links and anchors
	@$(PROJECT_TOOLS_COMMAND) check-docs

# !SECTION
