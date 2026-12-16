"""Paired experiment evaluation against the case scoring rule.

Promoted from Spec 001 (``docs/specs/001-modelos-simples.md``) after Rafael approved Stages 1
and 2 on 15/12/2026. Evaluates score matrices (questions x candidates) on the labelled
in-taxonomy questions using ``desafio_vde.scoring.is_correct`` and compares each variant to
the baseline with an exact paired sign test (McNemar).
"""

import numpy as np
import pandas as pd
from scipy.stats import binomtest

from desafio_vde import scoring

REFERENCE_NAME = "Linha de base: TF-IDF texto × caminho"


class ExperimentEvaluator:
    """Tracks paired experiment metrics against a reference score matrix."""

    def __init__(
        self,
        questions: pd.DataFrame,
        topics: pd.DataFrame,
        truth: pd.DataFrame,
        *,
        reference_name: str = REFERENCE_NAME,
    ) -> None:
        self.labelled = truth[~truth.fora_da_taxonomia]
        self.candidates = topics[topics.nivel > 0]
        self.candidate_ids = self.candidates.index.to_numpy()
        self.parents = scoring.parent_map(topics)
        row_of = {question_id: n for n, question_id in enumerate(questions.index)}
        self.labelled_rows = np.array([row_of[question_id] for question_id in self.labelled.index])
        self.reference_name = reference_name
        self.results: list[dict] = []
        self.top1_hits: dict[str, np.ndarray] = {}

    def is_hit(self, topic_id: int, question_id: str) -> bool:
        """Whether predicting ``topic_id`` counts as correct for ``question_id``."""
        valid = scoring.valid_topics(self.labelled.loc[question_id])
        return scoring.is_correct(topic_id, valid, self.parents)

    def evaluate(
        self,
        name: str,
        scores: np.ndarray,
        *,
        stage: str,
        ks: tuple[int, ...] = (1, 5),
    ) -> dict:
        """Score ``scores`` on labelled questions, record the row and return it."""
        order = np.argsort(-scores[self.labelled_rows], axis=1, kind="stable")
        row: dict = {"etapa": stage, "experimento": name}
        for k in ks:
            hits = np.array(
                [
                    any(self.is_hit(int(self.candidate_ids[j]), qid) for j in order[n, :k])
                    for n, qid in enumerate(self.labelled.index)
                ]
            )
            row[f"top{k}"] = int(hits.sum())
            if k == 1:
                self.top1_hits[name] = hits
        top1 = self.candidate_ids[order[:, 0]]
        row["subtema_no_top1"] = round(float((self.candidates.nivel.loc[top1] == 2).mean()), 2)
        if name != self.reference_name:
            reference = self.top1_hits[self.reference_name]
            gained = int((self.top1_hits[name] & ~reference).sum())
            lost = int((~self.top1_hits[name] & reference).sum())
            row["ganhou"], row["perdeu"] = gained, lost
            row["p (sinal)"] = (
                round(binomtest(gained, gained + lost).pvalue, 3) if gained + lost else 1.0
            )
        self.results.append(row)
        return row

    def conclude_markdown(self, rows: list[dict], what: str) -> str:
        """Automatic conclusion in Portuguese computed directly from ``rows``."""
        base = next(row for row in self.results if row["experimento"] == self.reference_name)
        table = pd.DataFrame(rows)
        n = len(table)
        total = len(self.labelled)
        lines = [
            (
                f"**Conclusão automática ({what}),** calculada a partir da tabela acima. "
                f"Linha de base: {base['top1']}/{total} no 1º colocado e "
                f"{base['top5']}/{total} nos 5 primeiros."
            ),
            "",
        ]
        for column, description in (("top1", "No 1º colocado"), ("top5", "Nos 5 primeiros")):
            better = int((table[column] > base[column]).sum())
            worse = int((table[column] < base[column]).sum())
            lines.append(
                f"- {description}: melhor que a linha de base em {better} de {n} pontos da "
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
        significant = int((table["p (sinal)"] < 0.05).sum())
        lines.append(
            f"- Teste do sinal no 1º colocado: {significant} de {n} pontos têm p < 0,05; "
            f"por acaso, sem efeito nenhum, seriam esperados cerca de {0.05 * n:.1f}. "
            f"Questões ganhas por ponto: de {table.ganhou.min()} a {table.ganhou.max()}; "
            f"perdidas: de {table.perdeu.min()} a {table.perdeu.max()}."
        )
        lines.append(
            f"- Subtema no 1º colocado: de {table.subtema_no_top1.min():.0%} a "
            f"{table.subtema_no_top1.max():.0%} das questões "
            f"(linha de base: {base['subtema_no_top1']:.0%})."
        )
        return "\n".join(lines)

    def summary(self) -> pd.DataFrame:
        """All evaluated rows accumulated so far."""
        return pd.DataFrame(self.results)
