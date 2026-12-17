#################################################################################
# GLOBALS                                                                       #
#################################################################################

PROJECT_NAME = desafio-vde
PYTHON_VERSION = 3.13
# --frozen: install and run exactly the versions pinned in uv.lock. Without it, uv re-resolves
# the lock whenever the local uv settings differ from those that wrote it (uv.lock was written
# with a global 7-day exclude-newer) and silently upgrades packages, so `make publicacao` would
# not reproduce on another machine. Update the lock on purpose with `uv lock`.
UV_RUN = uv run --frozen
PYTHON_INTERPRETER = $(UV_RUN) python

#################################################################################
# COMMANDS                                                                      #
#################################################################################


## Install Python dependencies
.PHONY: requirements
requirements:
	uv sync --frozen


## Delete all compiled Python files
.PHONY: clean
clean:
	find . -type f -name "*.py[co]" -delete
	find . -type d -name "__pycache__" -delete


## Lint using ruff (use `make format` to do formatting)
.PHONY: lint
lint:
	$(UV_RUN) ruff format --check
	$(UV_RUN) ruff check


## Format source code with ruff
.PHONY: format
format:
	$(UV_RUN) ruff check --fix
	$(UV_RUN) ruff format


## Set up Python interpreter environment
.PHONY: create_environment
create_environment:
	uv venv --python $(PYTHON_VERSION)
	@echo ">>> New uv virtual environment created. Activate with:"
	@echo ">>> Windows: .\\.venv\\Scripts\\activate"
	@echo ">>> Unix/macOS: source ./.venv/bin/activate"


#################################################################################
# PROJECT RULES                                                                 #
#################################################################################


## Generate publicacao.csv from data/raw/ (no language model)
.PHONY: publicacao
publicacao: requirements
	$(PYTHON_INTERPRETER) -m desafio_vde.modeling.predict


## Compare the registered models; writes reports/comparacao-modelos.csv and .md
.PHONY: comparar
comparar: requirements
	$(PYTHON_INTERPRETER) -m desafio_vde.modeling.compare


## Update references/normas/normas.csv and reports/normas-diff.md
.PHONY: normas
normas: requirements
	$(PYTHON_INTERPRETER) scripts/update_normas.py


## Rebuild references/normas/faixas_artigos.csv from the versioned Planalto texts (offline)
.PHONY: faixas
faixas: requirements
	$(PYTHON_INTERPRETER) scripts/build_faixas.py

## Pilot of the topic cards (E27): 5 topics into data/interim/fichas_piloto/ (calls opencode)
.PHONY: fichas-piloto
fichas-piloto: requirements
	PYTHONUNBUFFERED=1 $(PYTHON_INTERPRETER) scripts/build_fichas.py --piloto

## Build the topic cards (E27) in references/temas_enriquecidos/ (calls opencode; resumable)
.PHONY: fichas
fichas: requirements
	PYTHONUNBUFFERED=1 $(PYTHON_INTERPRETER) scripts/build_fichas.py

## Re-assemble the topic cards (E27) from the saved responses (never calls the model)
.PHONY: fichas-remontar
fichas-remontar: requirements
	PYTHONUNBUFFERED=1 $(PYTHON_INTERPRETER) scripts/build_fichas.py --remontar

## Build versioned embedding matrices in references/embeddings/ (CPU, isolated group)
.PHONY: embeddings
embeddings:
	uv run --frozen --isolated --group embeddings python scripts/build_embeddings.py

## Encode the E27 topic cards (terms only) into references/embeddings/fichas.npy (CPU, isolated group)
.PHONY: embeddings-fichas
embeddings-fichas:
	uv run --frozen --isolated --group embeddings python scripts/build_card_embeddings.py


#################################################################################
# Self Documenting Commands                                                     #
#################################################################################

.DEFAULT_GOAL := help

define PRINT_HELP_PYSCRIPT
import re, sys; \
lines = '\n'.join([line for line in sys.stdin]); \
matches = re.findall(r'\n## (.*)\n[\s\S]+?\n([a-zA-Z_-]+):', lines); \
print('Available rules:\n'); \
print('\n'.join(['{:25}{}'.format(*reversed(match)) for match in matches]))
endef
export PRINT_HELP_PYSCRIPT

help:
	@$(PYTHON_INTERPRETER) -c "${PRINT_HELP_PYSCRIPT}" < $(MAKEFILE_LIST)
