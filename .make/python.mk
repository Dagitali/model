# python.mk
# .make
#
# Copyright © 2026 Dagitali LLC. All rights reserved.
#
# Reusable Python environment, style, and host-test entry points.
#
# Responsibilities
# - Preserve explicit setup, environment reuse, and read-only check boundaries.
#
# Maintainer Notes
# - Include through the root Makefile after setting consumer defaults.
# - Keep project paths and verification composition in the root Makefile.
# - Never select the default goal, download includes, or publish artifacts.

# SECTION: VARIABLES

# Honor uv's interpreter and environment settings unless Make overrides them.
UV ?= uv
# uv run exports its executable path. Keep it one shell word on every platform.
ifeq ($(OS),Windows_NT)
UV_COMMAND := "$(subst \,/,$(UV))"
else
UV_COMMAND := "$(UV)"
endif

PY ?= $(UV_PYTHON)
MINIMUM_PYTHON_VERSION ?= 3.13
MAXIMUM_PYTHON_VERSION ?= 3.15

# Use the same environment for uv sync and Git hooks, including custom paths.
VENV_DIR ?= $(or $(UV_PROJECT_ENVIRONMENT),.venv)

# Generic Python consumers can use either virtual-environment layout.
# Windows paths use Make's forward-slash spelling, including drive roots.
ifeq ($(OS),Windows_NT)
VENV_PATH := $(subst \,/,$(VENV_DIR))
VENV_ROOT := $(if $(or $(filter /%,$(firstword $(VENV_PATH))),$(findstring :/,$(VENV_PATH))),$(VENV_PATH),$(CURDIR)/$(VENV_PATH))
VENV_BIN := $(VENV_ROOT)/Scripts
VENV_PYTHON := $(VENV_BIN)/python.exe
ACTIVE_ENV_PYTHON := $(subst \,/,$(VIRTUAL_ENV))/Scripts/python.exe
else
VENV_PATH := $(VENV_DIR)
VENV_ROOT := $(if $(filter /%,$(firstword $(VENV_DIR))),$(VENV_DIR),$(CURDIR)/$(VENV_DIR))
VENV_BIN := $(VENV_ROOT)/bin
VENV_PYTHON := $(VENV_BIN)/python
ACTIVE_ENV_PYTHON := $(VIRTUAL_ENV)/bin/python
endif

# Keep Git hooks on the managed PATH. MSYS uses POSIX paths and separators.
ifeq ($(OS),Windows_NT)
ifeq ($(findstring ;,$(PATH)),)
MSYS_VENV_BIN := $(shell command -v cygpath >/dev/null && cygpath -u "$(VENV_BIN)")
endif
ifneq ($(MSYS_VENV_BIN),)
export PATH := $(MSYS_VENV_BIN):$(PATH)
else
export PATH := $(VENV_BIN);$(PATH)
endif
else
export PATH := $(VENV_BIN):$(PATH)
endif

# Explicit overrides win, followed by managed, active, and PATH interpreters.
# Resolve PYTHON at recipe time so `make setup test` uses the new environment.
ifneq ($(and $(strip $(VIRTUAL_ENV)),$(shell test -x "$(ACTIVE_ENV_PYTHON)" && echo yes)),)
FALLBACK_PYTHON := "$(ACTIVE_ENV_PYTHON)"
else ifeq ($(OS),Windows_NT)
FALLBACK_PYTHON := python
else
FALLBACK_PYTHON := python3
endif
PYTHON ?= $(if $(shell test -x "$(VENV_PYTHON)" && echo yes),"$(VENV_PYTHON)",$(FALLBACK_PYTHON))
PYTEST ?= $(PYTHON) -m pytest
RUFF ?= $(PYTHON) -m ruff
PRE_COMMIT ?= $(PYTHON) -m pre_commit
COVERAGE ?= $(PYTHON) -m coverage
PYTHON_FORMAT_PATHS ?= .
TESTS_DIR ?= tests
HOOK_INSTALL_ARGS ?=
PYTHON_LINT_PATHS ?= $(PYTHON_FORMAT_PATHS)
HOST_TEST_PATHS ?= "$(TESTS_DIR)"
HOST_TEST_ARGS ?=

# Use an available bootstrap executable directly. Resolve version selectors
# through uv without installing a new interpreter during read-only checks.
FIND_PYTHON = command -v "$(PY)" || $(UV_COMMAND) python find --no-project "$(PY)"

# Both runtime and development installs use the verified environment.
UV_SYNC = UV_PROJECT_ENVIRONMENT="$(VENV_PATH)" $(UV_COMMAND) sync --locked --python "$(VENV_PYTHON)"

# The upper bound applies only to development tools.
CHECK_RUNTIME = -c 'import sys; minimum=tuple(map(int, "$(MINIMUM_PYTHON_VERSION)".split("."))); maximum=tuple(map(int, "$(MAXIMUM_PYTHON_VERSION)".split("."))); sys.exit(0 if minimum <= sys.version_info[:2] < maximum else "Python >=$(MINIMUM_PYTHON_VERSION),<$(MAXIMUM_PYTHON_VERSION) is required")'

# !SECTION

# SECTION: PHONY TARGETS

##@ Python Tooling

.PHONY: check-python-runtime
check-python-runtime: ## Validate the bootstrap interpreter version
ifneq ($(strip $(PY)),)
	@bootstrap="$$($(FIND_PYTHON))" && "$$bootstrap" $(CHECK_RUNTIME)
else
	@$(PYTHON) $(CHECK_RUNTIME)
endif

.PHONY: dev
dev: venv ## Install pinned development tools with network access and no hooks
	$(UV_SYNC) $(DEV_INSTALL_ARGS)
	$(UV_COMMAND) pip check --python "$(VENV_PATH)"

.PHONY: fix-python
fix-python: ## Apply safe Ruff fixes to Python code
	$(RUFF) check --fix $(PYTHON_LINT_PATHS)

# Leave other safe Ruff fixes to fix-python.
.PHONY: format-python
format-python: ## Format Python code and sort imports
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
show-venv: ## Report selected environment paths and interpreters
	$(info VENV_DIR = $(VENV_DIR))
	$(info VENV_BIN = $(VENV_BIN))
	$(info PY = $(or $(PY),uv default))
	$(info VENV_PYTHON = $(VENV_PYTHON))
	$(info PYTHON = $(PYTHON))
	@$(PYTHON) -c 'import sys; print(sys.executable)'

.PHONY: test-host
test-host: ## Run the source suite with pytest
	$(PYTEST) $(HOST_TEST_ARGS) $(HOST_TEST_PATHS)

# Compare directory identities so aliases and paths with spaces are safe.
# Validate explicit Python requests before creation and check the environment
# itself after creation or reuse.
.PHONY: venv
venv: ## Create or reuse a matching environment without replacing it
	@test -n "$(strip $(VENV_PATH))" && ! test "$(VENV_PATH)" -ef . && ! test "$(VENV_PATH)" -ef "$(VENV_PATH)/.." || \
	  (echo "VENV_DIR must name a dedicated environment directory" >&2; exit 2)
	@if [ -e "$(VENV_PATH)" ] || [ -L "$(VENV_PATH)" ]; then \
	  if [ -L "$(VENV_PATH)" ] || [ ! -f "$(VENV_PATH)/pyvenv.cfg" ] || [ ! -x "$(VENV_PYTHON)" ]; then \
	    echo "Existing VENV_DIR is not a usable virtual environment. Choose another directory." >&2; exit 2; \
	  fi; \
	  current="$$("$(VENV_PYTHON)" -c 'import sys; sys.stdout.write("%s.%s" % sys.version_info[:2]) if sys.prefix != sys.base_prefix else sys.exit("Existing environment is incompatible: not a virtual environment")')" || exit 2; \
	  if [ -n "$(PY)" ]; then \
	    bootstrap="$$($(FIND_PYTHON))" || exit 2; \
	    requested="$$("$$bootstrap" -c 'import sys; sys.stdout.write("%s.%s" % sys.version_info[:2])')" || exit 2; \
	    if [ "$$current" != "$$requested" ]; then \
	      echo "Existing environment is incompatible with Python $$requested (found $$current). Choose another PY or VENV_DIR. Nothing was replaced." >&2; exit 2; \
	    fi; \
	  fi; \
	  echo "Using existing environment: $(VENV_PATH) (Python $$current)"; \
	else \
	  if [ -n "$(PY)" ]; then \
	    $(UV_COMMAND) run --no-project --python "$(PY)" python $(CHECK_RUNTIME) || exit 2; \
	  fi; \
	  $(UV_COMMAND) venv $(if $(PY),--python "$(PY)") "$(VENV_PATH)"; \
	fi
	@"$(VENV_PYTHON)" $(CHECK_RUNTIME)

# !SECTION
