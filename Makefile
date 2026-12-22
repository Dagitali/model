# Use the locked tools even when a Git hook runs outside an activated shell.
SHELL := /usr/bin/env sh
export PATH := $(CURDIR)/.venv/bin:$(PATH)

.PHONY: setup guardrails lint format types docs test conformance records check build hooks workflows
setup:
	uv sync --locked --group quality
	uv pip check --python "$${UV_PROJECT_ENVIRONMENT:-.venv}"

guardrails:
	popo check-all --profile guardrails

lint:
	ruff check .
	ruff format --check .

format:
	ruff check --select I --fix .
	ruff format .

types:
	mypy

docs:
	popo check-docs
	python -m unittest tests.meta.repository.test_m_documentation

workflows:
	popo check-actionlint

test:
	python -m unittest discover

conformance:
	python tools/conformance.py

records:
	python tools/release_policy.py records

check: guardrails lint typecheck records conformance test

build:
	uv build
	npm pack ./sdk/node --ignore-scripts --pack-destination dist
	python tools/build_vsix.py
	python tools/verify_release.py

hooks:
	pre-commit install --hook-type pre-commit --hook-type pre-push

.PHONY: help typecheck check-python-source check-file-headers check-required-files \
        check-pre-commit check-pre-push test-unit test-integration test-meta \
        test-e2e coverage check-release check-all type-audit
help:
	@printf '%s\n' \
	  'setup                Install and verify locked runtime and development tools' \
	  'check                Run the offline quality gate and all tests' \
	  'lint / format        Check or rewrite Python style' \
	  'typecheck            Verify the strict module set and SDK client' \
	  'type-audit           Report remaining package-wide typing errors' \
	  'test-unit            Run isolated language tests' \
	  'test-integration     Run SDK and cross-component tests' \
	  'test-meta            Check repository policies and public contracts' \
	  'coverage             Run the full suite with branch measurement' \
	  'workflows            Run actionlint through Popo' \
	  'check-release        Build and verify distributions in isolation' \
	  'check-all            Run offline, workflow and distribution checks'

typecheck: types
	mypy tests/e2e/test_e_typed_client.py

type-audit:
	mypy -p modellang_core

check-python-source:
	popo check-python-source

check-file-headers:
	python -m unittest tests.meta.repository.test_m_python_policy.PythonPolicyTests.test_headers \
		tests.meta.repository.test_m_documentation.MarkdownHeaderTests

check-required-files:
	popo check-required-files

check-pre-commit: lint typecheck

check-pre-push: check

test-unit:
	python -m unittest discover -s tests/unit -t .
	python -m unittest tests.test_model tests.test_native tests.test_formulas

test-integration:
	python -m unittest discover -s tests/integration -t .
	python -m unittest tests.test_sdk tests.test_editor tests.test_database tests.test_packages

test-meta:
	python -m unittest discover -s tests/meta -t .
	python -m unittest tests.test_delivery

test-e2e: build
	python tools/test_dist.py dist --check-types

coverage:
	coverage run -m unittest discover
	coverage report

check-release: records test-e2e

check-all: check workflows check-release
