"""Generates ``publicacao.csv`` from ``data/raw/`` without calling a language model.

Usage: ``make publicacao`` (or ``uv run python -m desafio_vde.modeling.predict``).
"""

from pathlib import Path

from loguru import logger
import pandas as pd
import typer

from desafio_vde.config import PROJ_ROOT
from desafio_vde.dataset import load_folha_verdade, load_questoes, load_temas

app = typer.Typer()

COLUMNS = ["decisao", "tema_central_id", "extras_ids", "confianca", "motivo"]
DECISIONS = {"publicar", "revisar", "fora"}


def classify(questions: pd.DataFrame, topics: pd.DataFrame, truth: pd.DataFrame) -> pd.DataFrame:
    """One row per question, indexed by ``id``, with the ``COLUMNS``.

    ``tema_central_id`` is a nullable integer and ``extras_ids`` a list of ints,
    as in ``load_folha_verdade()``.
    """
    raise NotImplementedError("the classifier is not implemented yet")


def validate_publicacao(
    publicacao: pd.DataFrame, questions: pd.DataFrame, topics: pd.DataFrame
) -> None:
    """Raises if ``publicacao`` doesn't follow the format in ``data/raw/LEIA-ME.md``."""
    problems = []
    if sorted(publicacao.index) != sorted(questions.index):
        problems.append("must have exactly one row per question in questoes.jsonl")
    if missing := set(COLUMNS) - set(publicacao.columns):
        problems.append(f"missing columns {sorted(missing)}")
        raise ValueError("; ".join(problems))

    decision = publicacao.decisao
    has_topic = publicacao.tema_central_id.notna()
    no_reason = publicacao.motivo.fillna("").str.strip() == ""
    cited = set(publicacao.tema_central_id.dropna())
    cited |= {topic for extras in publicacao.extras_ids for topic in extras}
    checks = {
        "decision not in publicar/revisar/fora": ~decision.isin(DECISIONS),
        "publicar/revisar without tema_central_id": decision.isin({"publicar", "revisar"})
        & ~has_topic,
        "fora with tema_central_id": (decision == "fora") & has_topic,
        "revisar/fora without motivo": decision.isin({"revisar", "fora"}) & no_reason,
        "confianca outside [0, 1]": ~publicacao.confianca.between(0, 1),
    }
    for description, rows in checks.items():
        if rows.any():
            problems.append(f"{description}: {', '.join(publicacao.index[rows][:5])}")
    if unknown := cited - set(topics.index):
        problems.append(f"unknown or inactive topics: {sorted(unknown)[:5]}")
    if problems:
        raise ValueError("; ".join(problems))


def write_publicacao(publicacao: pd.DataFrame, path: Path) -> None:
    """Writes the deliverable format, with ``extras_ids`` separated by ``;``."""
    output = publicacao[COLUMNS].sort_index().rename_axis("id").copy()
    output["tema_central_id"] = output.tema_central_id.astype("Int64")
    output["extras_ids"] = output.extras_ids.map(lambda ids: ";".join(map(str, ids)))
    output.to_csv(path)


@app.command()
def main(output_path: Path = PROJ_ROOT / "publicacao.csv"):
    questions, topics, truth = load_questoes(), load_temas(), load_folha_verdade()
    publicacao = classify(questions, topics, truth)
    validate_publicacao(publicacao, questions, topics)
    write_publicacao(publicacao, output_path)
    logger.success(f"{len(publicacao)} questions written to {output_path}")


if __name__ == "__main__":
    app()
