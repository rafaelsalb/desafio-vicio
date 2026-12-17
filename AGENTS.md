# AGENTS.md

Project-wide instructions for any AI agent working in this repository.

## Project

A solution to the case "Classificação de tópicos": classify 659 Brazilian public-exam questions (criminal law) into a topic tree. Data, docs and identifiers are in Portuguese.

`data/raw/LEIA-ME.md` is the spec for inputs, scoring and deliverables. Read it before working on classification or output. It refers to the case PDF, `data/raw/case-ia-classificacao-de-topicos.pdf` (section 4: regeneration). Treat `data/raw/` as read-only input.

## Attribution

- **Do not attribute agent suggestions to the user.** Never write an agent's suggestion in the first person (e.g., `"Minha proposta..."`) anywhere, and never present an unchosen suggestion as a decision Rafael made. Label each suggestion with the agent that proposed it and keep unaccepted options marked as open.

## Plans are specs

Work is spec-driven: every plan is saved as a Markdown spec before it is carried out, not kept only in chat or inline in `docs/decisoes.md`.

- **Where:** `docs/specs/NNN-slug.md`, numbered in sequence (e.g., [`docs/specs/001-modelos-simples.md`](docs/specs/001-modelos-simples.md)). Write specs in Portuguese (pt-BR), like the other docs.
- **Sections:** a header table (status, date, origin, related docs), Contexto, Objetivo, Fora do escopo, Requisitos, the planned work, Tarefas (checklist), Critérios de conclusão, Perguntas em aberto and Resultados. Copy the structure of the latest spec.
- **Status:** `Proposta` → `Aprovada, aguardando início` → `Em andamento` → `Concluída` (or `Descartada`, with the reason). Only Rafael approves a spec or tells you to start it.
- **Keep it current:** tick tasks and add measured results to the spec as the work goes. Record the choices Rafael makes from those results in the spec's `Resultados` section, dated, one line per choice — the spec is the single record of the work.
- The attribution rules above apply: a spec that an agent proposed names that agent.
- **Closed records:** [`docs/decisoes.md`](docs/decisoes.md) and [`docs/sugestoes-aceitas.md`](docs/sugestoes-aceitas.md) stopped receiving entries on 16/12/2026, at Rafael's request, to cut token and context cost. Do not append decisions or accepted suggestions to them; they remain readable as history, and constraints that apply to every spec live in "Requirements that constrain the design" below.

## Notebook first, package after approval

A spec is carried out in a notebook that Rafael runs and edits. Code moves to the `desafio_vde/` package only after Rafael has run the notebook and approved it.

- **One notebook per spec**, named in the CCDS pattern (`notebooks/<number>-ra-<description>.ipynb`), with a section per stage of the spec. Text cells in Portuguese, code in English.
- **The notebook may import only approved code:** what is already in `desafio_vde/`. Experiment code is written in the notebook itself until it is approved.
- **One stage at a time:** write the stage's section, check that the notebook runs headless with its output discarded (`... --stdout > /dev/null`), then stop. Do not read or report the stage's numbers before Rafael has run it.
- **Self-documenting:** every value you choose (parameter grids, thresholds, targets, regexes, mappings) comes with the method that produced it and why, next to it in the notebook. Say plainly whether it was fixed a priori, derived without labels (tree shape, score distributions), or tuned on the labels, and add a cell that recomputes any number the explanation cites. A bare value with no reason is not acceptable.
- **Every measurement ends in a conclusion.** A factual claim in a text cell is checked by code: the cell lists each claim with the cited value, the measured value and whether it holds, and `assert`s so that stale text stops the notebook. Every experiment ends in an automatic conclusion written by code from its own table (against the baseline, stability across the grid, a paired test with the number of grid points expected to pass by chance), so the conclusion can't say what the numbers don't show and needs no one to read the numbers first. Rafael's interpretation is added when he approves the stage.
- **After Rafael approves a stage:** move its approved code into the package, make the notebook import it, and record the results and Rafael's choices in the spec's `Resultados` section.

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

Compare the registered models (writes `reports/comparacao-modelos.csv` and `.md`, committed like `publicacao.csv`):

```bash
make comparar
```

Rebuild the versioned statute registry and diff report (`references/normas/normas.csv` and `reports/normas-diff.md`, offline from the versioned Senate snapshot + `data/raw/`):

```bash
make normas
```

Rebuild the versioned CP/CPP article ranges (`references/normas/faixas_artigos.csv`, offline from the compiled Planalto texts in `references/normas/planalto/`, checked against `proveniencia.json`):

```bash
make faixas
```

Rebuild the versioned `intfloat/multilingual-e5-small` embedding matrices (`references/embeddings/*.npy` and `metadata.json`, CPU, using the isolated `embeddings` dependency group so `make publicacao` stays free of `torch`/`sentence-transformers`):

```bash
make embeddings
```

Encode the E27 topic cards (their `termos_distintivos` only, question 13 of Spec 007) into `references/embeddings/fichas.npy` and `fichas_metadata.json`, with the SHA-256 of the `fichas.jsonl` it read; same model and isolated group, and the Spec 006 matrices are left untouched. Rerun it after any change to `fichas.jsonl`:

```bash
make embeddings-fichas
```

Build the contrastive topic cards of Spec 007 (`E27`) with an LLM, at build time only, through the `opencode` CLI (OpenCode Go, `opencode-go/glm-5.3`; values and prompts in `references/temas_enriquecidos/`). Run the 5-topic pilot first (into `data/interim/fichas_piloto/`), then the full build (resumable; never overwrites hand-reviewed cards). Both are Rafael's to run, since they use his Go allowance:

```bash
make fichas-piloto
```

```bash
make fichas
```

Re-assemble `fichas.jsonl` from the saved responses after a change to the citation filter or the `artigos` triage (question 14); it never calls the model and refuses to overwrite hand-reviewed cards:

```bash
make fichas-remontar
```

No test suite is configured yet.

## State of the code

Exploration is in `notebooks/01-eda.ipynb` and `notebooks/02-tfidf-knn.ipynb`. Spec 001 runs in `notebooks/1.0-ra-spec001-modelos-simples.ipynb`, Spec 002 (text cleaning) in `notebooks/1.1-ra-spec002-limpeza-texto.ipynb`. Spec 003 (structure for comparing several models) runs in `notebooks/1.2-ra-spec003-estrutura-multimodelos.ipynb`, Spec 004 (diagnosis, calibration and decision on `E12`) in `notebooks/1.3-ra-spec004-calibracao-decisao.ipynb`, Spec 005 (statute registry `E19`, ranking extensions `E20`/`E21`, level-2 descent `E24`) in `notebooks/1.4-ra-spec005-ordenacao-especificidade.ipynb`, Spec 006 (topic descriptions `E22`, mined profiles `E23`, dense embeddings `E25`/`E26`) in `notebooks/1.5-ra-spec006-representacao-temas.ipynb`, and Spec 007 (coverage: official article ranges `E30`, contrastive topic cards `E27`, pre-registered final model `E31`, agreement gate `E32`) in `notebooks/1.6-ra-spec007-cobertura.ipynb` (closed 17/12/2026: `E31` `inconclusivo`, `E32` not entered, production unchanged). Since no Spec 007 component entered, its Stage 2 code (`LeaveOutFeatureReranker`, the feature builders, `E31Reranker`, `ListwiseE31Reranker`) and Stage 3 code (`dense_agrees`, `gate_folds`, `select_gate_threshold`) stay in that notebook, like the code of the experiments that did not enter in Specs 005–006; Spec 008 (`docs/specs/008-confianca-e-rotulos-recentes.md`) imports or copies them from there. The repository follows the Cookiecutter Data Science (CCDS v2) layout with `desafio_vde/` as the source package and `RAW_DATA_DIR` pointing to `data/raw/`. Approved code reused across notebooks and scripts lives in the package, not in notebooks (see "Notebook first, package after approval"):

- `article_ranges.py`: official CP/CPP article ranges (`E30`), promoted in Spec 007 (Stage 1a, approved by Rafael on 17/12/2026): `read_code_texts` (Planalto texts checked against `proveniencia.json`), `parse_code` (structural headings and rubricas with their article ranges, revoked text dropped), `build_ranges` / `write_ranges` / `load_ranges` (`references/normas/faixas_artigos.csv`, `make faixas`), `link_ranges` (heading words vs. topic title within the code's tree discipline, recomputed from `temas.csv`), `bare_article_code` and `load_bare_rule` (bare "art. N" resolved by `disciplina_origem`, broad reading in `artigo_sem_lei.csv`), `cited_articles` and `artigo_no_candidato` (the `E31` feature, both variants via `with_rubricas`). Codes, files, URLs and tree disciplines live in `references/normas/codigos_planalto.csv`; no law or `tema_id` is hardcoded.
- `cache.py`: disk cache for label-free score matrices in `data/interim/score_matrices/` (`ScoreCache`, `raw_data_hash`, `DEFAULT_CACHE_DIR`, `CACHE_SCHEMA_VERSION = 1`), approved in Spec 003 (Stage 4): `.npy` files (`allow_pickle=False`) with atomic writes, keyed by the SHA-256 of `questoes.jsonl` and `temas.csv` (excluding `folha_verdade.csv`) and canonical matrix parameters.
- `dataset.py`: loaders for the case files (inactive topics, nullable ids, `;`-separated extras).
- `embeddings.py`: offline loader, SHA-256 integrity validator and label-free helpers for the versioned `intfloat/multilingual-e5-small` matrices in `references/embeddings/` (`load_embeddings`, `VersionedEmbeddings`, `clean_topic_description`, `subtree_paths_with_descriptions`, `select_e8_seeds`, `compute_centroids`), promoted in Spec 006 (Req. 5). Never imports `torch` or `sentence_transformers`; matrices are rebuilt offline from `data/raw/` via `scripts/build_embeddings.py` (`make embeddings`, isolated `embeddings` dependency group).
- `evaluation.py`: paired experiment evaluator (`ExperimentEvaluator`, `REFERENCE_NAME`) approved in Spec 001 (Stages 1–2) and generalized in Spec 003 (Stage 1): takes score matrices or `Predictions`, a reference per call (`reference=`, default still the TF-IDF baseline), `compare(a, b)` between any two evaluated experiments, and automatic conclusions against any reference. Also the selective evaluation: `binomial_cis` (Wilson and Clopper–Pearson), `selective_summary`, `risk_coverage`, nested LOO (`FoldSelection`, `nested_selective_eval`), `format_selective`, `conclude_selective`, and the a priori `PRECISION_TARGETS`, `COVERAGE_GRID`, `CI_LEVEL`.
- `modeling/base.py`: `Predictions` (ranked candidates, scores, confidence, guardrail flags and reasons per question) and `predictions_from_scores`, approved in Spec 003 (Stage 1); `CaseData` (the three case files with cached label-free views and, since Stage 4, `score_cache` active by default in `CaseData.load()` and disabled in in-memory `CaseData(...)`), the `Model` protocol (`name`, `uses_labels`, `confidence_is_probability` since Stage 3, `fit(data, train_ids)` that changes and returns the model, `predict(data)` over all questions), `take` and `concat`, approved in Spec 003 (Stage 2).
- `modeling/models.py`: the models behind the `Model` interface, approved in Spec 003 (Stage 2): `TfidfBaseline` (`tfidf-baseline`), `E8RrfE1a` (`e8-rrf-e1a`), `E12Reranker` (`e12-reranker`), their base `ScoreMatrixModel`, the shared `revisar` `guardrails`, `PerDataCache` (label-free cache shared by shallow copies), `pair_labels`, `fit_pairwise` / `predict_pairwise` and `PREDICTION_DEPTH = 15`. Since Stage 3, each model declares `confidence_is_probability` (only `E12Reranker` and wrappers), and `E12Reranker` has `use_pool`, `fitted` and `coefficients`. Since Stage 4, `cached_tfidf` and `cached_bm25` back the models, sharing the 3 subtree score matrices between `E8RrfE1a` and `E12Reranker`. Spec 004 (Stage 2, approved by Rafael on 16/12/2026) added `DUP_TITLE_REASON`, `duplicate_title_twins`, `dup_title_unconfirmed` and `E17DupTitleReranker` (`e17-dup-title`, wrapping `E12Reranker` with the zero-parameter unconfirmed duplicate-title guardrail).
- `modeling/registry.py`: `MODELS` (registered name → class; adding a model is a class and one line), `get_model`, `check_registered`, `DEFAULT_MODEL` (`e17-dup-title` since Spec 004 Stage 2, approved by Rafael on 16/12/2026) and `DEFAULT_REFERENCE` (`e12-reranker`), approved in Spec 003 (Stage 3).
- `modeling/compare.py`: the comparison command (`make comparar`), approved in Spec 003 (Stage 3): `measure`, `compare_models` (LOO top-1/top-5 with the paired sign test against `--reference`, log-loss of P(top-1 hit) only for models whose confidence is a probability, with a paired Wilcoxon when the reference has one too, and nested LOO at each target), `conclude_comparison`, `comparison_report` and `write_comparison`. `--model` repeats; the reference is added when missing; `--cache/--no-cache` toggles disk caching (Stage 4). The files carry no date or timing.
- `modeling/validation.py`: one loop for any model, approved in Spec 003 (Stage 2): `grouped_loo`, `nested_folds` (for `nested_selective_eval`), `calibrate_threshold`, `top1_hits` and `INNER_FOLDS = 5`. Loops fit a shallow copy of the model, and `ids` restricts them to a subset of the labelled questions (for inner LOOs such as the doubly nested Platt of Spec 004).
- `features.py`: text cleaning approved in Spec 002 (variant L5b). `question_text` cleans HTML, literal `\n`/`\t` and PDF/OCR artifacts by default (`clean=False` gives the pre-Spec 002 text, only to reproduce its L0); `clean_topic_text` and `topic_path` fix topic titles and paths, and `clean_topic_text` is also applied to `assunto_origem`. `normalize` lowercases and strips accents and punctuation.
- `hierarchy.py`: topic hierarchy matrices (`TopicHierarchy`, `build_hierarchy`), zero-variance-safe standardization/softmax temperature calibration, and parent-backoff rules `E1a` (`lift_to_theme`) and `E1c` (`expected_hit`) approved in Spec 001.
- `retrieval.py`: lexical retrieval building blocks approved in Spec 001 (`topic_paths`, `subtree_paths` / `E4`, `tfidf_scores`, Okapi/BM25+ `prepare_bm25_index` / `bm25_scores_from_index` / `bm25_scores` with combined-corpus IDF by default, and Reciprocal Rank Fusion `rrf_scores` / `RRF_K = 60` / `E8`).
- `scoring.py`: the scoring rule (`is_correct`, `parent_map`, `valid_topics`).
- `statutes.py`: generic Brazilian legal citation grammar, versioned registry loader/validator, succession resolver, Senate snapshot ingestion + question mining incremental merge, and label-free dynamic topic linker (`parse_citations`, `load_registry`, `resolve`, `link_to_topics`, `canonical_tokens`, `merge_registry`), promoted in Spec 005 Stage 1 (`E19`); no laws or `tema_id`s are hardcoded in Python. Backed by `references/normas/` (`senado_apelidos.csv`, `senado_proveniencia.json`, `normas.csv`) and updated via `scripts/update_normas.py` (`make normas`, which also writes `reports/normas-diff.md`).
- `modeling/train.py`: pairwise L2 logistic reranker (`E12`, `C = 1.0`, 5 generic features over the `E8 RRF + E1a` top-15 level-1 pool) and grouped-LOO threshold calibration (`build_reranker_pool`, `build_pair_labels`, `fit_reranker`, `score_reranker`, `IN_TREE_DISCIPLINE_MAP`) approved in Spec 001 (Stage 5). Since Spec 003 (Stage 3), `fit_reranker` is a thin layer over `E12Reranker`, `grouped_loo` and `calibrate_threshold` (kept because the Spec 004 notebook imports it), and `train --model NAME` (`train_report`) logs any model's LOO hits, threshold and coefficients. Since Stage 4, `build_reranker_pool` accepts an optional `score_matrices` tuple and `train` supports `--cache/--no-cache`. The modules it needs are imported inside those functions, because they import `train.py`.
- `modeling/predict.py`: the regeneration command (`make publicacao`). Loads `data/raw/`, runs `classify_with` on `DEFAULT_MODEL` (`e17-dup-title` since Spec 004 Stage 2, approved by Rafael on 16/12/2026: `E8 RRF + E12` + `revisar` guardrails + unconfirmed duplicate-title guardrail + `0` automatic `fora`; `classify` still runs `E12Reranker` for backwards compatibility), validates against `LEIA-ME.md` and writes `publicacao.csv` at the repository root. Since Spec 003 (Stage 3), `--model NAME` runs any registered model (`run_predict`); without `--output-path`, only the default model writes `publicacao.csv`, the others `reports/publicacao-<NAME>.csv` (`default_output`). Since Stage 4, `--cache/--no-cache` toggles disk caching.

`plots.py` is still a CCDS placeholder. `scripts/baselines.py` measures the baselines cited in `docs/decisoes.md`.

## Requirements that constrain the design

- **Deliverables:** `publicacao.csv` (one row for each of the 659 questions, `decisao` = `publicar` | `revisar` | `fora`) and `previsao.txt` (predicted precision and coverage with intervals, then the reasoning).
- **Regeneration:** the repository must have a command that generates `publicacao.csv` from `data/raw/` **without calling a language model**.
- **Embeddings allowed:** Rafael decided on 16/12/2026 to lift the classical-ML-only restriction he had set on 15/12/2026 (recorded in `docs/decisoes.md`); semantic embedding models are allowed in experiments and in the final classifier. The regeneration rule above still applies: the command that writes `publicacao.csv` must not call a language model.
- **Scoring:** a published theme counts as correct if it is the central theme, an extra theme, or a parent or child of one of them. A sibling subtheme is wrong.
- **Evaluation set:** the 100 questions in `folha_verdade.csv` are excluded from evaluation. The sample is random and stratified by discipline, so it has the same mix as the evaluated questions, including out-of-taxonomy ones.

## Data notes

- `questoes.jsonl`: `enunciado_html` is raw HTML. `disciplina_origem` and `assunto_origem` come from the source site and may be wrong. `assunto_origem` can hold several comma-separated subjects, some split into "Parte N".
- Q0001–Q0359 come from the company's own bank, Q0360–Q0659 from recent exams, so the two ranges may behave differently.
- `temas.csv`: a tree via `parent_id` with `nivel` 0 (discipline), 1 (theme) and 2 (subtheme). Exclude `status == "inactive"` rows. `descricao` is mostly auto-generated boilerplate (counts and path), sometimes real prose and sometimes missing, so clean it before using it as a text feature.
- `folha_verdade.csv`: `tema_central_id` is empty when `fora_da_taxonomia == 1`, so pandas loads the column as float. `extras_ids` is `;`-separated and can be empty (NaN).
