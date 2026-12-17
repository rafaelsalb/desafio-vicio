"""Incremental update of ``references/normas/normas.csv`` and ``reports/normas-diff.md``.

Reads the versioned Federal Senate Open Data snapshot (``references/normas/senado_apelidos.csv``)
and the label-free case inputs (``data/raw/questoes.jsonl`` and ``data/raw/temas.csv``),
never reading ``folha_verdade.csv`` and never overwriting ``curado`` rows.
"""

from __future__ import annotations

from collections import Counter
from datetime import date
from pathlib import Path

import pandas as pd
import typer

from desafio_vde.config import REPORTS_DIR
from desafio_vde.modeling.base import CaseData
from desafio_vde.statutes import (
    DEFAULT_NORMAS_CSV,
    DEFAULT_SENADO_CSV,
    compile_registry_matchers,
    ingest_senado_catalog,
    link_to_topics,
    load_registry,
    merge_registry,
    mine_from_questions,
    parse_citations,
    validate_and_build_registry,
    write_registry,
)

COHORT_RECENT_START = "Q0360"
app = typer.Typer(add_completion=False)


def _df_to_md(frame: pd.DataFrame) -> str:
    cols = list(frame.columns)
    header = "| " + " | ".join(str(c) for c in cols) + " |"
    sep = "| " + " | ".join("---" for _ in cols) + " |"
    body = [
        "| " + " | ".join(str(v).replace("|", "\\|").replace("\n", " ") for v in row) + " |"
        for row in frame.itertuples(index=False, name=None)
    ]
    return "\n".join([header, sep, *body])


@app.command()
def main(
    normas_csv: Path = DEFAULT_NORMAS_CSV,
    senado_csv: Path = DEFAULT_SENADO_CSV,
    report_path: Path = REPORTS_DIR / "normas-diff.md",
    updated_on: str = date.today().isoformat(),
) -> None:
    """Update ``normas.csv`` incrementally and write ``reports/normas-diff.md``."""
    data = CaseData.load()
    questions = data.questions
    topics = data.topics
    texts = data.texts

    senado_raw = pd.read_csv(senado_csv, dtype=str).fillna("")
    senado_entries, senado_audit = ingest_senado_catalog(senado_raw, updated_on=updated_on)
    senado_registry = validate_and_build_registry(
        [e.to_csv_row() for e in senado_entries.values()],
        source_name=str(senado_csv),
    )

    mined_entries, _ = mine_from_questions(
        list(questions.index), texts, senado_registry, updated_on=updated_on
    )
    existing_entries = load_registry(normas_csv).entries if normas_csv.exists() else {}
    merged_entries, merge_diff = merge_registry(
        existing_entries, senado_entries, mined_entries, updated_on=updated_on
    )
    write_registry(merged_entries, normas_csv)
    registry = load_registry(normas_csv)

    links_df = link_to_topics(registry, topics)
    links_summary = (
        links_df.groupby("norma_id")
        .agg(
            n_temas=("tema_id", "nunique"),
            n_nivel1=("nivel", lambda s: int((s == 1).sum())),
            n_nivel2=("nivel", lambda s: int((s == 2).sum())),
            metodos=("metodo", lambda s: ", ".join(sorted(set(s)))),
        )
        .reset_index()
        .sort_values(["n_temas", "norma_id"], ascending=[False, True])
    )
    links_summary["nomes"] = links_summary["norma_id"].map(
        lambda nid: "; ".join(registry.entries[nid].nomes[:2]) if nid in registry.entries else ""
    )

    matchers = compile_registry_matchers(registry)
    linked_norm_ids = set(links_df["norma_id"])
    per_question_rows: list[dict[str, object]] = []
    cited_in_reg_counter: Counter[str] = Counter()
    cited_unregistered_counter: Counter[str] = Counter()

    for qid, text in zip(questions.index, texts, strict=True):
        refs = parse_citations(text, registry, matchers=matchers)
        resolved_in_reg = {r.resolved_id for r in refs if r.resolved_id in registry.entries}
        resolved_linked = {nid for nid in resolved_in_reg if nid in linked_norm_ids}
        unreg = {r.norma_id for r in refs if r.resolved_id not in registry.entries and r.via != "sumula"}
        sumulas = {r.norma_id for r in refs if r.via == "sumula"}
        for nid in resolved_in_reg:
            cited_in_reg_counter[nid] += 1
        for nid in unreg:
            cited_unregistered_counter[nid] += 1
        per_question_rows.append(
            {
                "question_id": qid,
                "coorte": "recentes" if qid >= COHORT_RECENT_START else "banco",
                "has_any_ref": len(refs) > 0,
                "has_reg_norm": len(resolved_in_reg) > 0,
                "has_linked_norm": len(resolved_linked) > 0,
                "has_sumula": len(sumulas) > 0,
                "has_unregistered": len(unreg) > 0,
            }
        )

    q_stats = pd.DataFrame(per_question_rows)

    def _cohort_row(label: str, sub: pd.DataFrame) -> dict[str, object]:
        n = len(sub)
        return {
            "grupo": label,
            "n_questoes": n,
            "com_citacao": f"{int(sub.has_any_ref.sum())}/{n} ({100 * sub.has_any_ref.mean():.1f}%)",
            "com_norma_no_registro": f"{int(sub.has_reg_norm.sum())}/{n} ({100 * sub.has_reg_norm.mean():.1f}%)",
            "com_norma_ligada_a_tema": f"{int(sub.has_linked_norm.sum())}/{n} ({100 * sub.has_linked_norm.mean():.1f}%)",
            "com_sumula": f"{int(sub.has_sumula.sum())}/{n} ({100 * sub.has_sumula.mean():.1f}%)",
            "com_citacao_sem_norma": f"{int(sub.has_unregistered.sum())}/{n} ({100 * sub.has_unregistered.mean():.1f}%)",
        }

    cohort_table = pd.DataFrame(
        [
            _cohort_row("Total (659)", q_stats),
            _cohort_row("Banco próprio (Q0001–Q0359)", q_stats[q_stats.coorte == "banco"]),
            _cohort_row("Concursos recentes (Q0360–Q0659)", q_stats[q_stats.coorte == "recentes"]),
        ]
    )

    cited_without_link = pd.DataFrame(
        [
            {
                "norma_id": nid,
                "n_questoes": cnt,
                "origem": registry.entries[nid].origem,
                "nomes": "; ".join(registry.entries[nid].nomes[:3]),
                "siglas": "; ".join(registry.entries[nid].siglas),
            }
            for nid, cnt in cited_in_reg_counter.most_common()
            if nid not in linked_norm_ids
        ]
    )

    report_lines = [
        "# Relatório do registro de normas (`normas-diff.md`)",
        "",
        "Gerado por `make normas` a partir do instantâneo oficial do Senado Federal "
        "(`references/normas/senado_apelidos.csv`) e de `data/raw/` (sem rótulos).",
        "",
        "## Resumo do registro",
        f"- Normas em `references/normas/normas.csv`: `{len(registry.entries)}`",
        f"- Normas novas nesta execução: `{len(merge_diff['new_norms'])}`",
        f"- Apelidos novos acrescentados a normas existentes: `{len(merge_diff['new_aliases'])}`",
        f"- Siglas novas acrescentadas a normas existentes: `{len(merge_diff['new_siglas'])}`",
        f"- Linhas `curado` preservadas intactas: `{len(merge_diff['skipped_curado'])}`",
        f"- Normas ligadas a pelo menos 1 tema ativo: `{links_df['norma_id'].nunique()}` (`{len(links_df)}` ligações)",
        f"- Colisões de apelidos descartadas na ingestão do Senado: `{len(senado_audit['dropped_ambiguous_aliases'])}`",
        f"- Colisões de siglas descartadas na ingestão do Senado: `{len(senado_audit['dropped_ambiguous_siglas'])}`",
        "",
        "## Cobertura nas 659 questões (sem rótulos)",
        "",
        _df_to_md(cohort_table),
        "",
        "## Citações sem norma resolvida no registro (excluindo súmulas)",
    ]
    if cited_unregistered_counter:
        for nid, cnt in cited_unregistered_counter.most_common(30):
            report_lines.append(f"- `{nid}`: {cnt} questões")
    else:
        report_lines.append("- Nenhuma.")

    report_lines.extend(["", "## Normas citadas nas questões sem tema ligado em `temas.csv`"])
    if not cited_without_link.empty:
        report_lines.append("")
        report_lines.append(_df_to_md(cited_without_link.head(30)))
    else:
        report_lines.append("- Nenhuma.")

    report_lines.extend(["", "## Ligações `norma_id -> tema_id` (resumo por norma)", ""])
    report_lines.append(
        _df_to_md(links_summary[["norma_id", "nomes", "n_temas", "n_nivel1", "n_nivel2", "metodos"]])
    )
    report_lines.append("")

    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text("\n".join(report_lines), encoding="utf-8")
    typer.echo(
        f"normas: {len(registry.entries)} entries "
        f"(+{len(merge_diff['new_norms'])} new, {len(merge_diff['skipped_curado'])} curado preserved), "
        f"{links_df['norma_id'].nunique()} linked to {links_df['tema_id'].nunique()} topics."
    )


if __name__ == "__main__":
    app()
