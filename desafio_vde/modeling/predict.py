"""Gera ``publicacao.csv`` a partir de ``data/raw/``, sem chamar modelo de linguagem.

Uso: ``make publicacao`` (ou ``uv run python -m desafio_vde.modeling.predict``).
"""

from pathlib import Path

from loguru import logger
import pandas as pd
import typer

from desafio_vde.config import PROJ_ROOT
from desafio_vde.dataset import load_folha_verdade, load_questoes, load_temas

app = typer.Typer()

COLUNAS = ["decisao", "tema_central_id", "extras_ids", "confianca", "motivo"]
DECISOES = {"publicar", "revisar", "fora"}


def classifica(questoes: pd.DataFrame, temas: pd.DataFrame, folha: pd.DataFrame) -> pd.DataFrame:
    """Uma linha por questão, indexada por ``id``, com as ``COLUNAS``.

    ``tema_central_id`` é inteiro anulável e ``extras_ids`` é lista de inteiros,
    como em ``load_folha_verdade()``.
    """
    raise NotImplementedError("o classificador ainda não foi implementado")


def valida_publicacao(
    publicacao: pd.DataFrame, questoes: pd.DataFrame, temas: pd.DataFrame
) -> None:
    """Falha se ``publicacao`` não segue o formato de ``data/raw/LEIA-ME.md``."""
    problemas = []
    if sorted(publicacao.index) != sorted(questoes.index):
        problemas.append("precisa ter exatamente uma linha por questão de questoes.jsonl")
    if faltam := set(COLUNAS) - set(publicacao.columns):
        problemas.append(f"faltam as colunas {sorted(faltam)}")
        raise ValueError("; ".join(problemas))

    decisao = publicacao.decisao
    tem_tema = publicacao.tema_central_id.notna()
    sem_motivo = publicacao.motivo.fillna("").str.strip() == ""
    citados = {t for t in publicacao.tema_central_id.dropna()}
    citados |= {t for extras in publicacao.extras_ids for t in extras}
    verificacoes = {
        "decisão fora de publicar/revisar/fora": ~decisao.isin(DECISOES),
        "publicar/revisar sem tema_central_id": decisao.isin({"publicar", "revisar"}) & ~tem_tema,
        "fora com tema_central_id": (decisao == "fora") & tem_tema,
        "revisar/fora sem motivo": decisao.isin({"revisar", "fora"}) & sem_motivo,
        "confianca fora de [0, 1]": ~publicacao.confianca.between(0, 1),
    }
    for descricao, linhas in verificacoes.items():
        if linhas.any():
            problemas.append(f"{descricao}: {', '.join(publicacao.index[linhas][:5])}")
    if inexistentes := citados - set(temas.index):
        problemas.append(f"temas inexistentes ou inativos: {sorted(inexistentes)[:5]}")
    if problemas:
        raise ValueError("; ".join(problemas))


def escreve_publicacao(publicacao: pd.DataFrame, path: Path) -> None:
    """Grava no formato de entrega, com ``extras_ids`` separados por ``;``."""
    saida = publicacao[COLUNAS].sort_index().rename_axis("id").copy()
    saida["tema_central_id"] = saida.tema_central_id.astype("Int64")
    saida["extras_ids"] = saida.extras_ids.map(lambda ids: ";".join(map(str, ids)))
    saida.to_csv(path)


@app.command()
def main(output_path: Path = PROJ_ROOT / "publicacao.csv"):
    questoes, temas, folha = load_questoes(), load_temas(), load_folha_verdade()
    publicacao = classifica(questoes, temas, folha)
    valida_publicacao(publicacao, questoes, temas)
    escreve_publicacao(publicacao, output_path)
    logger.success(f"{len(publicacao)} questões gravadas em {output_path}")


if __name__ == "__main__":
    app()
