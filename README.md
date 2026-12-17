# desafio-vde

<a target="_blank" href="https://cookiecutter-data-science.drivendata.org/">
    <img src="https://img.shields.io/badge/CCDS-Project%20template-328F97?logo=cookiecutter" />
</a>

Classificação de tópicos em questões de concurso (Direito Penal).

## Setup

Dependencies are managed with `uv` (Python 3.13):

```bash
uv sync
```

See available project commands with:

```bash
make help
```

## Project Organization

```
├── Makefile           <- Convenience commands (`make requirements`, `make lint`, `make publicacao`, etc.)
├── README.md          <- Top-level README for developers using this project
├── data
│   ├── external       <- Data from third-party sources
│   ├── interim        <- Intermediate data that has been transformed
│   ├── processed      <- Final, canonical datasets for modeling
│   └── raw            <- Original, immutable case inputs (mapped as `RAW_DATA_DIR` in config.py)
├── docs               <- Project notes and closed records: decision log (`docs/decisoes.md`) and accepted agent suggestions (`docs/sugestoes-aceitas.md`), both closed on 16/12/2026; new choices live in each spec's Resultados
├── models             <- Trained and serialized models, model predictions, or model summaries
├── notebooks          <- Jupyter notebooks
├── pyproject.toml     <- Project metadata, dependencies (`uv`), and `ruff` configuration
├── references         <- Data dictionaries, manuals, and explanatory materials
├── reports            <- Generated analysis as HTML, PDF, LaTeX, etc.
│   └── figures        <- Generated graphics and figures to be used in reporting
├── scripts            <- Standalone experiment scripts (e.g., `scripts/baselines.py`)
└── desafio_vde        <- Source code for use in this project
    ├── __init__.py             <- Makes desafio_vde a Python module
    ├── config.py               <- Store useful variables and configuration
    ├── dataset.py              <- Case data loaders
    ├── features.py             <- Text cleaning for questions and topics
    ├── modeling
    │   ├── __init__.py
    │   ├── predict.py          <- Generates publicacao.csv (`make publicacao`)
    │   └── train.py            <- Code to train models
    ├── plots.py                <- Code to create visualizations
    └── scoring.py              <- The case's scoring rule (central, extra, parent or child)
```
