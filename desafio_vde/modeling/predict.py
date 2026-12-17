"""Generates ``publicacao.csv`` from ``data/raw/`` without calling a language model.

Usage: ``make publicacao`` (or ``uv run python -m desafio_vde.modeling.predict``). Since Spec 003
(Stage 3, approved by Rafael on 16/12/2026), ``--model NAME`` runs any registered model: the
default ``e34-null-lex`` (``DEFAULT_MODEL``) with ``PUBLICATION_TARGET = 0.96`` (Spec 012) writes
``publicacao.csv`` at the repository root, any other model writes ``reports/publicacao-<NAME>.csv``
unless ``--output-path`` is given.
"""

from pathlib import Path
from typing import Annotated

from loguru import logger
import numpy as np
import pandas as pd
import typer

from desafio_vde.cache import DEFAULT_CACHE_DIR
from desafio_vde.config import PROJ_ROOT, REPORTS_DIR
from desafio_vde.modeling.base import CaseData, Model, Predictions
from desafio_vde.modeling.registry import DEFAULT_MODEL, check_registered, get_model
from desafio_vde.modeling.validation import calibrate_threshold, grouped_loo

app = typer.Typer()

# Production internal calibration target (Spec 009 Req. 6 / Spec 012), distinct from the case
# evaluation threshold TARGET_PRECISION = 0.95 in train.py.
PUBLICATION_TARGET: float = 0.96
COLUMNS = ["decisao", "tema_central_id", "extras_ids", "confianca", "motivo"]
DECISIONS = {"publicar", "revisar", "fora"}


def decide(predictions: Predictions, threshold: float) -> pd.DataFrame:
    """``publicacao.csv`` columns for every question in ``predictions``.

    Guardrails first (``revisar`` with their ``motivo``), then the threshold (``publicar``, or
    ``revisar`` with the confidence, the threshold and the runner-up). Never ``fora``: the rule
    approved in Spec 001 has zero automatic ``fora`` predictions.
    """
    rows = []
    for ids, confidence, blocked, reason in zip(
        predictions.candidate_ids,
        predictions.confidence,
        predictions.blocked,
        predictions.reasons,
        strict=True,
    ):
        if blocked:
            decision, motivo = "revisar", reason
        elif confidence >= threshold:
            decision, motivo = "publicar", ""
        else:
            runner_up = f" (2º candidato: {int(ids[1])})" if len(ids) > 1 else ""
            decision = "revisar"
            motivo = f"confiança {confidence:.2f} abaixo do limiar {threshold:.2f}{runner_up}"
        rows.append(
            {
                "decisao": decision,
                "tema_central_id": int(ids[0]),
                "extras_ids": [],
                "confianca": round(float(np.clip(confidence, 0.0, 1.0)), 4),
                "motivo": motivo,
            }
        )
    result = pd.DataFrame(rows, index=predictions.question_ids)[COLUMNS]
    result["tema_central_id"] = result["tema_central_id"].astype("Int64")
    return result


def classify_with(
    model: Model, data: CaseData, *, target: float = PUBLICATION_TARGET
) -> tuple[pd.DataFrame, float]:
    """Decisions for every question and the threshold used.

    The threshold is calibrated on the grouped LOO of ``model``; the model is then refitted on
    all labels and ``decide`` applies the guardrails and the threshold.
    """
    threshold = calibrate_threshold(grouped_loo(model, data), data, target=target)
    return decide(model.fit(data, data.truth.index).predict(data), threshold), threshold


def classify(questions: pd.DataFrame, topics: pd.DataFrame, truth: pd.DataFrame) -> pd.DataFrame:
    """One row per question, indexed by ``id``, with the ``COLUMNS``.

    ``tema_central_id`` is a nullable integer and ``extras_ids`` a list of ints, as in
    ``load_folha_verdade()``. Runs ``DEFAULT_MODEL`` (``e34-null-lex``) at ``PUBLICATION_TARGET``
    (``0.96``), with ``revisar`` guardrails and zero automatic ``fora``.
    """
    publicacao, _ = classify_with(
        get_model(DEFAULT_MODEL), CaseData(questions, topics, truth), target=PUBLICATION_TARGET
    )
    return publicacao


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


def default_output(model_name: str) -> Path:
    """``publicacao.csv`` at the repository root for the default model, ``reports/`` otherwise."""
    if model_name == DEFAULT_MODEL:
        return PROJ_ROOT / "publicacao.csv"
    return REPORTS_DIR / f"publicacao-{model_name}.csv"


def run_predict(
    model_name: str = DEFAULT_MODEL,
    output_path: Path | None = None,
    *,
    target: float = PUBLICATION_TARGET,
    cache: bool = True,
) -> tuple[Path, float]:
    """Writes the decisions of ``model_name`` for every question; returns the path and threshold."""
    data = CaseData.load(cache_dir=DEFAULT_CACHE_DIR if cache else None)
    publicacao, threshold = classify_with(get_model(model_name), data, target=target)
    validate_publicacao(publicacao, data.questions, data.topics)
    path = default_output(model_name) if output_path is None else output_path
    path.parent.mkdir(parents=True, exist_ok=True)
    write_publicacao(publicacao, path)
    return path, threshold


@app.command()
def main(
    model: Annotated[str, typer.Option(help="Registered model name.")] = DEFAULT_MODEL,
    output_path: Annotated[
        Path | None,
        typer.Option(help=f"Default: publicacao.csv for {DEFAULT_MODEL}, reports/ otherwise."),
    ] = None,
    target: Annotated[
        float,
        typer.Option(help="Internal precision target for threshold calibration."),
    ] = PUBLICATION_TARGET,
    cache: Annotated[
        bool,
        typer.Option("--cache/--no-cache", help="Use disk cache for score matrices."),
    ] = True,
) -> None:
    check_registered([model])
    path, threshold = run_predict(model, output_path, target=target, cache=cache)
    logger.success(
        f"{model} (target {target:.0%}, threshold {threshold:.4f}): decisions written to {path}"
    )


if __name__ == "__main__":
    app()
