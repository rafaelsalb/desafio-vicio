"""Regra de acerto do case, descrita em ``data/raw/LEIA-ME.md``."""

from collections.abc import Iterable

import pandas as pd


def mapa_de_pais(temas: pd.DataFrame) -> dict[int, int]:
    """``{tema_id: parent_id}`` dos temas de ``load_temas()`` que têm pai."""
    return {int(tema): int(pai) for tema, pai in temas.parent_id.items() if pd.notna(pai)}


def temas_validos(linha) -> list[int]:
    """Tema central e extras de uma linha de ``load_folha_verdade()`` com tema."""
    return [int(linha.tema_central_id), *linha.extras_ids]


def acertou(previsto: int, validos: Iterable[int], pais: dict[int, int]) -> bool:
    """Se publicar em ``previsto`` conta como certo.

    Conta quando ``previsto`` é um dos ``validos`` ou pai ou filho de um deles.
    Outro subtema do mesmo tema (um irmão) conta como erro.
    """
    return any(
        previsto == tema or pais.get(previsto) == tema or pais.get(tema) == previsto
        for tema in validos
    )
