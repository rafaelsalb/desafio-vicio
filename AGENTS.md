# AGENTS.md

Project-wide instructions for any AI agent working in this repository.

## Project

A solution to the case "Classificação de tópicos": classify 659 Brazilian public-exam questions (criminal law) into a topic tree. Data, docs and identifiers are in Portuguese.

`data/raw/LEIA-ME.md` is the spec for inputs, scoring and deliverables, and `data/raw/case-ia-classificacao-de-topicos.pdf` is the case itself. Read them before working on classification or output. Treat `data/raw/` as read-only input.

## Challenge rules (from the case PDF)

- **Decision:** each of the 659 questions gets `publicar`, `revisar` or `fora`. Of the published ones, at least 95% must be correct; within that, publish as many as possible.
- **Scoring:** a published theme is correct if it is the team's central theme, an extra theme, or a parent or child of one of them. A sibling subtheme is wrong.
- **Evaluation set:** the 100 questions in `folha_verdade.csv` are not evaluated. Use them as you like (train, calibrate, test) and explain how.
- **Language models:** allowed before the decision, always documented and versioned (embeddings, text cleaning, extracting cited laws and articles, enriching topic descriptions, proposing terms or examples that are reviewed and kept as data). Never to choose, vote on, judge or validate a topic. Classification must run without calling any language model. Embedding models and classical ML are both fine.
- **Probability:** the system returns a confidence that can be calibrated.
- **Deliverables:**
  1. `publicacao.csv` (format in `LEIA-ME.md`).
  2. `previsao.txt`: predicted precision and coverage with intervals on the non-`folha_verdade` questions, then the reasoning.
  3. Code: a command that regenerates `publicacao.csv` from `data/raw/` without a language model. Built artifacts (dictionaries, rules, cached embeddings, trained model) are versioned. The README says how to run it, how long it takes and where each artifact came from; manual decisions are recorded with the reason.
  4. Report (up to 4 pages, PDF or Markdown): (a) the system and what was tested and discarded, (b) how the 100 labels were used and what they showed, (c) diagnosis of data/topic problems and remaining errors, (d) production: cost and time for 50k questions per week, how teacher corrections become training data, retraining cadence, (e) one-page memo for the teacher (a law specialist, not an AI one).
  5. A public GitHub repository with all of the above.

## Workflow

- **Plans are specs.** Save each plan as `docs/specs/NNN-slug.md` (numbered in sequence, pt-BR) before carrying it out, with status, context, objective, tasks and results. Tick tasks and record results in the spec as the work goes. Only Rafael approves a spec or tells you to start it.
- **Notebook first, package after approval.** A spec is carried out in a notebook named in the CCDS pattern (`notebooks/<number>-ra-<description>.ipynb`; text cells in Portuguese, code in English). Keep notebooks short and direct: no need for long justifications or claim-checking cells. Agents may execute notebooks and save their outputs (`--inplace`) and should report the numbers. Rafael reviews and approves each stage.
- **Reuse approved code only.** Notebooks import from `desafio_vde/`; experiment code lives in the notebook until Rafael approves it, then moves to the package.

## Layout and commands

The repository follows the Cookiecutter Data Science (CCDS v2) layout with `desafio_vde/` as the source package (editable install, flit_core) and `RAW_DATA_DIR` pointing to `data/raw/`. Dependencies are managed with `uv` (Python 3.13); the `Makefile` has the targets (`make lint`, `make format`, `make publicacao`, `make comparar`, `make normas`, `make faixas`, `make embeddings`, `make fichas*`).

```bash
uv sync
```

```bash
uv run --frozen jupyter nbconvert --to notebook --execute --inplace notebooks/<name>.ipynb
```

Full spec notebooks take several minutes, so run them in the background. `make fichas-piloto` and `make fichas` call an LLM through `opencode` at build time and use Rafael's allowance: he runs them.

No test suite is configured yet.

## Data notes

- `questoes.jsonl`: `enunciado_html` is raw HTML. `disciplina_origem` and `assunto_origem` come from the source site and may be wrong; `assunto_origem` can hold several comma-separated subjects.
- Q0001–Q0359 come from the company's own bank, Q0360–Q0659 from recent exams, so the two ranges may behave differently.
- `temas.csv`: a tree via `parent_id` with `nivel` 0 (discipline), 1 (theme), 2 (subtheme). Exclude `status == "inactive"`. `descricao` is mostly boilerplate, so clean it before using it as a text feature.
- `folha_verdade.csv`: `tema_central_id` is empty when `fora_da_taxonomia == 1` (pandas loads it as float). `extras_ids` is `;`-separated and can be empty.
