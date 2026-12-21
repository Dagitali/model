# Use the locked tools even when a Git hook runs outside an activated shell.
SHELL := /usr/bin/env sh
export PATH := $(CURDIR)/.venv/bin:$(PATH)

.PHONY: setup guardrails lint format types docs test conformance records check build hooks workflows
setup:
	uv sync --locked --group quality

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

workflows:
	popo check-actionlint

test:
	python -m unittest discover

conformance:
	python tools/conformance.py

records:
	python tools/release_policy.py records

check: guardrails lint types records conformance test

build:
	uv build
	npm pack ./sdk/node --ignore-scripts --pack-destination dist
	python tools/build_vsix.py
	python tools/verify_release.py

hooks:
	pre-commit install --hook-type pre-commit --hook-type pre-push
