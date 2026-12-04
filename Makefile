PYTHON ?= python

.PHONY: check test lint export-schemas validate-fixtures samples

export-schemas:
	$(PYTHON) -m contracts.export_schemas

validate-fixtures:
	$(PYTHON) scripts/validate_fixtures.py

test:
	$(PYTHON) scripts/run_tests.py

lint:
	$(PYTHON) -m ruff check enfoldai contracts tests scripts

check:
	$(PYTHON) scripts/check.py

samples:
	@echo "Sample regeneration requires Member B CLI/renderers (B5). Member A pipeline ready."
