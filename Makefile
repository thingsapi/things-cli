MAIN=cli
APP=things-cli
SRC_CORE=things_cli
SRC_TEST=tests
PYTHON=python3
PYDOC=pydoc3

DATE:=$(shell date +"%Y-%m-%d")
VERSION=$(shell $(PYTHON) -c 'import things_cli; print(things_cli.__version__)')
SHELL := /usr/bin/env bash -euo pipefail -c

help: ## Print help for each target
	$(info Things low-level Python CLI.)
	$(info ============================)
	$(info )
	$(info Available commands:)
	$(info )
	@grep '^[[:alnum:]_-]*:.* ##' $(MAKEFILE_LIST) \
		| sort | awk 'BEGIN {FS=":.* ## "}; {printf "%-25s %s\n", $$1, $$2};'

run: ## Run the code
	@uv run python -m $(SRC_CORE).$(MAIN)

install: ## Install the code
	@uv sync

uninstall: ## Uninstall the code
	@uv pip uninstall things-cli

test: ## Test the code
	@uv run --group dev pytest --cov=$(SRC_CORE) --cov-report=term-missing --cov-report=xml --cov-report=html

.PHONY: doc
doc: ## Document the code
	@uv run python -m pydoc $(SRC_CORE).cli

.PHONY: clean
clean: ## Cleanup
	@rm -f $(DEST)
	@find . -name \*.pyc -delete
	@find . -name __pycache__ -delete
	@rm -rf htmlcov
	@rm -rf build dist *.egg-info .eggs
	@rm -rf .pytest_cache .ruff_cache .mypy_cache $(SRC_CORE)/.mypy_cache $(SRC_TEST)/.mypy_cache
	@rm -f .coverage coverage.xml

auto-style: ## Format and fix the code
	@uv run --group dev ruff format .
	@uv run --group dev ruff check --fix .

code-style: ## Check the code formatting
	@uv run --group dev ruff format --check .

code-count: ## Count the code
	@if type cloc >/dev/null 2>&1 ; then cloc $(SRC_CORE) ; \
	 else echo "SKIPPED. Run 'brew install cloc' first." >&2 ; fi

code-lint: ## Lint and type-check the code
	@uv run --group dev ruff check .
	@uv run --group dev ty check $(SRC_CORE) $(SRC_TEST)

lint: code-style code-lint ## Lint everything

deps-update: ## Update the dependencies
	@uv lock --upgrade

deps-install: ## Install the dependencies
	@uv sync --group dev

feedback: ## Give feedback
	@open https://github.com/thingsapi/things-cli/issues

release: build ## Create a new release
	@type gh >/dev/null 2>&1 || (echo "Run e.g. 'brew install gh' first." >&2 ; exit 1)
	@echo "Checking for not committed changes..."
	@git diff --exit-code && git diff --cached --exit-code
	@echo "########################"
	@echo Making release for version "$(VERSION)". Press ENTER to continue...
	@echo "########################"
	@read
	@gh release create "v$(VERSION)" -t "Release $(VERSION) ($(DATE))" dist/*

build: clean ## Build the code
	@uv build

upload: build ## Upload the code
	@echo "Using UV_PUBLISH_TOKEN or the configured keyring"
	@uv publish

db-to-things:
	@cp tests/main.sqlite* ~/Library/Group\ Containers/JLMPQHK86H.com.culturedcode.ThingsMac/ThingsData-*/Things\ Database.thingsdatabase/

db-from-things:
	@cp ~/Library/Group\ Containers/JLMPQHK86H.com.culturedcode.ThingsMac/ThingsData-*/Things\ Database.thingsdatabase/main.sqlite* tests
