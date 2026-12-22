# python.mk
# .make
#
# Copyright © 2026 Dagitali LLC. All rights reserved.
#
# Reusable Python environment, style, and hook entry points.
#
# Responsibilities
# - Preserve explicit setup, environment reuse, and read-only check boundaries.
#
# Maintainer Notes
# - Include through the root Makefile after setting consumer defaults.
# - Keep project paths and verification composition in the root Makefile.
# - Never select the default goal, download includes, or publish artifacts.

# SECTION: VARIABLES

# Use the same environment for uv sync and Git hooks, including custom paths.
VENV_DIR := $(or $(UV_PROJECT_ENVIRONMENT),.venv)
VENV_ROOT := $(if $(or $(filter /%,$(firstword $(VENV_DIR))),$(findstring :/,$(VENV_DIR))),$(VENV_DIR),$(CURDIR)/$(VENV_DIR))
VENV_BIN := $(VENV_ROOT)/$(if $(filter Windows_NT,$(OS)),Scripts,bin)
export PATH := $(VENV_BIN):$(PATH)

UV ?= uv
PYTHON ?= python
MYPY ?= mypy
RUFF ?= ruff
COVERAGE ?= coverage
PRE_COMMIT ?= pre-commit
HOOK_INSTALL_ARGS ?=
PYTHON_FORMAT_PATHS ?= .
PYTHON_LINT_PATHS ?= $(PYTHON_FORMAT_PATHS)

# !SECTION

# SECTION: PHONY TARGETS

##@ Python Tooling

.PHONY: dev
dev: ## Install and verify locked development tools without installing hooks
	$(UV) sync --locked --group quality
	$(UV) pip check --python "$(VENV_DIR)"

.PHONY: fix-python
fix-python: ## Apply safe Ruff fixes to Python code
	$(RUFF) check --fix $(PYTHON_LINT_PATHS)

# Keep automatic formatting limited to import sorting and layout.
.PHONY: format-python
format-python: ## Sort imports and format Python code
	$(RUFF) check --select I --fix $(PYTHON_LINT_PATHS)
	$(RUFF) format $(PYTHON_FORMAT_PATHS)

.PHONY: format-python-check
format-python-check: ## Check Python formatting without edits
	$(RUFF) format --check $(PYTHON_FORMAT_PATHS)

.PHONY: hooks
hooks: ## Install optional Git hooks separately from setup
	$(PRE_COMMIT) install $(HOOK_INSTALL_ARGS)

.PHONY: lint-python
lint-python: ## Run Python lint and formatting checks
	$(RUFF) check $(PYTHON_LINT_PATHS)
	$(RUFF) format --check $(PYTHON_FORMAT_PATHS)

.PHONY: setup
setup: dev ## Alias for dev

.PHONY: show-venv
show-venv: ## Report selected environment paths and interpreter
	@printf '%s\n' 'VENV_DIR = $(VENV_DIR)' 'VENV_BIN = $(VENV_BIN)' 'PYTHON = $(PYTHON)'
	@$(PYTHON) -c 'import sys; print(sys.executable)'

# !SECTION
