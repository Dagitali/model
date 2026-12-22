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
# - Configure PROJECT_TOOLS_COMMAND before inclusion to select a bounded runner.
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

.PHONY: github-actions-pins
github-actions-pins: ## Verify remote GitHub Actions use immutable commits
	@$(PROJECT_TOOLS_COMMAND) check-github-actions-pins

.PHONY: self-check
self-check: guardrails ## Run the configured repository self-check

.PHONY: dependency-policy
dependency-policy: ## Verify runtime dependencies match package metadata
	$(PROJECT_TOOLS_COMMAND) check-dependency-boundaries

.PHONY: python-policy
python-policy: ## Verify the repository-wide supported Python version policy
	$(PROJECT_TOOLS_COMMAND) check-python-policy

.PHONY: check-python-source
check-python-source: ## Check Python source conventions
	$(PROJECT_TOOLS_COMMAND) check-python-source

.PHONY: check-required-files
check-required-files: ## Verify required repository files
	$(PROJECT_TOOLS_COMMAND) check-required-files

.PHONY: workflows
workflows: ## Run actionlint through Popo
	$(PROJECT_TOOLS_COMMAND) check-actionlint

##@ Documentation

.PHONY: docs-markdown
docs-markdown: ## Check Markdown links and anchors
	@$(PROJECT_TOOLS_COMMAND) check-docs

# !SECTION
