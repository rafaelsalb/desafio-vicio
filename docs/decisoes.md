# Classificação de tópicos: decisões e trade-offs

10/12/2026 · Rafael Albuquerque

> **Registro encerrado em 16/12/2026**, a pedido de Rafael (custo de tokens e contexto). Este documento não recebe mais novas decisões: as escolhas de Rafael passam a ser registradas na seção `Resultados` da spec correspondente em `docs/specs/`, e as restrições que valem para todo o projeto ficam no `AGENTS.md`. O conteúdo abaixo permanece como histórico e os links antigos continuam válidos. Na mesma data, Rafael revogou a restrição de usar apenas modelos clássicos: embeddings semânticos estão liberados (texto vigente no `AGENTS.md`).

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

Em conversa anterior, o **Claude sugeriu** começar por recuperação seguida de reordenação, apoiada em descrições melhores dos temas. Em 16/12/2026, ao aprovar `E12` na [Spec 001](specs/001-modelos-simples.md), **Rafael adotou a recuperação seguida de reordenação** como classificador ([registro](sugestoes-aceitas.md)). As descrições melhores dos temas continuam em aberto: o `E4` só acrescenta ao tema os títulos dos subtemas, e o `L6` foi pulado.

| Alternativa | Ganho esperado | Custo ou risco | Situação |
| --- | --- | --- | --- |
| Recuperar e reordenar: TF-IDF ou BM25 sugere 15 temas, um modelo simples escolhe | Reproduzível, barato e explicável | Só 92 exemplos para treinar; o que ficar fora dos 15 se perde | Sugestão do Claude, adotada por Rafael em 16/12/2026 como `E8 RRF + E1a` (pool top-15) seguido do reordenador logístico `E12` |
| Descrições dos temas e regras escritas à mão (palavras-chave, números de lei) | Regras como “Lei 11.340” → Maria da Penha podem ser muito precisas | Trabalho manual; risco de ajustar demais à folha-verdade | Regras de leis e artigos (`E5`) descartadas por Rafael em 16/12/2026 (manual demais). No mesmo dia, ao decidir as perguntas da Spec 004 v2, Rafael aceitou dicionários de normas desde que não fiquem fixos no código: registro em arquivo de dados, fácil de atualizar ([Spec 005](specs/005-ordenacao-e-especificidade.md), proposta). Descrições: [Spec 006](specs/006-representacao-dos-temas.md), proposta |
| Embeddings locais (BGE-M3, multilingual-e5), combinados com TF-IDF | Aproxima textos com o mesmo sentido e palavras diferentes | Dependência pesada; pode contar como “modelo de linguagem” | Descartada por Rafael em 15/12/2026: só modelos clássicos |
| LLM fora do pipeline: classifica uma vez e as respostas são versionadas | Provavelmente a maior precisão (hipótese, não medida) | Pode contrariar a intenção da regra; a regeneração só repete respostas | Descartada por Rafael em 15/12/2026: só modelos clássicos |

Na sugestão do Claude, o reordenador usaria os atributos abaixo. A coluna "Situação" diz o que entrou no `E12`:

| Atributo sugerido | Situação |
| --- | --- |
| Similaridade entre o texto da questão e o tema | Adotado: z-scores por questão de `BM25 word (1,2)`, `BM25 char_wb (3,5)` e `E4 TF-IDF`, mais o suporte bruto de `E4 TF-IDF` |
| Correspondência com `assunto_origem` | Descartado por Rafael em 16/12/2026 (`E13`), pela deriva entre `Q0001–Q0359` e `Q0360–Q0659` |
| Concordância de disciplina | Adotado como sinal suave de `disciplina_origem` (`+1`, `0`, `-1`) e como guardrail de conflito para `revisar` |
| Similaridade com as questões já rotuladas | Não testado no reordenador (a linha de base do vizinho mais próximo ficou em 40/92) |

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
- **Descartado (`E5` — 16/12/2026):** Rafael executou a etapa 3 (dicionário de leis e artigos + os 3 guardrails pré-promoção) no notebook da [Spec 001](specs/001-modelos-simples.md) e decidiu descartar `E5` por ser **manual demais**, sem promover código para `desafio_vde/`. Os resultados medidos ficam registrados na spec.
- **Pré-etapa 4 e descarte de `E13` (16/12/2026):** Rafael executou a auditoria sem rótulos da mudança de coorte (`Q0001–Q0359` vs. `Q0360–Q0659`) e aprovou: (a) manter `E6` apenas com peso das `alternativas` (`0,5` e `0,0`, sem peso para `comando`, que cai de `71,9%` para `0,0%`) e enviar `Q0641` (`<img>`) para `revisar` em `E15`; (b) **descartar `E13` (`assunto_origem`)** pela deriva severa de vocabulário e formato (`Jaccard = 0,080`; casamento exato com títulos ativos cai de `66,3%` para `19,7%`); (c) usar `E4 (TF-IDF + subárvore)` (`KS = 0,087`, `4,7% < p10_banco`) e margens pós-`E1a`/relativas (`0/6` deslocamentos com `p < 0,05`) como sinais mais estáveis entre coortes na etapa 6, sinalizando as 10 questões inéditas de `Direito Penal Militar` (5) e `Direito Processual Penal Militar` (5) em `Q0360–Q0659`.
- **Etapa 4 — `E6` descartado e `E8` adotado (16/12/2026):** Rafael executou a etapa 4 no notebook da [Spec 001](specs/001-modelos-simples.md), **descartou `E6`** (mantendo `w_alt = 1,0`, já que `w_alt = 0,0` derrubou o 1º colocado para `32–43/92` e `w_alt = 0,5` trouxe ganho ruidoso de `+1/92` no `E8` piorando a estabilidade de coorte de `E4`) e **adotou `E8 RRF (k = 60, subárvore, w_alt = 1,0) + E1a`** (`56/92` no 1º colocado, `81/92` nos 5 primeiros, melhor estabilidade entre coortes: `KS_top1 = 0,026`, `p = 0,901`, `10,3% < p10_banco`). `rrf_scores` e `RRF_K = 60` foram promovidos para `desafio_vde/retrieval.py`, mantendo `E4 (TF-IDF + subárvore, w_alt = 1,0)` bruto desacoplado para `E15`. Como a recuperação lexical pura atingiu platô em `56–58/92` e o desafio exige avaliar precisão seletiva (`publicar` vs. `revisar`, meta de `95%` de precisão), Rafael optou por pular `E9` e a etapa 5 por ora e ir direto à **etapa 6 (`E14`–`E15`)** para medir a curva risco–cobertura nas 100 questões rotuladas antes de decidir se precisa de etapa 5 ou enriquecimento dos temas.
- **Etapa 6 e abertura da Etapa 5 (16/12/2026):** Rafael executou a etapa 6 nas 100 questões rotuladas (`92 + 8`): a Opção A só sustenta `~95–100%` de precisão em `~15–20%` de cobertura (`E4 + E1a | margem_E1a`: `19/20 = 95,0%` em 20%; `E3a + E4 + E1a | margem_E1a`: `15/15 = 100%` no LOO em 15%; `E8 logistica_L2_LOO + guardrail conflito`: `28/31 = 90,3%` no LOO em 31%, projetando `23,4%` nas 559 avaliadas sem diferença entre coortes, `p = 0,134`). `E3a + E1c` foi descartado para classificação seletiva (`AUROC = 0,487`), assim como a regra de `fora` por quantil bruto `E4` (`AUROC = 0,535`, apenas `1/8` `fora` capturada). Em contrapartida, o **guardrail de conflito de `disciplina_origem`** bloqueou `19/100` questões com apenas `15,8%` de precisão (elevando as liberadas para `65,4%`, com taxa idêntica entre coortes: `21,2%` banco vs. `21,0%` recentes). Com base nisso, Rafael decidiu **executar a Etapa 5 (`E11` pontuação *soft* de disciplina + `E12` reordenador L2 por pares em LOO aninhado)** para verificar se ela amplia a cobertura a `95%` de precisão antes de fechar o classificador.
- **Etapa 5 e classificador final — `E12` adotado e Spec 001 concluída (16/12/2026):** Rafael executou a etapa 5 e aprovou **`E12` (reordenador logístico L2 de 5 atributos genéricos, `C = 1,0` fixo *a priori*, sobre o pool top-15 de `E8 RRF subárvore + E1a`)**: em LOO aninhado rigoroso nas 100 rotuladas, `E12` atingiu `58/92` top-1, `86/92 (93,5%)` top-5 e **`22/23 = 95,7%` de precisão fora da amostra em `23%` de cobertura LOO** (`0` erros `fora`, IC Wilson `[79,0%, 99,2%]`, `KS = 0,044`, `p = 0,865` entre coortes). `E11` isolado (`60/92`, mas `AUROC = 0,700` e `0%` no alvo `95%`) foi descartado como classificador seletivo. O pipeline foi promovido para `desafio_vde/modeling/train.py` e `predict.py`, gerando `publicacao.csv` (`make publicacao`) e `previsao.txt`.

## Decisão de publicação e previsão

Qualquer alternativa precisa estimar a chance de acerto de cada questão. É essa estimativa que separa `publicar` de `revisar`.

- **Limiar (definido em 16/12/2026):** `p_top1 ≥ 0,8836` (calibrado em LOO sobre a `folha_verdade.csv` para alvo `95%` de precisão), combinado aos guardrails de `revisar` (`<img>` em `Q0641`, 18 questões com `disciplina_origem` vazia ou fora da árvore — incluindo as 10 de Direito Militar nas recentes — e conflito entre `disciplina_origem` conhecida e tema previsto). Publica **94/559 (16,8%)** das questões avaliadas (`15,8%` banco vs. `17,7%` recentes, Fisher `p = 0,5731`).
- **Fora da taxonomia (definido em 16/12/2026):** **`0` `fora` automáticos**. Escores lexicais brutos tiveram `AUROC = 0,507–0,552` nas 8 `fora` rotuladas e `0/8` tinham disciplina fora da árvore; casos duvidosos e de Direito Militar vão para `revisar` com `motivo` explícito.
- **Previsão (`previsao.txt`):** `precisao_prevista: 0.95` (`0.78-0.99`), `cobertura_prevista: 0.17` (`0.14-0.20`), baseada no LOO aninhado (`22/23 = 95,7%`) e na fração realizada nas 559 avaliadas (`94/559 = 16,8%`). O intervalo de precisão junta o limite inferior do IC exato de Clopper–Pearson (`78,1%`) ao limite superior do IC de Wilson (`99,2%`); o IC de Clopper–Pearson completo é `[78,1%, 99,9%]` e o de Wilson, `[79,0%, 99,2%]`. A cobertura nas 559 é conhecida exatamente; o intervalo `0.14-0.20` é o IC de Wilson dessa fração (detalhes no `previsao.txt`).
- **Questões recentes:** o **Claude sugeriu** rotular à mão de 30 a 50 delas, para conferir se as taxas do banco próprio se mantêm. É uma sugestão do agente, ainda **não adotada** por Rafael.

## Situação atual e próximos passos

Desde 16/12/2026 há um pipeline de classificação: `make publicacao` gera o `publicacao.csv` a partir de `data/raw/`, sem modelo de linguagem, com `E8 RRF + E1a` (pool top-15 de temas de nível 1), o reordenador logístico `E12` e os guardrails de `revisar` descritos em [Decisão de publicação e previsão](#decisão-de-publicação-e-previsão). O código está em `desafio_vde/modeling/train.py` e `predict.py`, e os experimentos que levaram a ele estão na [Spec 001](specs/001-modelos-simples.md). Sugestões de agentes que forem de fato aceitas por mim passam a ser registradas em [`docs/sugestoes-aceitas.md`](sugestoes-aceitas.md).

- [x] Levar o script das linhas de base para o repositório, para que os números sejam reproduzíveis.
- [x] Decidir se LLM ou embeddings locais entram: não entram. Em 15/12/2026, Rafael decidiu usar só modelos clássicos, o que dispensa conferir esse ponto na seção 4 do PDF.
- [x] Escolher a abordagem de classificação: em 16/12/2026, Rafael adotou `E8 RRF (k=60, subárvore) + E1a` (pool top-15) seguido do reordenador logístico L2 `E12` (5 atributos genéricos, `C = 1,0`).
- [x] Executar a [Spec 001](specs/001-modelos-simples.md), na ordem combinada (concluída em 16/12/2026; pipeline promovido para `desafio_vde/modeling/train.py` e `predict.py`, `publicacao.csv` e `previsao.txt` gerados).
- [x] Executar a [Spec 003](specs/003-estrutura-multimodelos.md) (**concluída em 16/12/2026**). Em 16/12/2026, **Rafael aprovou a etapa 1**: o avaliador generalizado (referência por chamada, `compare(a, b)`, entrada `Predictions`) e a avaliação seletiva (ICs, risco–cobertura, LOO aninhado) foram para `desafio_vde/evaluation.py`, e `Predictions` para `desafio_vde/modeling/base.py`; o código específico de `E12` fica no notebook até a etapa 2. Os números de `E12` e o `publicacao.csv` não mudaram ([resultados](specs/003-estrutura-multimodelos.md#resultados)). No mesmo dia, antes de rodar a etapa 2, **Rafael decidiu as escolhas de desenho dela** seguindo as sugestões do Claude ([registro](sugestoes-aceitas.md); [detalhes na spec](specs/003-estrutura-multimodelos.md#perguntas-em-aberto)): laços de LOO restritos por `ids` (para o Platt da Spec 004), `fit` que muda o modelo com os laços trabalhando numa cópia, guardrails em `Predictions`, `predict` em todas as questões, `fit_reranker` mantido como camada fina e log-loss em `make comparar` só para modelos com probabilidade. Ainda em 16/12/2026, **Rafael aprovou a etapa 2**: `CaseData`, a interface `Model`, os três modelos (`tfidf-baseline`, `e8-rrf-e1a`, `e12-reranker`), os laços de LOO e `decide` / `classify_with` foram para `desafio_vde/modeling/` (`base.py`, os novos `models.py` e `validation.py`, e `predict.py`), e `make publicacao` passou a usar a interface com o mesmo `publicacao.csv` ([resultados](specs/003-estrutura-multimodelos.md#etapa-2-16122026)). Também em 16/12/2026, com a etapa 3 escrita no notebook e ainda não aprovada, **Rafael adotou as escolhas de desenho dela** sugeridas pelo Claude ([registro](sugestoes-aceitas.md); [detalhes na spec](specs/003-estrutura-multimodelos.md#perguntas-em-aberto)): a marca de probabilidade como atributo de cada modelo, `predict` com outro modelo gravando em `reports/`, `compare` gravando `reports/comparacao-modelos.csv` e `.md` sem data nem tempos, acesso público em `E12Reranker`, referência acrescentada quando falta em `--model`, Wilcoxon pareado para o log-loss, imports locais em `train.py` e o lugar de cada peça no pacote. Rafael também decidiu que os relatórios de comparação (`reports/comparacao-modelos.csv` e `.md`) entram no repositório, como o `publicacao.csv`. Ainda em 16/12/2026, **Rafael aprovou a etapa 3**: o registro de modelos, `predict --model`, `train --model` e o novo `make comparar` foram para `desafio_vde/modeling/` (os novos `registry.py` e `compare.py`, `predict.py` e `train.py`, onde `fit_reranker` virou uma camada fina), com o mesmo `publicacao.csv` e os notebooks das Specs 001 e 004 inalterados ([resultados](specs/003-estrutura-multimodelos.md#etapa-3-16122026)). Com o tempo medido na etapa 3, **Rafael decidiu implementar a etapa 4 (cache em disco) e manter `predict` pontuando as 659 questões**, e aprovou a etapa 4 com as 6 escolhas de desenho sugeridas pelo Antigravity (Gemini) ([registro](sugestoes-aceitas.md); [resultados](specs/003-estrutura-multimodelos.md#etapa-4-16122026)): novo `desafio_vde/cache.py` (`.npy` com escrita atômica em `data/interim/score_matrices/`, chave pelo SHA-256 apenas de `questoes.jsonl` e `temas.csv` + parâmetros), `score_cache` em `CaseData.load()`, `cached_tfidf`/`cached_bm25` nos três modelos (compartilhando as 3 matrizes da subárvore entre `E8` e `E12`), e `--cache / --no-cache` nos três comandos. Na tarefa final, as cópias locais de `E12` foram removidas do notebook da Spec 004 (`notebooks/1.3-ra-spec004-calibracao-decisao.ipynb`), com o mesmo `publicacao.csv` e `reports/comparacao-modelos.*` idênticos byte a byte.
- [ ] Avaliar se vale escrever descrições para os temas (regras manuais de leis e artigos, `E5`, descartadas em 16/12/2026; `L6` pulado por ora); a [Spec 006](specs/006-representacao-dos-temas.md), proposta, testa as 20 descrições com texto próprio e perfis minerados das questões).
- [ ] Decidir se aprova as Specs [005](specs/005-ordenacao-e-especificidade.md) e [006](specs/006-representacao-dos-temas.md) (propostas). Em 16/12/2026, **Rafael aprovou a [Spec 004](specs/004-calibracao-e-decisao.md)** e a sua **etapa 0** (diagnóstico do `E12`, [resultados](specs/004-calibracao-e-decisao.md#etapa-0-16122026)): o Contexto da spec vale como está; dos 42 erros do `E12` no 1º colocado, só 1 seria publicado, e 36 acertos ficam abaixo do limiar; o teto de ordenação (31 questões) passa do ganho mínimo detectável e o de recuperação (3) não. As etapas 1–4 da Spec 004 estão liberadas (Spec 003 concluída em 16/12/2026); os portões das Specs 005 e 006 ficam para quando Rafael decidir sobre elas. Elas vêm da v2 da Spec 004, que o Claude reescreveu a partir do conselho de ciência de dados pedido por Rafael. Em 16/12/2026, **Rafael decidiu as perguntas em aberto da v2** ([registro](sugestoes-aceitas.md)): esperar as etapas 2–3 da Spec 003 (a etapa 0 de diagnóstico roda antes); dividir em três specs; registrar efeito pequeno como "inconclusivo"; aceitar dicionários de normas como registro em arquivo de dados fácil de atualizar, nunca leis fixas no código; e **a especificidade importa**, então a descida controlada ao nível 2 entra na Spec 005 com o custo em precisão medido.
- [ ] Decidir se vale rotular de 30 a 50 questões recentes (sugestão do Claude, em aberto).
- [x] Decidir se aprova a [Spec 003](specs/003-estrutura-multimodelos.md), que reorganiza `desafio_vde/` para comparar vários modelos sem mudar o `publicacao.csv` (proposta do Claude). Em 16/12/2026, **Rafael aprovou a spec**, que aguarda a ordem de início, depois de decidir as perguntas em aberto: `e12-reranker` como referência padrão das comparações, notebook da Spec 001 congelado, cache só se `make comparar` for lento, nomes de modelos em inglês e `previsao.txt` escrito à mão ([detalhes na spec](specs/003-estrutura-multimodelos.md#perguntas-em-aberto)).
- [x] Definir o limiar de publicação (`p_top1 ≥ 0,8836`) e a regra de `fora` (`0` automáticos; incertos e fora-da-árvore em `revisar`).
