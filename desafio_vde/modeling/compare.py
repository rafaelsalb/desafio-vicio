"""Measures registered models the same way and writes the comparison report (Spec 003, Stage 3).

Usage: ``make comparar`` (or ``uv run python -m desafio_vde.modeling.compare``), with
``--model NAME`` (repeatable; all registered models by default), ``--reference NAME`` (default
``e12-reranker``) and ``--output-dir`` (default ``reports/``).

Promoted from ``notebooks/1.2-ra-spec003-estrutura-multimodelos.ipynb`` after Rafael approved
Stage 3 on 16/12/2026. Every model gets the grouped LOO (top-1 and top-5, paired sign test
against the reference), the log-loss of P(top-1 hit) only when its confidence is a probability
(paired Wilcoxon against the reference when the reference has one too, as in the common protocol
of Spec 004), and the nested LOO at each precision target. The files carry no date or timing, so
the same data give the same bytes; timings go to the log only.
"""

from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
import time
from typing import Annotated

from loguru import logger
import numpy as np
import pandas as pd
from scipy.stats import wilcoxon
import typer

from desafio_vde.cache import DEFAULT_CACHE_DIR
from desafio_vde.config import REPORTS_DIR
from desafio_vde.evaluation import (
    ExperimentEvaluator,
    conclude_selective,
    format_selective,
    nested_selective_eval,
)
from desafio_vde.modeling.base import CaseData, Model, Predictions
from desafio_vde.modeling.registry import (
    DEFAULT_REFERENCE,
    MODELS,
    check_registered,
    get_model,
)
from desafio_vde.modeling.validation import grouped_loo, nested_folds, top1_hits

app = typer.Typer()

# Fixed a priori: the clipping of sklearn.metrics.log_loss, so the mean per-question loss is
# scikit-learn's log-loss (checked in the Spec 003 notebook).
LOG_LOSS_EPS: float = float(np.finfo(float).eps)
COMPARISON_STEM: str = "comparacao-modelos"

RANKING_COLUMNS = [
    "modelo",
    "referencia",
    "rotuladas_com_tema",
    "top1",
    "top5",
    "ganhou",
    "perdeu",
    "p_sinal",
]
LOG_LOSS_COLUMNS = [
    "confianca_probabilidade",
    "log_loss",
    "log_loss_ref",
    "melhorou",
    "piorou",
    "p_wilcoxon",
]
COUNT_COLUMNS = ["ganhou", "perdeu", "melhorou", "piorou"]
FLOAT_COLUMNS = ["p_sinal", "log_loss", "log_loss_ref", "p_wilcoxon"]
SELECTIVE_COLUMNS = [
    "modelo",
    "alvo",
    "publicadas",
    "cobertura",
    "acertos",
    "erros_tema",
    "erros_fora",
    "precisao",
    "wilson_inf",
    "wilson_sup",
    "exato_inf",
    "exato_sup",
]


@dataclass(frozen=True)
class Measurement:
    """What ``compare_models`` measured for one model."""

    model: str
    probability: bool
    loo: Predictions
    selective: pd.DataFrame
    seconds: float


def measure(model: Model, data: CaseData) -> Measurement:
    """Grouped LOO and nested LOO of ``model``, with the wall time of both."""
    start = time.perf_counter()
    loo = grouped_loo(model, data)
    is_fora = data.truth.fora_da_taxonomia.to_numpy(dtype=bool)
    selective = nested_selective_eval(nested_folds(model, data), is_fora)
    return Measurement(
        model.name,
        bool(model.confidence_is_probability),
        loo,
        selective,
        time.perf_counter() - start,
    )


def log_loss_per_question(loo: Predictions, data: CaseData) -> np.ndarray:
    """Out-of-sample log-loss of P(top-1 hit) per question; fora questions are never hits."""
    p = np.clip(loo.confidence, LOG_LOSS_EPS, 1 - LOG_LOSS_EPS)
    return np.where(top1_hits(loo, data), -np.log(p), -np.log(1 - p))


def paired_log_loss(losses: np.ndarray, reference_losses: np.ndarray) -> dict:
    """Mean log-loss of both and the two-sided paired Wilcoxon test of the per-question losses."""
    diff = losses - reference_losses
    p_value = wilcoxon(losses, reference_losses).pvalue if diff.any() else 1.0
    return {
        "log_loss": float(losses.mean()),
        "log_loss_ref": float(reference_losses.mean()),
        "melhorou": int((diff < 0).sum()),
        "piorou": int((diff > 0).sum()),
        "p_wilcoxon": round(float(p_value), 3),
    }


def compare_models(
    models: Sequence[Model], data: CaseData, *, reference: str = DEFAULT_REFERENCE
) -> tuple[pd.DataFrame, list[Measurement]]:
    """One row per model and precision target: LOO ranking, log-loss and nested LOO.

    The reference is measured first; every other model is compared with it.
    """
    names = [model.name for model in models]
    if len(set(names)) != len(names):
        raise ValueError(f"model names must be unique: {names}")
    if reference not in names:
        raise ValueError(f"reference {reference!r} is not among the compared models {names}")
    ordered = sorted(models, key=lambda model: model.name != reference)
    measurements = [measure(model, data) for model in ordered]
    evaluator = ExperimentEvaluator(
        data.questions, data.topics, data.truth, reference_name=reference
    )
    first = measurements[0]
    reference_losses = log_loss_per_question(first.loo, data) if first.probability else None
    parts = []
    for m in measurements:
        ranking = evaluator.evaluate(m.model, m.loo, stage="comparar")
        row = {
            "modelo": m.model,
            "referencia": reference,
            "rotuladas_com_tema": len(evaluator.labelled),
            "top1": ranking["top1"],
            "top5": ranking["top5"],
            "ganhou": ranking.get("ganhou"),
            "perdeu": ranking.get("perdeu"),
            "p_sinal": ranking.get("p (sinal)"),
            "confianca_probabilidade": m.probability,
        }
        if m.probability:
            losses = log_loss_per_question(m.loo, data)
            if reference_losses is not None and m.model != reference:
                row |= paired_log_loss(losses, reference_losses)
            else:
                row["log_loss"] = float(losses.mean())
        parts.append(pd.DataFrame([row]).merge(m.selective, how="cross"))
    columns = RANKING_COLUMNS + LOG_LOSS_COLUMNS + list(first.selective.columns)
    table = pd.concat(parts, ignore_index=True).reindex(columns=columns)
    table[COUNT_COLUMNS] = table[COUNT_COLUMNS].astype("Int64")
    table[FLOAT_COLUMNS] = table[FLOAT_COLUMNS].astype(float)
    return table, measurements


def conclude_comparison(table: pd.DataFrame, n_total: int) -> str:
    """Automatic conclusion in Portuguese, written only from a ``compare_models`` table."""
    reference = table.referencia.iloc[0]
    models = table.drop_duplicates("modelo").set_index("modelo")
    others = models.drop(index=reference)
    n_labelled = int(models.rotuladas_com_tema.iloc[0])
    lines = [
        (
            f"**Conclusão automática da comparação,** calculada a partir das tabelas acima: "
            f"{len(models)} modelos, referência `{reference}`, LOO agrupado por `question_id` nas "
            f"{n_total} questões rotuladas ({n_labelled} com tema no ranqueamento)."
        ),
        "",
        "Ranqueamento (1º colocado, teste do sinal pareado contra a referência):",
        "",
    ]
    for name, row in others.iterrows():
        if row.ganhou > row.perdeu:
            direction = "mais"
        elif row.ganhou < row.perdeu:
            direction = "menos"
        else:
            direction = "tantos"
        significance = "significativa" if row.p_sinal < 0.05 else "não significativa"
        lines.append(
            f"- `{name}`: {row.top1}/{n_labelled} no 1º colocado contra "
            f"{models.top1[reference]} de `{reference}`; ganha {row.ganhou} questões e perde "
            f"{row.perdeu} ({direction} acertos que a referência), diferença {significance} no "
            f"teste do sinal (p = {row.p_sinal})."
        )
    if len(others):
        n_significant = int((others.p_sinal < 0.05).sum())
        lines.append(
            f"- {n_significant} de {len(others)} comparações têm p < 0,05; por acaso seriam "
            f"esperadas cerca de {0.05 * len(others):.1f}."
        )
    else:
        lines.append("- Só a referência foi medida; não há comparação pareada.")
    lines += [
        "",
        (
            "Log-loss fora da amostra de P(acerto do 1º colocado), só dos modelos cuja confiança é "
            "uma probabilidade:"
        ),
        "",
    ]
    for name, row in models.iterrows():
        if not row.confianca_probabilidade:
            lines.append(f"- `{name}`: a confiança não é uma probabilidade; sem log-loss.")
        elif pd.isna(row.p_wilcoxon):
            if name == reference:
                suffix = " (a referência)."
            else:
                suffix = "; a referência não tem probabilidade, então não há teste pareado."
            lines.append(f"- `{name}`: log-loss {row.log_loss:.4f}{suffix}")
        else:
            if row.log_loss < row.log_loss_ref:
                direction = "menor"
            elif row.log_loss > row.log_loss_ref:
                direction = "maior"
            else:
                direction = "igual"
            significance = "significativa" if row.p_wilcoxon < 0.05 else "não significativa"
            lines.append(
                f"- `{name}`: log-loss {row.log_loss:.4f}, {direction} que o de `{reference}` "
                f"({row.log_loss_ref:.4f}); perda menor em {row.melhorou} questões e maior em "
                f"{row.piorou}, diferença {significance} no Wilcoxon pareado "
                f"(p = {row.p_wilcoxon})."
            )
    n_tests = int(models.p_wilcoxon.notna().sum())
    if n_tests:
        lines.append(
            f"- {int((models.p_wilcoxon < 0.05).sum())} de {n_tests} testes de log-loss têm "
            f"p < 0,05; por acaso seriam esperados cerca de {0.05 * n_tests:.1f}."
        )
    for name in models.index:
        what = f"`{name}` em LOO aninhado"
        lines += ["", conclude_selective(table[table.modelo == name], what, n_total)]
    return "\n".join(lines)


def markdown_table(frame: pd.DataFrame) -> str:
    """A Markdown table (pandas.to_markdown needs tabulate, a dependency the spec rules out)."""
    shown = frame.astype(object).where(frame.notna(), "—")
    lines = [
        "| " + " | ".join(map(str, frame.columns)) + " |",
        "| " + " | ".join("---" for _ in frame.columns) + " |",
    ]
    lines += ["| " + " | ".join(map(str, row)) + " |" for row in shown.itertuples(index=False)]
    return "\n".join(lines)


def comparison_report(table: pd.DataFrame, n_total: int) -> str:
    """The Markdown report: ranking and log-loss table, nested LOO table and the conclusion."""
    ranking_columns = ["modelo", "top1", "top5", "ganhou", "perdeu", "p_sinal"]
    ranking = table.drop_duplicates("modelo")[ranking_columns + LOG_LOSS_COLUMNS[1:]].copy()
    for column in ("log_loss", "log_loss_ref"):
        ranking[column] = ranking[column].map(lambda v: v if pd.isna(v) else f"{v:.4f}")
    selective = format_selective(table[SELECTIVE_COLUMNS])
    reference = table.referencia.iloc[0]
    sections = [
        "# Comparação de modelos",
        (
            f"Gerado por `make comparar` a partir de `data/raw/`. Referência: `{reference}`. "
            f"Tabela completa em `{COMPARISON_STEM}.csv`."
        ),
        "## Ranqueamento (LOO) e log-loss",
        markdown_table(ranking),
        "## Decisão (LOO aninhado)",
        markdown_table(selective),
        "## Conclusão",
        conclude_comparison(table, n_total),
    ]
    return "\n\n".join(sections) + "\n"


def write_comparison(table: pd.DataFrame, report: str, output_dir: Path) -> tuple[Path, Path]:
    """Writes ``comparacao-modelos.csv`` and ``comparacao-modelos.md`` in ``output_dir``."""
    output_dir.mkdir(parents=True, exist_ok=True)
    csv_path = output_dir / f"{COMPARISON_STEM}.csv"
    md_path = output_dir / f"{COMPARISON_STEM}.md"
    table.to_csv(csv_path, index=False)
    md_path.write_text(report, encoding="utf-8")
    return csv_path, md_path


@app.command()
def main(
    model: Annotated[
        list[str] | None,
        typer.Option(help="Registered model to compare (repeat the option); all by default."),
    ] = None,
    reference: Annotated[
        str, typer.Option(help="Model every other one is compared with.")
    ] = DEFAULT_REFERENCE,
    output_dir: Annotated[
        Path, typer.Option(help="Where the CSV and the Markdown report go.")
    ] = REPORTS_DIR,
    cache: Annotated[
        bool,
        typer.Option("--cache/--no-cache", help="Use disk cache for score matrices."),
    ] = True,
) -> None:
    names = list(dict.fromkeys(model)) if model else list(MODELS)
    check_registered([*names, reference])
    if reference not in names:
        logger.info(f"reference {reference} added to the compared models")
        names = [reference, *names]
    start = time.perf_counter()
    data = CaseData.load(cache_dir=DEFAULT_CACHE_DIR if cache else None)
    models = [get_model(name) for name in names]
    table, measurements = compare_models(models, data, reference=reference)
    report = comparison_report(table, len(data.truth))
    csv_path, md_path = write_comparison(table, report, output_dir)
    for m in measurements:
        logger.info(f"{m.model}: LOO and nested LOO in {m.seconds:.1f} s")
    elapsed = time.perf_counter() - start
    logger.success(f"{len(names)} models compared in {elapsed:.1f} s: {csv_path}, {md_path}")


if __name__ == "__main__":
    app()
