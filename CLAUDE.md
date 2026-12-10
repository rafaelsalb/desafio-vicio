# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project

A solution to the case "Classificação de tópicos": classify 659 Brazilian public-exam questions (criminal law) into a topic tree. Data, docs and identifiers are in Portuguese.

`data/raw/LEIA-ME.md` is the spec for inputs, scoring and deliverables. Read it before working on classification or output. It refers to a case PDF (section 4, regeneration) that is not in this repository. Treat `data/raw/` as read-only input.

## Commands

Dependencies are managed with `uv` (Python 3.13).

```bash
uv sync
```

`uv sync` also installs the `desafio_vde` package in editable mode (flit_core, CCDS v2 layout), so modules import under `desafio_vde.*`.

```bash
uv run jupyter notebook
```

Run a notebook headless to check that it still executes (notebooks import `desafio_vde.dataset` or read from `../data/raw/`, relative to `notebooks/`):

```bash
uv run jupyter nbconvert --to notebook --execute --stdout notebooks/01-eda.ipynb > /dev/null
```

Lint and format with `ruff` via `Makefile` (or `uv run ruff`):

```bash
make lint
make format
```

No test suite is configured yet.

## State of the code

Exploration is in `notebooks/01-eda.ipynb` and `notebooks/02-tfidf-knn.ipynb`. The repository follows the Cookiecutter Data Science (CCDS v2) layout with `desafio_vde/` as the source package and `RAW_DATA_DIR` pointing to `data/raw/`. Code reused across notebooks and scripts lives in the package, not in notebooks:

- `dataset.py`: loaders for the case files (inactive topics, nullable ids, `;`-separated extras).
- `features.py`: text cleaning (`normaliza`, `texto_da_questao`).
- `avaliacao.py`: the scoring rule (`acertou`, `mapa_de_pais`, `temas_validos`).
- `modeling/predict.py`: the regeneration command (`make publicacao`). It loads `data/raw/`, calls `classifica`, validates the format against the LEIA-ME and writes `publicacao.csv` at the repository root. `classifica` still raises `NotImplementedError`: there is no classifier yet.

`modeling/train.py` and `plots.py` are still CCDS placeholders. `scripts/linhas_de_base.py` measures the baselines cited in `docs/decisoes.md`.

## Requirements that constrain the design

- **Deliverables:** `publicacao.csv` (one row for each of the 659 questions, `decisao` = `publicar` | `revisar` | `fora`) and `previsao.txt` (predicted precision and coverage with intervals, then the reasoning).
- **Regeneration:** the repository must have a command that generates `publicacao.csv` from `data/raw/` **without calling a language model**.
- **Scoring:** a published theme counts as correct if it is the central theme, an extra theme, or a parent or child of one of them. A sibling subtheme is wrong.
- **Evaluation set:** the 100 questions in `folha_verdade.csv` are excluded from evaluation. The sample is random and stratified by discipline, so it has the same mix as the evaluated questions, including out-of-taxonomy ones.

## Data notes

- `questoes.jsonl`: `enunciado_html` is raw HTML. `disciplina_origem` and `assunto_origem` come from the source site and may be wrong. `assunto_origem` can hold several comma-separated subjects, some split into "Parte N".
- Q0001–Q0359 come from the company's own bank, Q0360–Q0659 from recent exams, so the two ranges may behave differently.
- `temas.csv`: a tree via `parent_id` with `nivel` 0 (discipline), 1 (theme) and 2 (subtheme). Exclude `status == "inactive"` rows. `descricao` is mostly auto-generated boilerplate (counts and path), sometimes real prose and sometimes missing, so clean it before using it as a text feature.
- `folha_verdade.csv`: `tema_central_id` is empty when `fora_da_taxonomia == 1`, so pandas loads the column as float. `extras_ids` is `;`-separated and can be empty (NaN).
