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
# - Distribution tests use the same Python, Node and VSIX artifacts built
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
# $ make release-changelog RELEASE_VERSION=0.1.0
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

# Keep unittest as the default runner during the pytest migration.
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

.PHONY: check-model-headers
check-model-headers: ## Check the format version in tracked MODEL files
	$(PYTHON) -m unittest tests.test_conformance.ConformanceTests.test_public_headers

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
	$(PYTHON) -m unittest tests.meta.repository.test_m_python_policy.PythonPolicyTests.test_headers \
		tests.meta.repository.test_m_documentation.MarkdownHeaderTests

.PHONY: docs
docs: docs-markdown ## Check Markdown links, headers and contents labels
	$(PYTHON) -m unittest tests.meta.repository.test_m_documentation

.PHONY: records
records: ## Verify release records
	$(PYTHON) tools/release_policy.py records

.PHONY: conformance
conformance: ## Verify grammar, compatibility and SDK conformance
	$(PYTHON) tools/conformance.py

.PHONY: check-all
check-all: check workflows check-release ## Run offline, workflow and distribution checks

##@ Testing

.PHONY: test
test: ## Run the default regression suite
	$(PYTHON) -m unittest discover $(TEST_ARGS)

.PHONY: test-distribution
test-distribution: build ## Build distributions and verify contents and metadata

.PHONY: test-full
test-full: test test-distribution test-installation ## Run all available test suites

.PHONY: test-installation
test-installation: test-e2e ## Build and smoke-test wheel and sdist in clean environments

# Include the top-level regressions that have not moved into suite packages.
.PHONY: test-integration
test-integration: ## Run SDK and cross-component tests
	$(PYTHON) -m unittest discover -s "$(INTEGRATION_TEST_PATH)" -t . $(INTEGRATION_TEST_ARGS)
	$(PYTHON) -m unittest tests.test_sdk tests.test_editor tests.test_database tests.test_packages $(INTEGRATION_TEST_ARGS)

.PHONY: test-meta
test-meta: ## Check repository policies and public contracts
	$(PYTHON) -m unittest discover -s "$(REPOSITORY_TEST_PATH)" -t . $(REPOSITORY_TEST_ARGS)
	$(PYTHON) -m unittest tests.test_delivery $(REPOSITORY_TEST_ARGS)

.PHONY: test-repository
test-repository: test-meta ## Run deterministic repository structure and policy meta-tests

.PHONY: test-unit
test-unit: ## Run isolated language tests
	$(PYTHON) -m unittest discover -s "$(UNIT_TEST_PATH)" -t . $(UNIT_TEST_ARGS)
	$(PYTHON) -m unittest tests.test_model tests.test_native tests.test_formulas $(UNIT_TEST_ARGS)

.PHONY: test-e2e
test-e2e: test-distribution ## Test installed distributions and type-check the SDK client
	$(PYTHON) tools/test_dist.py "$(PYTHON_DIST_DIR)" --check-types

.PHONY: coverage
coverage: ## Run the full source suite with branch measurement
	$(COVERAGE) run -m unittest discover $(TEST_ARGS)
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
