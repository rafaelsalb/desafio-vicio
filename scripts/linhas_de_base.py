"""Linhas de base sem modelo de linguagem, citadas em ``docs/decisoes.md``.

Mede cada abordagem nas questões da folha-verdade que têm tema, com a regra de
acerto do case (tema central, extra, ou pai/filho de um deles).

Uso: ``uv run python scripts/linhas_de_base.py``
"""

import html
import re
import unicodedata

import numpy as np
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer

from data.load import load_folha_verdade, load_questoes, load_temas


def normaliza(texto: str) -> str:
    """Minúsculas, sem acentos, pontuação ou marcações de "Parte N"."""
    texto = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode()
    texto = re.sub(r"\(?parte\s*\d+\)?", " ", texto.lower())
    return " ".join(re.sub(r"[^a-z0-9]+", " ", texto).split())


def texto_da_questao(questao) -> str:
    """Enunciado, comando e alternativas, sem HTML."""
    partes = [questao.enunciado_html, questao.comando, *questao.alternativas.values()]
    return html.unescape(re.sub(r"<[^>]+>", " ", " ".join(partes)))


def main() -> None:
    questoes, temas, folha = load_questoes(), load_temas(), load_folha_verdade()
    rotuladas = folha[~folha.fora_da_taxonomia]
    candidatos = temas[temas.nivel > 0]
    total = len(rotuladas)
    pais = {tema: int(pai) for tema, pai in temas.parent_id.items() if pd.notna(pai)}

    def acertou(previsto: int, linha) -> bool:
        validos = [int(linha.tema_central_id), *linha.extras_ids]
        return any(
            previsto == tema or pais.get(previsto) == tema or pais.get(tema) == previsto
            for tema in validos
        )

    # 1) assunto_origem idêntico a um título de tema
    titulos: dict[str, list[int]] = {}
    for tema_id, tema in candidatos.iterrows():
        titulos.setdefault(normaliza(tema.titulo), []).append(tema_id)

    def temas_por_assunto(questao_id: str) -> list[int]:
        assuntos = questoes.assunto_origem[questao_id].split(",")
        return [t for a in assuntos for t in titulos.get(normaliza(a), [])]

    correspondencias = acertos = 0
    for questao_id, linha in rotuladas.iterrows():
        if encontrados := temas_por_assunto(questao_id):
            correspondencias += 1
            mais_especifico = max(encontrados, key=lambda t: candidatos.nivel[t])
            acertos += acertou(mais_especifico, linha)
    no_total = sum(bool(temas_por_assunto(i)) for i in questoes.index)
    print(f"assunto_origem = título: {acertos}/{correspondencias} acertos")
    print(f"  há correspondência em {no_total}/{len(questoes)} questões")

    # 2) TF-IDF do texto da questão contra o caminho do tema
    textos = [texto_da_questao(q) for q in questoes.itertuples()]
    caminhos = [c.replace(">", " ") for c in candidatos.caminho]
    posicao = {questao_id: n for n, questao_id in enumerate(questoes.index)}
    variantes = {
        "texto": textos,
        "texto + assunto_origem": [
            texto + f" {assunto}" * 5
            for texto, assunto in zip(textos, questoes.assunto_origem)
        ],
    }
    for nome, documentos in variantes.items():
        vetorizador = TfidfVectorizer(
            analyzer="char_wb",
            ngram_range=(3, 5),
            strip_accents="unicode",
            sublinear_tf=True,
        )
        matriz = vetorizador.fit_transform(documentos + caminhos)
        similaridade = (matriz[: len(questoes)] @ matriz[len(questoes) :].T).toarray()
        for k in (1, 5, 15):
            n = 0
            for questao_id, linha in rotuladas.iterrows():
                melhores = similaridade[posicao[questao_id]].argsort()[::-1][:k]
                n += any(acertou(int(candidatos.index[j]), linha) for j in melhores)
            print(f"TF-IDF [{nome}] entre os {k} primeiros: {n}/{total}")

    # 3) tema da questão rotulada mais próxima, deixando uma de fora
    vetorizador = TfidfVectorizer(
        strip_accents="unicode", sublinear_tf=True, ngram_range=(1, 2), min_df=2
    )
    matriz = vetorizador.fit_transform(textos)
    matriz = matriz[[posicao[i] for i in rotuladas.index]]
    similaridade = (matriz @ matriz.T).toarray()
    np.fill_diagonal(similaridade, -1)
    n = sum(
        acertou(int(rotuladas.tema_central_id.iloc[similaridade[a].argmax()]), linha)
        for a, (_, linha) in enumerate(rotuladas.iterrows())
    )
    print(f"questão rotulada mais próxima: {n}/{total}")


if __name__ == "__main__":
    main()
