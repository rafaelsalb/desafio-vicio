"""Paired and selective experiment evaluation against the case scoring rule.

Paired evaluation promoted from Spec 001 (``docs/specs/001-modelos-simples.md``) after Rafael
approved Stages 1 and 2 on 15/12/2026. Generalized in Spec 003
(``docs/specs/003-estrutura-multimodelos.md``, Stage 1, approved by Rafael on 16/12/2026):
``ExperimentEvaluator`` takes score matrices or ``Predictions`` and a reference per call, and
compares any two experiments; the selective evaluation (precision and coverage at a threshold,
binomial intervals, risk-coverage and nested LOO) comes from the Spec 001 notebook.
"""

from dataclasses import dataclass

import numpy as np
import pandas as pd
from scipy.stats import binomtest
from statsmodels.stats.proportion import proportion_confint

from desafio_vde import scoring
from desafio_vde.modeling.base import Predictions
from desafio_vde.modeling.train import MIN_TRAIN_PUB, select_threshold_for_target

REFERENCE_NAME = "Linha de base: TF-IDF texto × caminho"

# Fixed a priori in Spec 001 (Stage 6) and extended with 0.96 in Spec 013 (production target):
# precision targets around the 95%/96% publication targets, fixed coverage points of the
# risk-coverage curve, and the level of every interval (as in previsao.txt).
PRECISION_TARGETS: tuple[float, ...] = (0.85, 0.90, 0.95, 0.96)
COVERAGE_GRID: tuple[float, ...] = (0.10, 0.20, 0.30, 0.40, 0.50, 0.60, 0.80, 1.00)
CI_LEVEL: float = 0.95

_PAIRED_COLUMNS = [
    "experimento",
    "referência",
    "top1",
    "top1_ref",
    "ganhou",
    "perdeu",
    "p (sinal)",
]


class ExperimentEvaluator:
    """Tracks paired experiment metrics against a reference experiment.

    The default reference is ``REFERENCE_NAME`` (the TF-IDF baseline); ``evaluate``,
    ``compare`` and ``conclude_markdown`` accept another one by name.
    """

    def __init__(
        self,
        questions: pd.DataFrame,
        topics: pd.DataFrame,
        truth: pd.DataFrame,
        *,
        reference_name: str | None = REFERENCE_NAME,
    ) -> None:
        self.labelled = truth[~truth.fora_da_taxonomia]
        self.candidates = topics[topics.nivel > 0]
        self.candidate_ids = self.candidates.index.to_numpy()
        self.parents = scoring.parent_map(topics)
        self.labelled_rows = questions.index.get_indexer(self.labelled.index)
        self.reference_name = reference_name
        self.results: list[dict] = []
        self.top1_hits: dict[str, np.ndarray] = {}

    def is_hit(self, topic_id: int, question_id: str) -> bool:
        """Whether predicting ``topic_id`` counts as correct for ``question_id``."""
        valid = scoring.valid_topics(self.labelled.loc[question_id])
        return scoring.is_correct(topic_id, valid, self.parents)

    def ranked_ids(self, scores: np.ndarray | Predictions, k: int) -> np.ndarray:
        """Top-``k`` candidate ids of the labelled questions, best first."""
        if isinstance(scores, Predictions):
            if scores.k < k:
                raise ValueError(f"predictions keep {scores.k} candidates, {k} requested")
            return scores.candidate_ids[scores.rows(self.labelled.index), :k]
        order = np.argsort(-scores[self.labelled_rows], axis=1, kind="stable")[:, :k]
        return self.candidate_ids[order]

    def compare(self, name: str, reference: str) -> dict:
        """Exact paired sign test (McNemar) on top-1 hits of ``name`` against ``reference``."""
        missing = [n for n in (name, reference) if n not in self.top1_hits]
        if missing:
            raise ValueError(f"not evaluated yet, evaluate before comparing: {missing}")
        cand, ref = self.top1_hits[name], self.top1_hits[reference]
        gained = int((cand & ~ref).sum())
        lost = int((~cand & ref).sum())
        return {
            "experimento": name,
            "referência": reference,
            "top1": int(cand.sum()),
            "top1_ref": int(ref.sum()),
            "ganhou": gained,
            "perdeu": lost,
            "p (sinal)": (
                round(binomtest(gained, gained + lost).pvalue, 3) if gained + lost else 1.0
            ),
        }

    def evaluate(
        self,
        name: str,
        scores: np.ndarray | Predictions,
        *,
        stage: str,
        ks: tuple[int, ...] = (1, 5),
        reference: str | None = None,
    ) -> dict:
        """Score ``scores`` on labelled questions, record the row and return it.

        Top-1 hits are always kept, so any evaluated experiment can enter ``compare``. The row
        names its reference only when it is not the default one.
        """
        explicit = reference is not None
        reference = reference if explicit else self.reference_name
        ids = self.ranked_ids(scores, max(ks))
        hits_by_rank = np.array(
            [
                [self.is_hit(int(topic_id), qid) for topic_id in ids[n]]
                for n, qid in enumerate(self.labelled.index)
            ]
        )
        row: dict = {"etapa": stage, "experimento": name}
        for k in ks:
            row[f"top{k}"] = int(hits_by_rank[:, :k].any(axis=1).sum())
        self.top1_hits[name] = hits_by_rank[:, 0]
        top1 = ids[:, 0]
        row["subtema_no_top1"] = round(float((self.candidates.nivel.loc[top1] == 2).mean()), 2)
        if reference is not None and name != reference:
            paired = self.compare(name, reference)
            if explicit and reference != self.reference_name:
                row["referência"] = reference
            row["ganhou"], row["perdeu"] = paired["ganhou"], paired["perdeu"]
            row["p (sinal)"] = paired["p (sinal)"]
        self.results.append(row)
        return row

    def conclude_markdown(
        self, rows: list[dict], what: str, *, reference: str | None = None
    ) -> str:
        """Automatic conclusion in Portuguese computed directly from ``rows``, against
        ``reference`` (the default reference when omitted)."""
        reference = self.reference_name if reference is None else reference
        if reference is None:
            raise ValueError("a reference is needed to write the conclusion")
        base = next(row for row in self.results if row["experimento"] == reference)
        label = "Linha de base" if reference == REFERENCE_NAME else f"Referência (`{reference}`)"
        ref_word = "linha de base" if reference == REFERENCE_NAME else "referência"
        table = pd.DataFrame(rows)
        paired = pd.DataFrame(
            [
                self.compare(r["experimento"], reference)
                for r in rows
                if r["experimento"] != reference
            ],
            columns=_PAIRED_COLUMNS,
        )
        n = len(table)
        total = len(self.labelled)
        lines = [
            (
                f"**Conclusão automática ({what}),** calculada a partir da tabela acima. "
                f"{label}: {base['top1']}/{total} no 1º colocado e "
                f"{base['top5']}/{total} nos 5 primeiros."
            ),
            "",
        ]
        for column, description in (("top1", "No 1º colocado"), ("top5", "Nos 5 primeiros")):
            better = int((table[column] > base[column]).sum())
            worse = int((table[column] < base[column]).sum())
            lines.append(
                f"- {description}: melhor que a {ref_word} em {better} de {n} pontos da "
                f"grade, igual em {n - better - worse} e pior em {worse} (de "
                f"{table[column].min()} a {table[column].max()}/{total})."
            )
        better = int((table.top1 > base["top1"]).sum())
        if better == n:
            verdict = "o ganho no 1º colocado vale em toda a grade"
        elif better == 0:
            verdict = "nenhum ponto da grade melhora o 1º colocado"
        else:
            verdict = "o resultado no 1º colocado depende do ponto da grade"
        lines.append(f"- Em resumo, {verdict}.")
        significant = int((paired["p (sinal)"] < 0.05).sum())
        lines.append(
            f"- Teste do sinal no 1º colocado: {significant} de {n} pontos têm p < 0,05; "
            f"por acaso, sem efeito nenhum, seriam esperados cerca de {0.05 * n:.1f}. "
            f"Questões ganhas por ponto: de {paired.ganhou.min()} a {paired.ganhou.max()}; "
            f"perdidas: de {paired.perdeu.min()} a {paired.perdeu.max()}."
        )
        lines.append(
            f"- Subtema no 1º colocado: de {table.subtema_no_top1.min():.0%} a "
            f"{table.subtema_no_top1.max():.0%} das questões "
            f"({ref_word}: {base['subtema_no_top1']:.0%})."
        )
        return "\n".join(lines)

    def summary(self) -> pd.DataFrame:
        """All evaluated rows accumulated so far."""
        return pd.DataFrame(self.results)


def binomial_cis(k: int, n: int, *, level: float = CI_LEVEL) -> dict:
    """Two-sided Wilson and exact Clopper-Pearson intervals for ``k`` successes in ``n``."""
    if n == 0:
        return {
            "wilson_inf": np.nan,
            "wilson_sup": np.nan,
            "exato_inf": np.nan,
            "exato_sup": np.nan,
        }
    w_lo, w_hi = proportion_confint(k, n, alpha=1 - level, method="wilson")
    e_lo, e_hi = proportion_confint(k, n, alpha=1 - level, method="beta")
    return {"wilson_inf": w_lo, "wilson_sup": w_hi, "exato_inf": e_lo, "exato_sup": e_hi}


def selective_summary(published: np.ndarray, hits: np.ndarray, is_fora: np.ndarray) -> dict:
    """Precision and coverage of a publication mask over labelled questions.

    Publishing a ``fora_da_taxonomia`` question counts as an error (``erros_fora``).
    """
    n_pub = int(published.sum())
    k_pub = int((hits & published).sum())
    fora_pub = int((is_fora & published).sum())
    return {
        "publicadas": n_pub,
        "cobertura": n_pub / len(published),
        "acertos": k_pub,
        "erros_tema": n_pub - k_pub - fora_pub,
        "erros_fora": fora_pub,
        "precisao": k_pub / n_pub if n_pub else np.nan,
        **binomial_cis(k_pub, n_pub),
    }


def risk_coverage(
    confidence: np.ndarray,
    hits: np.ndarray,
    is_fora: np.ndarray,
    *,
    coverages: tuple[float, ...] = COVERAGE_GRID,
    tie_break: np.ndarray | None = None,
) -> pd.DataFrame:
    """Precision at fixed coverages, publishing the most confident first.

    Descriptive only: it chooses no threshold. Ties are broken by ``tie_break`` (higher first),
    then by position.
    """
    n = len(confidence)
    tie_break = np.zeros(n) if tie_break is None else tie_break
    order = np.lexsort((np.arange(n), -tie_break, -confidence))
    rows = []
    for coverage in coverages:
        published = np.zeros(n, dtype=bool)
        published[order[: max(1, round(coverage * n))]] = True
        rows.append({"cobertura_alvo": coverage, **selective_summary(published, hits, is_fora)})
    return pd.DataFrame(rows)


@dataclass(frozen=True)
class FoldSelection:
    """What one outer LOO fold needs: out-of-sample training scores and the held-out question."""

    train_confidence: np.ndarray
    train_hits: np.ndarray
    train_blocked: np.ndarray
    test_confidence: float
    test_hit: bool
    test_blocked: bool


def nested_selective_eval(
    folds: list[FoldSelection],
    is_fora: np.ndarray,
    *,
    targets: tuple[float, ...] = PRECISION_TARGETS,
    min_pub: int = MIN_TRAIN_PUB,
) -> pd.DataFrame:
    """Nested LOO: the threshold of each fold is chosen on its training side only and applied
    to its held-out question. One row per precision target."""
    hits = np.array([fold.test_hit for fold in folds])
    rows = []
    for target in targets:
        thresholds = [
            select_threshold_for_target(
                fold.train_confidence,
                fold.train_hits,
                fold.train_blocked,
                target=target,
                min_pub=min_pub,
            )
            for fold in folds
        ]
        published = np.array(
            [
                (not fold.test_blocked) and fold.test_confidence >= threshold
                for fold, threshold in zip(folds, thresholds, strict=True)
            ]
        )
        finite = [t for t in thresholds if np.isfinite(t)]
        rows.append(
            {
                "alvo": target,
                **selective_summary(published, hits, is_fora),
                "limiar_mediano": float(np.median(finite)) if finite else np.nan,
            }
        )
    return pd.DataFrame(rows)


def format_selective(table: pd.DataFrame) -> pd.DataFrame:
    """Percentages and intervals as text, for display only."""
    shown = table.copy()
    for column in ("cobertura", "precisao", "alvo", "cobertura_alvo"):
        if column in shown:
            shown[column] = shown[column].map(lambda v: "—" if pd.isna(v) else f"{v:.1%}")
    for name, lo, hi in (
        ("IC Wilson", "wilson_inf", "wilson_sup"),
        ("IC exato", "exato_inf", "exato_sup"),
    ):
        shown[name] = [
            "—" if pd.isna(a) else f"[{a:.1%}, {b:.1%}]"
            for a, b in zip(shown[lo], shown[hi], strict=True)
        ]
        shown = shown.drop(columns=[lo, hi])
    return shown


def conclude_selective(table: pd.DataFrame, what: str, n_total: int) -> str:
    """Automatic conclusion in Portuguese of a ``nested_selective_eval`` table."""
    lines = [
        (
            f"**Conclusão automática ({what}),** calculada a partir da tabela acima, em "
            f"{n_total} questões rotuladas."
        ),
        "",
    ]
    for row in table.itertuples():
        if row.publicadas == 0:
            lines.append(f"- Alvo {row.alvo:.0%}: nenhuma questão publicada.")
            continue
        reached = "atinge" if row.precisao >= row.alvo else "não atinge"
        lower = "acima" if row.wilson_inf >= row.alvo else "abaixo"
        lines.append(
            f"- Alvo {row.alvo:.0%}: publica {row.publicadas}/{n_total} ({row.cobertura:.0%}) com "
            f"{row.acertos} acertos, {row.erros_tema} erros de tema e {row.erros_fora} `fora`; "
            f"a precisão fora da amostra ({row.precisao:.1%}) {reached} o alvo, e o limite "
            f"inferior do IC de Wilson ({row.wilson_inf:.1%}) fica {lower} dele."
        )
    return "\n".join(lines)
