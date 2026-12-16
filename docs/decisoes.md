# Classificação de tópicos: decisões e trade-offs

10/12/2026 · Rafael Albuquerque

## Problema e restrições

Preciso classificar 659 questões de concurso de Direito Penal em uma árvore de temas e decidir, para cada uma, entre `publicar`, `revisar` ou `fora`.

- **Regeneração:** um comando do repositório precisa gerar o `publicacao.csv` a partir de `data/raw/` sem chamar modelo de linguagem.
- **Só modelos clássicos:** em 15/12/2026, Rafael decidiu usar apenas modelos clássicos de aprendizado de máquina, **sem LLM e sem embeddings semânticos**. A regra é mais restrita que a de regeneração, e por isso o que a seção 4 do PDF permite deixa de definir a abordagem.
- **Pontuação:** o tema publicado conta como certo se for o tema central, um extra, ou o pai ou filho de um deles. Um subtema irmão conta como erro.
- **Previsão:** além das decisões, entrego a precisão e a cobertura esperadas, com intervalos.
- **Avaliação:** as 100 questões da folha-verdade ficam fora da nota.

## O que observei nos dados

Os metadados de origem não bastam para classificar, e a folha-verdade talvez não represente o conjunto todo.

| Observação | Consequência |
| --- | --- |
| `disciplina_origem` tem 14 valores diferentes; a taxonomia tem 4 disciplinas | É preciso mapear ou detectar disciplinas de fora |
| `assunto_origem` pode estar errado e juntar vários assuntos, alguns em “Parte N” | Serve como pista, não como resposta |
| A `descricao` dos temas é em geral texto automático, e às vezes falta | O título e o caminho são quase o único texto de cada tema |
| 8 das 100 questões rotuladas estão fora da taxonomia | Preciso de uma regra específica para `fora` |
| As 100 rotuladas vêm todas de Q0001–Q0359 (banco próprio) | Não há medida direta sobre as 300 questões recentes |

A especificação diz que a folha-verdade é uma seleção aleatória, estratificada por disciplina. A ausência total de questões recentes não combina com isso, então trato o ponto como risco para a previsão.

## Primeira tentativa: TF-IDF + KNN

Meu primeiro experimento ([`02-tfidf-knn.ipynb`](../notebooks/02-tfidf-knn.ipynb)) não resolveu, mas também não testou a classificação em si. Ele comparou apenas os nomes das disciplinas entre si, com n-gramas de 3 a 5 caracteres, sem usar o texto das questões.

O que aprendi: nomes parecidos podem ter significados bem diferentes. Em relação a Direito Penal, “Direito Processual Penal” e “Direito Penal Militar” receberam similaridades próximas: 0,55 e 0,57. O método ainda colocou o Penal Militar na frente.

Portanto, descartei a similaridade entre nomes como forma de unir disciplinas. Não descartei o TF-IDF aplicado ao texto das questões. Para só 14 valores de origem, uma tabela de mapeamento escrita à mão tende a ser mais simples e auditável.

## Linhas de base medidas

O TF-IDF erra muito ao escolher o tema, mas é bom para reduzir 371 candidatos a cerca de 15. Medi sobre as 92 questões rotuladas que têm tema, com a regra de acerto do case.

| Linha de base | Acertos | Taxa |
| --- | --- | --- |
| Texto da questão × caminho do tema, 1º colocado | 49/92 | 53% |
| O mesmo, algum acerto entre os 5 primeiros | 72/92 | 78% |
| O mesmo, algum acerto entre os 15 primeiros | 84/92 | 91% |
| Questão rotulada mais próxima (deixando uma de fora) | 40/92 | 43% |
| `assunto_origem` idêntico a um título de tema | 28/70 | 40% |

Na última linha, o denominador são as 70 questões em que houve correspondência. Acrescentar o `assunto_origem` ao texto piorou o 1º colocado (46/92) e os 5 primeiros (68/92).

**Como medi:** enunciado sem HTML, comando e alternativas. Nas três primeiras linhas, n-gramas de 3 a 5 caracteres. Na quarta, palavras e pares de palavras. Desde 10/12/2026, o texto passa pela limpeza aprovada na [Spec 002](specs/002-limpeza-texto-baseline.md) (ver [Limpeza de texto](#limpeza-de-texto)). Antes dela, os 5 primeiros eram 71/92 (66/92 com `assunto_origem`); as outras linhas não mudaram.

**Limites:** é um teste rápido, sem ajuste de parâmetros, em poucas questões e todas do banco próprio. As taxas servem para comparar caminhos, não como previsão de precisão.

**Para reproduzir** ([`baselines.py`](../scripts/baselines.py)):

```bash
uv run python scripts/baselines.py
```

## Alternativas e trade-offs

Em conversa anterior, o **Claude sugeriu** começar por recuperação seguida de reordenação, apoiada em descrições melhores dos temas. **Essa foi uma sugestão do agente, não uma decisão tomada por Rafael** — a abordagem do classificador continua em aberto.

| Alternativa | Ganho esperado | Custo ou risco | Situação |
| --- | --- | --- | --- |
| Recuperar e reordenar: TF-IDF ou BM25 sugere 15 temas, um modelo simples escolhe | Reproduzível, barato e explicável | Só 92 exemplos para treinar; o que ficar fora dos 15 se perde | Sugestão do Claude (não adotada) |
| Descrições dos temas e regras escritas à mão (palavras-chave, números de lei) | Regras como “Lei 11.340” → Maria da Penha podem ser muito precisas | Trabalho manual; risco de ajustar demais à folha-verdade | Sugestão em aberto |
| Embeddings locais (BGE-M3, multilingual-e5), combinados com TF-IDF | Aproxima textos com o mesmo sentido e palavras diferentes | Dependência pesada; pode contar como “modelo de linguagem” | Descartada por Rafael em 15/12/2026: só modelos clássicos |
| LLM fora do pipeline: classifica uma vez e as respostas são versionadas | Provavelmente a maior precisão (hipótese, não medida) | Pode contrariar a intenção da regra; a regeneração só repete respostas | Descartada por Rafael em 15/12/2026: só modelos clássicos |

Na sugestão do Claude, o reordenador usaria:

1. a similaridade entre o texto da questão e o tema;
2. a correspondência com `assunto_origem`;
3. a concordância de disciplina;
4. a similaridade com as questões já rotuladas.

## Limpeza de texto

A pedido de Rafael, a [Spec 002](specs/002-limpeza-texto-baseline.md) mediu a limpeza dos artefatos encontrados na auditoria de texto, uma regra por vez e todas juntas. Em 10/12/2026, **Rafael aprovou a variação L5b**:

- HTML lido com um parser que ignora `<style>`, `<script>` e `<xml>` (L1);
- `\n`, `\t` e `\r` literais trocados por espaço (L2);
- artefatos de PDF e OCR corrigidos (L3);
- prefixos numéricos e os 10 erros de grafia de `temas.csv` corrigidos nos títulos, nos caminhos e também em `assunto_origem` (L4b).

Efeito medido nas 92 questões: o 1º colocado não muda (49/92); os 5 primeiros passam de 71 para 72/92, e de 66 para 68/92 com `assunto_origem`. A correção dos erros de grafia só nos temas (L4a) teria reduzido as correspondências exatas de `assunto_origem` de 28/70 para 26/65; aplicá-la também a `assunto_origem` (L4b) as mantém em 28/70. O código está em `desafio_vde/features.py`, e as linhas de base acima já usam o texto limpo.

## Plano de experimentos

Os planos ficam em specs, em [`docs/specs/`](specs/). Em 10/12/2026, o **Claude sugeriu** um plano de experimentos com modelos simples, e Rafael o aceitou com a ordem de execução: [Spec 001](specs/001-modelos-simples.md). Em 15/12/2026, após rodar as etapas 1 e 2 no notebook com o texto limpo da Spec 002, **Rafael aprovou a promoção dos blocos que funcionaram e descartou o prior de popularidade (`E2`)**:

- **Descartado (`E2`):** o prior pelas contagens do site de origem piorou o 1º colocado tanto isolado quanto combinado ao valor esperado.
- **Mantidos e promovidos para `desafio_vde/`:** avaliação pareada (`evaluation.py`), recuo para o tema pai `E1a` e `E1c` (`hierarchy.py`), indexação pela subárvore `E4`, `BM25` (`word` e `char_wb` com IDF do corpus conjunto; normalização `b ≥ 0,5` necessária para `char_wb`) e `TF-IDF` (`retrieval.py`). Todos ficam ativos para combinação nas próximas etapas da [Spec 001](specs/001-modelos-simples.md), sem escolher ainda um único classificador final.

## Decisão de publicação e previsão

Qualquer alternativa precisa estimar a chance de acerto de cada questão. É essa estimativa que separa `publicar` de `revisar`.

- **Limiar:** publicar só acima de um valor de confiança. Subir o limiar tende a aumentar a precisão e reduzir a cobertura. O valor ainda não foi definido.
- **Fora da taxonomia:** precisa de um sinal próprio, como pontuação máxima baixa ou disciplina de origem estranha à árvore.
- **Previsão:** a mesma estimativa de confiança alimenta o `previsao.txt`.
- **Questões recentes:** o **Claude sugeriu** rotular à mão de 30 a 50 delas, para conferir se as taxas do banco próprio se mantêm. É uma sugestão do agente, ainda **não adotada** por Rafael.

## Situação atual e próximos passos

Ainda não há pipeline de classificação. Tenho a análise exploratória, o experimento com os nomes das disciplinas e o teste rápido acima. Sugestões de agentes que forem de fato aceitas por mim passam a ser registradas em [`docs/sugestoes-aceitas.md`](sugestoes-aceitas.md).

- [x] Levar o script das linhas de base para o repositório, para que os números sejam reproduzíveis.
- [x] Decidir se LLM ou embeddings locais entram: não entram. Em 15/12/2026, Rafael decidiu usar só modelos clássicos, o que dispensa conferir esse ponto na seção 4 do PDF.
- [ ] Escolher a abordagem de classificação (a sugestão do Claude de recuperação com reordenação é apenas uma das opções em análise).
- [ ] Executar a [Spec 001](specs/001-modelos-simples.md), na ordem combinada (etapas 1 e 2 concluídas em 15/12/2026; etapa 3 aguarda o início indicado por Rafael).
- [ ] Avaliar se vale escrever descrições e regras para os temas.
- [ ] Decidir se vale rotular de 30 a 50 questões recentes (sugestão do Claude, em aberto).
- [ ] Definir o limiar de publicação e a regra de `fora`.
