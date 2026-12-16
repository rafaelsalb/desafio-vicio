"""Generates ``publicacao.csv`` from ``data/raw/`` without calling a language model.

Usage: ``make publicacao`` (or ``uv run python -m desafio_vde.modeling.predict``).
"""

from pathlib import Path

from loguru import logger
import numpy as np
import pandas as pd
import typer

from desafio_vde.config import PROJ_ROOT
from desafio_vde.dataset import load_folha_verdade, load_questoes, load_temas
from desafio_vde.modeling.train import (
    build_reranker_pool,
    fit_reranker,
    has_discipline_conflict,
    score_reranker,
)

app = typer.Typer()

COLUMNS = ["decisao", "tema_central_id", "extras_ids", "confianca", "motivo"]
DECISIONS = {"publicar", "revisar", "fora"}


def classify(questions: pd.DataFrame, topics: pd.DataFrame, truth: pd.DataFrame) -> pd.DataFrame:
    """One row per question, indexed by ``id``, with the ``COLUMNS``.

    ``tema_central_id`` is a nullable integer and ``extras_ids`` a list of ints,
    as in ``load_folha_verdade()``. Implements the approved Spec 001 Stage 5 pipeline:
    ``E8 RRF (k = 60, subárvore) + E1a`` top-15 pool -> ``E12`` 5-feature L2 reranker
    (``C = 1.0``) -> LOO-calibrated 95% threshold with ``revisar`` guardrails and zero
    automatic ``fora`` predictions.
    """
    pool = build_reranker_pool(questions, topics)
    reranker = fit_reranker(pool, questions, topics, truth)
    _, top1_col, top2_col, p_top1 = score_reranker(reranker, pool)
    cand_disc = pool.candidates["disciplina"].astype(str).to_numpy()

    rows = []
    for i in range(len(questions)):
        tema_id = int(pool.candidate_ids[top1_col[i]])
        runner_up_id = int(pool.candidate_ids[top2_col[i]])
        conf = round(float(np.clip(p_top1[i], 0.0, 1.0)), 4)
        pred_disc = cand_disc[top1_col[i]]
        disc_src = pool.disc_clean[i]

        if pool.has_img[i]:
            decisao = "revisar"
            motivo = "enunciado contém imagem (<img>)"
        elif pool.unknown_disc[i]:
            decisao = "revisar"
            motivo = f"disciplina_origem fora da taxonomia ({disc_src or 'vazia'})"
        elif has_discipline_conflict(disc_src, pred_disc):
            decisao = "revisar"
            motivo = f"conflito entre disciplina_origem ({disc_src}) e tema previsto ({pred_disc})"
        elif p_top1[i] >= reranker.threshold:
            decisao = "publicar"
            motivo = ""
        else:
            decisao = "revisar"
            motivo = (
                f"confiança {p_top1[i]:.2f} abaixo do limiar {reranker.threshold:.2f} "
                f"(2º candidato: {runner_up_id})"
            )

        rows.append(
            {
                "decisao": decisao,
                "tema_central_id": tema_id,
                "extras_ids": [],
                "confianca": conf,
                "motivo": motivo,
            }
        )

    result = pd.DataFrame(rows, index=questions.index)[COLUMNS]
    result["tema_central_id"] = result["tema_central_id"].astype("Int64")
    return result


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
