# Makefile
# MODEL
#
# Copyright © 2026 Dagitali LLC. All rights reserved.
#
# Facilitates automation for local development environments.
#
# Responsibilities
# - Automate common local setup, quality, testing, and packaging workflows.
# - Provide stable, discoverable entry points shared by contributors and CI.
#
# Maintainer Notes
# - Keep common target names consistent when their behavior is equivalent.
# - Keep project-specific commands and variables clearly labeled so reusable
#   conventions can be extracted without coupling projects.
# - Prefer overridable variables for paths, interpreters, and outputs.
# - Use the locked uv environment even when Git runs outside an active shell.
# - Support POSIX and Windows virtual environments. Recipes use sh and awk.
# - Preserve the default setup target and combined lint/format validation.
# - Distribution tests use the same Python, Node, and VSIX artifacts built
#   in PYTHON_DIST_DIR (dist/ by default).
# - No target publishes packages, deploys resources, or deletes build output.
# - Environment setup is explicit. Never replace an existing environment.
#
# References
# - GNU Make documentation:
#   https://www.gnu.org/software/make/manual/make.html
# - GNU Make conventions:
#   https://www.gnu.org/prep/standards/html_node/Makefile-Conventions.html
#
# Common Flows
# $ make help
# $ make venv
# $ make install
# $ make setup
# $ make dev PY=python3.13
# $ make show-venv
# $ make check
# $ make test
# $ make test-host
# $ make docs-markdown
# $ make records
# $ make test-distribution
# $ make check-release

# SECTION: VARIABLES

### Make ###

# Native Windows Make needs a POSIX shell on PATH (for example, Git Bash).
ifeq ($(OS),Windows_NT)
SHELL := sh
else
# GNU Make 3.81 can bypass the exported PATH for simple commands.
SHELL := /usr/bin/env sh
endif

DEFAULT_TARGET ?= setup
CHECK_TARGETS ?= guardrails lint typecheck records conformance test
BUILD_TARGETS ?= dist
FORMAT_TARGETS ?= format-python
FORMAT_CHECK_TARGETS ?= format-python-check
LINT_TARGETS ?= lint-python
FIX_TARGETS ?= fix-python
HELP_TARGET_WIDTH ?= 22

### Project ###

# Use the installed Popo CLI and the same profile as the guardrails hook.
PROJECT_TOOLS_COMMAND ?= popo
SELF_CHECK_COMMAND ?= $(PROJECT_TOOLS_COMMAND) check-all --profile guardrails
TESTS_DIR ?= tests
RELEASE_VERSION ?=
export RELEASE_TAG
HOSTED_AUDIT_ARGS ?=
NPM ?= npm
PRE_COMMIT_CHECK_TARGETS ?= lint typecheck
HOOK_INSTALL_ARGS ?= --hook-type pre-commit --hook-type pre-push

### Python ###

# Match the locked quality group's Python range. Runtime metadata has no ceiling.
MINIMUM_PYTHON_VERSION ?= 3.13
MAXIMUM_PYTHON_VERSION ?= 3.15
MYPY ?= $(PYTHON) -m mypy
PYTHON_BUILD ?= $(UV_COMMAND) build
PYTHON_FORMAT_PATHS ?= .
PYTHON_DIST_DIR ?= dist

### Installation ###

# Keep previously installed contributor tools when installing the runtime.
RUNTIME_INSTALL_ARGS ?= --no-default-groups --inexact
DEV_INSTALL_ARGS ?= --group quality

### Packaging (Python, Node and VSIX) ###

# Share the output directory with the VSIX builder and release verifier.
export PYTHON_DIST_DIR
DIST_BUILD_COMMAND ?= $(PYTHON_BUILD) --out-dir "$(PYTHON_DIST_DIR)"
DIST_CHECK_COMMAND ?= $(PYTHON) tools/verify_release.py

### Testing ###

# Forward pytest options to the default and focused source suites.
TEST_ARGS ?=
UNIT_TEST_PATH ?= $(TESTS_DIR)/unit
UNIT_TEST_ARGS ?= $(TEST_ARGS)
INTEGRATION_TEST_PATH ?= $(TESTS_DIR)/integration
INTEGRATION_TEST_ARGS ?= $(TEST_ARGS)
REPOSITORY_TEST_PATH ?= $(TESTS_DIR)/meta
REPOSITORY_TEST_ARGS ?= $(TEST_ARGS)
INSTALLATION_TEST_PATH ?= $(TESTS_DIR)/e2e

# Host regressions remain separate from artifact and clean-install tests.
# Let pytest use the discovery paths in pyproject.toml unless overridden.
HOST_TEST_ARGS ?=
HOST_TEST_PATHS ?=

include .make/common.mk .make/python.mk .make/policy.mk

# !SECTION

# SECTION: PHONY TARGETS

##@ Utilities

.PHONY: install
install: venv ## Install runtime dependencies in the managed environment
	$(UV_SYNC) $(RUNTIME_INSTALL_ARGS)
	$(UV_COMMAND) pip check --python "$(VENV_PATH)"

##@ Quality

# Requires authenticated gh access. Keep live checks outside the offline gates.
.PHONY: audit-github-settings
audit-github-settings: ## Compare GitHub settings with the public repository policy
	$(PROJECT_TOOLS_COMMAND) audit-github-settings --root .

# Optional local review. Never print matching credentials in audit output.
.PHONY: audit-secrets
audit-secrets: ## Scan staged changes and reachable Git history with Gitleaks
	gitleaks git --staged --redact=100 --no-banner .
	gitleaks git --log-opts="--all -m" --redact=100 --no-banner .

# Check the configuration before installing hooks or running them manually.
hooks: check-hook-pins

.PHONY: check-hook-pins
check-hook-pins: ## Validate pre-commit configuration and immutable revisions
	$(PYTHON) -m pre_commit validate-config
	$(PYTEST) -q tests/meta/repository/test_m_automation.py::TestAutomation::test_hook_pins

.PHONY: check-model-headers
check-model-headers: ## Check the format version in tracked MODEL files
	$(PYTEST) tests/meta/repository/test_m_conformance.py::TestConformance::test_public_headers

# Popo checks this literal target and command against the hook and CI.
.PHONY: guardrails
## Run the repository guardrails profile
guardrails:
	popo check-all --profile guardrails

.PHONY: check-pre-push
check-pre-push: check ## Run the local pre-push checks

.PHONY: types
types: ## Check Python types using pyproject.toml
	$(MYPY)

.PHONY: typecheck
typecheck: types ## Check the strict module set and typed SDK client
	$(MYPY) "$(INSTALLATION_TEST_PATH)/test_e_typed_client.py"

.PHONY: type-audit
type-audit: ## Report remaining package-wide typing errors
	$(MYPY) -p modellang_core

.PHONY: dependency-policy
dependency-policy: ## Verify runtime dependencies match package metadata
	$(PROJECT_TOOLS_COMMAND) check-dependency-boundaries

.PHONY: python-policy
python-policy: ## Verify the repository-wide supported Python version policy
	$(PROJECT_TOOLS_COMMAND) check-python-policy

# MODEL also accepts release candidates and checks the matching release notes.
.PHONY: release-changelog
release-changelog: ## Verify a dated changelog section (RELEASE_VERSION=x.y.z)
	@test -n "$(strip $(RELEASE_VERSION))" || \
		(echo "RELEASE_VERSION is required" >&2; exit 2)
	$(PYTHON) tools/release_policy.py records --release-version "$(RELEASE_VERSION)"

.PHONY: check-python-source
check-python-source: ## Check Python source conventions
	$(PROJECT_TOOLS_COMMAND) check-python-source

.PHONY: check-required-files
check-required-files: ## Verify required repository files
	$(PROJECT_TOOLS_COMMAND) check-required-files

.PHONY: workflows
workflows: ## Run actionlint through Popo
	$(PROJECT_TOOLS_COMMAND) check-actionlint

.PHONY: check-file-headers
check-file-headers: ## Check Python and Markdown file headers
	$(PYTEST) tests/meta/repository/test_m_python_policy.py::TestPythonPolicy::test_headers \
		tests/meta/repository/test_m_documentation.py::TestMarkdownHeader

.PHONY: docs
docs: docs-markdown ## Check Markdown, release indexes, inventories, and MODEL examples
	$(PYTEST) tests/meta/repository/test_m_documentation.py

.PHONY: records
records: ## Check release records, source versions and optional RELEASE_TAG
	$(PYTHON) -B tools/release_policy.py records --runtime

.PHONY: conformance
conformance: ## Verify grammar, compatibility and SDK conformance
	$(PYTHON) tools/conformance.py

.PHONY: check-all
check-all: check workflows check-release ## Run offline, workflow and distribution checks

##@ Testing

.PHONY: test
test: ## Run the default regression suite
	$(PYTEST) $(TEST_ARGS)

.PHONY: test-distribution
test-distribution: build ## Build distributions and verify contents and metadata

.PHONY: test-full
test-full: test test-distribution test-installation ## Run all available test suites

.PHONY: test-installation
test-installation: test-e2e ## Build and smoke-test wheel and sdist in clean environments

.PHONY: test-integration
test-integration: ## Run SDK and cross-component tests
	$(PYTEST) "$(INTEGRATION_TEST_PATH)" $(INTEGRATION_TEST_ARGS)

.PHONY: test-meta
test-meta: ## Check repository policies and public contracts
	$(PYTEST) "$(REPOSITORY_TEST_PATH)" $(REPOSITORY_TEST_ARGS)

.PHONY: test-repository
test-repository: test-meta ## Run deterministic repository structure and policy meta-tests

.PHONY: test-unit
test-unit: ## Run isolated language tests
	$(PYTEST) "$(UNIT_TEST_PATH)" $(UNIT_TEST_ARGS)

.PHONY: test-e2e
test-e2e: test-distribution ## Test installed distributions and type-check the SDK client
	$(PYTEST) "$(INSTALLATION_TEST_PATH)"

.PHONY: coverage
coverage: ## Run the full source suite with branch measurement
	$(COVERAGE) run -m pytest $(TEST_ARGS)
	$(COVERAGE) report

##@ Packaging

.PHONY: dist
dist: ## Build and verify Python archives, Node SDK and VSIX
	$(DIST_BUILD_COMMAND)
	$(NPM) pack ./sdk/node --ignore-scripts --pack-destination "$(PYTHON_DIST_DIR)"
	$(PYTHON) tools/build_vsix.py
	$(DIST_CHECK_COMMAND)

.PHONY: check-release
check-release: records test-e2e ## Validate release records and installed distributions

# !SECTION
