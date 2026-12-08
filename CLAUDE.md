# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project

A solution to the case "Classificação de tópicos": classify 659 Brazilian public-exam questions (criminal law) into a topic tree. Data, docs and identifiers are in Portuguese.

`anexos/LEIA-ME.md` is the spec for inputs, scoring and deliverables. Read it before working on classification or output. It refers to a case PDF (section 4, regeneration) that is not in this repository. Treat `anexos/` as read-only input.

## Commands

Dependencies are managed with `uv` (Python 3.13).

```bash
uv sync
```

`uv sync` also installs the project itself in editable mode (setuptools, src layout), so modules under `src/` import without a `src.` prefix.

```bash
uv run jupyter notebook
```

Run a notebook headless to check that it still executes (notebooks read data through `../anexos/`, relative to `notebooks/`):

```bash
uv run jupyter nbconvert --to notebook --execute --stdout notebooks/01-eda.ipynb > /dev/null
```

No test suite, linter or build step is configured.

## State of the code

Exploration is in `notebooks/01-eda.ipynb`, and there is no classification pipeline yet. Load the case files through `src/data/load.py` (it handles inactive topics, nullable ids and the `;`-separated extras). Import it as `data.load` (never `src.data.load`), from the repository root or from `notebooks/`.

## Requirements that constrain the design

- **Deliverables:** `publicacao.csv` (one row for each of the 659 questions, `decisao` = `publicar` | `revisar` | `fora`) and `previsao.txt` (predicted precision and coverage with intervals, then the reasoning).
- **Regeneration:** the repository must have a command that generates `publicacao.csv` from `anexos/` **without calling a language model**.
- **Scoring:** a published theme counts as correct if it is the central theme, an extra theme, or a parent or child of one of them. A sibling subtheme is wrong.
- **Evaluation set:** the 100 questions in `folha_verdade.csv` are excluded from evaluation. The sample is random and stratified by discipline, so it has the same mix as the evaluated questions, including out-of-taxonomy ones.

## Data notes

- `questoes.jsonl`: `enunciado_html` is raw HTML. `disciplina_origem` and `assunto_origem` come from the source site and may be wrong. `assunto_origem` can hold several comma-separated subjects, some split into "Parte N".
- Q0001–Q0359 come from the company's own bank, Q0360–Q0659 from recent exams, so the two ranges may behave differently.
- `temas.csv`: a tree via `parent_id` with `nivel` 0 (discipline), 1 (theme) and 2 (subtheme). Exclude `status == "inactive"` rows. `descricao` is mostly auto-generated boilerplate (counts and path), sometimes real prose and sometimes missing, so clean it before using it as a text feature.
- `folha_verdade.csv`: `tema_central_id` is empty when `fora_da_taxonomia == 1`, so pandas loads the column as float. `extras_ids` is `;`-separated and can be empty (NaN).
