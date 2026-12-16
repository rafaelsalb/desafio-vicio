# Spec 001: experimentos com modelos simples

| Campo | Valor |
| --- | --- |
| Status | Em andamento (etapas 1 e 2 concluídas; etapa 3 pronta no notebook, aguarda execução de Rafael) |
| Criada em | 10/12/2026 |
| Origem | Sugestão do Claude (Claude Code), aceita por Rafael com a ordem de execução ([registro](../sugestoes-aceitas.md)) |
| Notebook | [`notebooks/1.0-ra-spec001-modelos-simples.ipynb`](../../notebooks/1.0-ra-spec001-modelos-simples.ipynb) |
| Depende de | Texto limpo aprovado na [Spec 002](002-limpeza-texto-baseline.md) (L5b) |
| Relacionada a | Opção A em [`sugestoes-aceitas.md`](../sugestoes-aceitas.md); linhas de base em [`decisoes.md`](../decisoes.md#linhas-de-base-medidas) |

## Contexto

O TF-IDF de n-gramas de caracteres, comparando o texto da questão com o caminho do tema, acerta o 1º colocado em 49 das 92 questões rotuladas que têm tema, e algum dos 15 primeiros em 84/92. A Opção A, já adotada, manda esgotar primeiro a recuperação lexical sem treino nos rótulos. Esta spec desdobra essa direção numa lista de experimentos baratos, mais algumas opções para depois.

## Objetivo

Medir quanto cada variação simples melhora a escolha do tema e a estimativa de confiança em relação à linha de base. Isso dá a Rafael a base para escolher o que entra no `classify` de `desafio_vde/modeling/predict.py`.

## Fora do escopo

- Embeddings locais e LLM: excluídos. Em 15/12/2026, Rafael decidiu usar só modelos clássicos de aprendizado de máquina, sem LLM e sem embeddings semânticos ([`decisoes.md`](../decisoes.md#problema-e-restrições)).
- Escolher o limiar de publicação e os números do `previsao.txt`: são decisões de Rafael, tomadas depois destes resultados.
- Rotular as questões recentes (Q0360–Q0659).

## Requisitos para todos os experimentos

1. Não chamar modelo de linguagem; cada resultado deve ser reproduzível por um comando do repositório.
2. Medir nas 92 questões rotuladas que têm tema, com `desafio_vde.scoring.is_correct`, e informar pelo menos os acertos do 1º colocado e dos 5 primeiros.
3. Comparar com a linha de base (49/92 no 1º colocado) nas mesmas condições; a partir da etapa 4, comparar também via teste pareado contra o **campeão da etapa anterior**, usando valores padrão fixos *a priori* (grades mínimas) e adiando fatiamento de erros nos rótulos até a recuperação sem treino estabilizar.
4. Medir em *leave-one-out* **aninhado e agrupado por `question_id`** sempre que o experimento usar os rótulos (etapa 5 e calibração da etapa 6).
5. Escrever cada experimento no notebook da spec, que Rafael roda e edita. O código só passa para `desafio_vde/` depois que Rafael roda a etapa e a aprova; até lá, o notebook importa apenas o que já está no pacote.
6. Manter poucos parâmetros livres: cada ajuste é escolhido sobre as mesmas 92 questões, todas do banco próprio.
7. Registrar na seção [Resultados](#resultados) os números da execução de Rafael, depois que ele aprovar a etapa. O agente confere que o notebook roda sem erros, descartando a saída, e não lê nem relata os números antes de Rafael.
8. Na etapa 6 (`E14`–`E15`), avaliar sobre **todas as 100 questões rotuladas** (92 na taxonomia + 8 `fora`) com curvas risco–cobertura em LOO aninhado, intervalos de Wilson/binomial exato e verificação sem rótulos do deslocamento de escores e margens entre `Q0001–Q0359` e `Q0360–Q0659`.

## Experimentos

**Etapas 1 e 2 medidas (`E1`–`E4`); `E5`–`E15` ainda não foram executados:** a coluna "por que pode ajudar" resume a hipótese inicial, e os números medidos ficam em [Resultados](#resultados).

| ID | Grupo | Opção | Por que pode ajudar | Custo ou risco |
| --- | --- | --- | --- | --- |
| E1 | Regra de pontuação | Recuo para o tema pai: somar a pontuação dos filhos no pai e publicar o nó mais específico que concentre pontuação suficiente | Publicar o pai conta como acerto quando o central (ou um extra) é qualquer filho dele. A confusão mais provável é entre subtemas irmãos, que contam como erro | Só vale um nível: publicar a disciplina não acerta um subtema central, que é neto dela |
| E2 | Regra de pontuação | Prior de popularidade, lido de "N questões no source" na `descricao` | Em texto ambíguo, favorece temas com muitas questões na origem, como num naive Bayes | A contagem é da origem, não deste conjunto |
| E3 | Recuperação lexical | BM25 no lugar do cosseno do TF-IDF | Normaliza o comprimento e satura termos repetidos. As questões são longas e os temas, curtos | Dois parâmetros a mais |
| E4 | Recuperação lexical | Tema indexado pela subárvore (título, pai e filhos) | O tema passa a ser encontrado pelo vocabulário dos subtemas, o que reforça o recuo para o pai | Temas com muitos filhos podem ficar diluídos |
| E5 | Recuperação lexical | Dicionário de leis e artigos por expressão regular (`Lei 11.343`, arts. 121 a 128 do CP → crimes contra a vida). Antes de promover para `desafio_vde/`, aplicar 3 guardrails (decisão de 16/12/2026): mapeamento seguro para os 8 títulos ativos duplicados entre disciplinas (ex.: tokens canônicos de lei), asserção contra IDs inativos e ablação binária (`enunciado+comando` vs. texto completo com `alternativas`) | Citação de lei é evidência muito precisa e não aparece no texto dos temas | Trabalho manual; risco de falso acerto por distratores nas `alternativas` ou de acertar o ramo errado em títulos duplicados |
| E6 | Recuperação lexical | **Reformulado em 16/12/2026:** redução de peso das `alternativas` com 2 valores fixos *a priori* (`0,5` e `0,0`), sem peso separado para `comando` | As alternativas trazem distratores de temas vizinhos; `comando` é vazio em 394/659 questões e ausente em linhas inspecionadas de `Q0360–Q0659`, então um peso para `comando` não generalizaria | Baixo com valores fixos *a priori* |
| E7 | Recuperação lexical | **Descartado em 16/12/2026:** stopwords tiradas do próprio corpus | `prepare_bm25_index` já restringe o vocabulário aos textos dos temas com IDF do corpus conjunto, deixando o boilerplate de prova fora do vocabulário ou já atenuado | Baixo ganho esperado; economiza orçamento de testes nos 92 rótulos |
| E8 | Recuperação lexical | **Priorizado em 16/12/2026:** fusão por *reciprocal rank fusion* (`k=60` fixo) de `BM25 word (1,2)`, `BM25 char_wb` e `TF-IDF`, mantendo os escores brutos em separado para a etapa 6 | Combina variação morfológica (`char_wb`), frases jurídicas (`word (1,2)`) e TF-IDF sem depender de escala | RRF apaga a magnitude absoluta do escore; por isso os escores brutos ficam desacoplados para `E14`–`E15` |
| E9 | Questões sem rótulo | **Condicional (16/12/2026):** realimentação por pseudorrelevância (Rocchio) em 1 única variação conservadora com filtro rígido (sementes de alta margem e não-`fora`, termos limitados por tema), executada **só se** `E5`+`E6`+`E8` estagnarem | Os títulos têm de 3 a 6 palavras; as questões trazem o vocabulário real de cada tema | Alto risco de deriva e de distorcer o comprimento dos documentos no BM25 com ~37–42% de erro inicial e 0 rótulos em `Q0360–Q0659` |
| E10 | Questões sem rótulo | **Descartado em 16/12/2026:** propagação de rótulos num grafo de similaridade entre questões | — | Alto risco de amplificar erros sem visibilidade em `Q0360–Q0659` (linha de base kNN já em 40/92) |
| E11 | Com os 92 rótulos | **Corte rígido descartado em 16/12/2026:** se entrar na etapa 5, usar apenas pontuação suave (*soft*) de disciplina, nunca filtro rígido de subárvore | Evita teto irreversível de revocação e conflito com os 8 títulos ativos duplicados entre disciplinas | Sai da Opção A; requer LOO aninhado |
| E12 | Com os 92 rótulos | Reordenador por pares (questão, candidato) com conjunto mínimo *a priori* (3–5 atributos genéricos, regressão logística L2) avaliado em **LOO aninhado agrupado por `question_id`** | Atributos genéricos não dependem do tema | Os ~1.400 pares têm $N$ efetivo = 92; sugestão anterior do Claude, segue opcional e não adotada como classificador |
| E13 | Com os 92 rótulos | `assunto_origem` como voto separado, **condicionado à auditoria sem rótulos da mudança de coorte** | Pode ajudar como desempate se o comportamento for estável | `assunto_origem` muda de tags ruidosas (`Q0001–Q0359`) para descritores ricos em leis (`Q0360–Q0659`), invalidando pesos ajustados só no banco |
| E14 | Confiança e `fora` | **Atualizado em 16/12/2026:** margem pós-recuo desacoplada dos ranqueadores (preservando escores brutos BM25/TF-IDF) e avaliada nas **100 questões rotuladas** (`92 + 8`) com curvas risco–cobertura em LOO aninhado, ICs de Wilson/binomial exato e checagem de deslocamento entre `Q0001–Q0359` e `Q0360–Q0659` | Mede a dúvida real separando ranqueamento de decisão de publicação e quantifica a incerteza nas 100 questões | Com 92+8 exemplos, faixas e intervalos ficam largos e precisam refletir o deslocamento de coorte |
| E15 | Confiança e `fora` | **Atualizado em 16/12/2026:** gatilho rígido de `disciplina_origem` descartado (0/8 `fora` rotuladas têm disciplina fora da árvore; `Q0277` é válida; `Q0036` tem disciplina vazia). Basear `fora` em suporte lexical bruto muito baixo e enviar conflitos de `disciplina_origem` e questões só com imagem (`Q0641`) para `revisar` | Evita falsos `fora` e alinha a regra aos dados reais; com $n=8$, manter regra simples e auditável | Com só 8 exemplos `fora`, o IC exato de revocação continua amplo |

## Tarefas

Na ordem combinada. Rafael indica quando começar e se passa de uma etapa para a próxima.

- [x] Etapa 1: E1 (recuo para o tema pai) e E2 (prior de popularidade). Aprovada por Rafael em 15/12/2026: E2 descartado; E1a e E1c promovidos para `desafio_vde/hierarchy.py` e a avaliação para `desafio_vde/evaluation.py`.
- [x] Etapa 2: E3 (BM25) e E4 (tema indexado pela subárvore). Aprovada por Rafael em 15/12/2026: E4 e os recuperadores BM25 (`word` e `char_wb`, IDF conjunto) e TF-IDF mantidos como blocos ativos e promovidos para `desafio_vde/retrieval.py`.
- [ ] Etapa 3: E5 (dicionário de leis e artigos) — rodar primeiro o notebook já pronto como está; antes de promover para `desafio_vde/`, aplicar os 3 guardrails (mapeamento seguro para os 8 títulos ativos duplicados / tokens canônicos, asserção contra IDs inativos e ablação `enunciado+comando` vs. texto completo).
- [ ] Pré-etapa 4: auditoria sem rótulos da mudança de coorte (`Q0001–Q0359` vs. `Q0360–Q0659` em `comando`, `assunto_origem`, `disciplina_origem`, escores/margens brutos de BM25 e taxa de acerto de regexes de `E5`), sem inspecionar erros nos rótulos.
- [ ] Etapa 4: `E6` (peso das `alternativas` fixo *a priori*: `0,5` e `0,0`, sem peso para `comando`) e `E8` (RRF `k=60` com `BM25 word (1,2)`, `BM25 char_wb` e `TF-IDF`); `E7` e `E10` descartados; `E9` mantido apenas como plano B com filtro rígido se `E5`+`E6`+`E8` estagnarem.
- [ ] Etapa 5 (opcional): só se Rafael decidir usar os rótulos; corte rígido de `E11` descartado (só pontuação *soft* de disciplina), `E12` em LOO aninhado agrupado por `question_id`, `E13` condicionado à auditoria de coorte.
- [ ] Etapa 6: `E14` e `E15` redesenhados sobre o melhor arranjo das etapas anteriores — escores brutos desacoplados dos ranqueadores, `E15` sem gatilho rígido de `disciplina_origem` (conflitos e questões só com imagem como `Q0641` vão para `revisar`), avaliação nas 100 questões rotuladas (`92 + 8`) com curvas risco–cobertura em LOO aninhado, ICs de Wilson/binomial exato e checagem de deslocamento entre `Q0001–Q0359` e `Q0360–Q0659`.

## Critérios de conclusão

- Cada experimento das etapas 1 a 3 foi medido conforme os requisitos e registrado em [Resultados](#resultados), ou foi descartado com o motivo registrado.
- Rafael escolheu, com base nos resultados, o que entra no `classify`, e a escolha está em [`decisoes.md`](../decisoes.md).

## Perguntas em aberto

- Usar os 92 rótulos para treinar (etapa 5) ou só para medir: decisão de Rafael.
- ~~A regra de regeneração (seção 4 do PDF) permite embeddings locais?~~ Resolvida em 15/12/2026: Rafael decidiu não usar embeddings semânticos nem LLM, qualquer que seja a regra.

## Resultados

| ID | Data | 1º colocado | 5 primeiros | Comando | Observação |
| --- | --- | --- | --- | --- | --- |
| Linha de base | 10/12/2026 | 49/92 | 72/92 | `uv run python scripts/baselines.py` | TF-IDF de n-gramas de caracteres (3 a 5), texto da questão × caminho do tema, com o texto limpo da [Spec 002](002-limpeza-texto-baseline.md) (L5b). Antes da limpeza: 49/92 e 71/92 |
| E1a (sobe sempre para o tema) | 15/12/2026 | 52/92 | 77/92 | Notebook da spec | `ganhou=3, perdeu=0, p=0,250`; promove para `desafio_vde/hierarchy.py` |
| E1b (recuo pela fatia) | 15/12/2026 | 49–52/92 | 71–72/92 | Notebook da spec | 12 pontos na grade; `subtema_no_top1` de 49% a 85%; `p=0,250–1,000` |
| E1c (valor esperado) | 15/12/2026 | 51–53/92 | 65–67/92 | Notebook da spec | 4 temperaturas (`efetivos` 1,5–30); `p=0,219–0,688`; promove para `desafio_vde/hierarchy.py` |
| E2 (prior) e E1c + E2 | 15/12/2026 | 44–47/92 · 47–52/92 | 70–75/92 · 58–67/92 | Notebook da spec | Piora o 1º colocado e reduz o top-5 com `E1c`. **Descartado por Rafael** |
| E3a (BM25 `word`, caminhos) | 15/12/2026 | 49–54/92 | 70–72/92 | Notebook da spec | 8/9 pontos com IDF conjunto acima da linha de base; padrão `(1,2; 0,75)`: 52/92 e 70/92. Controle IDF só dos temas: 43/92 e 64/92 |
| E3b (BM25 `char_wb` 3–5, caminhos) | 15/12/2026 | 50–53/92 (`b ≥ 0,5`) | 70–72/92 (`b ≥ 0,5`) | Notebook da spec | Sem normalização (`b=0`) cai para 42–46/92; padrão: 50/92 e 72/92. Controle IDF só dos temas: 44/92 e 68/92 |
| E4 (TF-IDF + subárvore) | 15/12/2026 | 52/92 | 74/92 | Notebook da spec | Ablação pura do E4 sobre a linha de base (`ganhou=4, perdeu=1, p=0,375`) |
| E3a + E4 (BM25 `word` + subárvore) | 15/12/2026 | 52–56/92 | 71–74/92 | Notebook da spec | Melhor que a linha de base em 9/9 pontos da grade; padrão `(1,2; 0,75)`: 54/92 e 72/92 |
| E3b + E4 (BM25 `char_wb` + subárvore) | 15/12/2026 | 50–54/92 (`b ≥ 0,5`) | 72–76/92 (`b ≥ 0,5`) | Notebook da spec | Com `b=0` cai para 42–44/92; padrão `(1,2; 0,75)`: 54/92 e 74/92 |
| E3/E4 + recuo (`E1a` e `E1c`) | 15/12/2026 | 53–58/92 | 64–81/92 | Notebook da spec | 25/25 pontos a priori acima da linha de base (`2/25` com `p < 0,05` vs `1,2` por acaso). Destaques: `E4 + E1a` (55/92 e 81/92), `E4 + E1c (1,5)` (56/92, `p=0,039`), `E3a padrão + E1c (10)` (58/92 e 71/92, `p=0,035`), `E3a + E4 padrão + E1a` (56/92 e 80/92) |

**Decisão (15/12/2026):** Rafael aprovou as etapas 1 e 2: descartou o prior `E2`, manteve `E1a` e `E1c` (recuo para o tema pai), `E4` (subárvore) e ambos os recuperadores (`BM25` em palavras/`char_wb` com IDF conjunto e `TF-IDF`) como blocos ativos para as próximas etapas. O código aprovado foi promovido para `desafio_vde/evaluation.py`, `desafio_vde/hierarchy.py` e `desafio_vde/retrieval.py`, e o notebook passou a importá-lo. A etapa 3 (`E5`) aguarda indicação de início.

**Revisão das etapas 3–6 (16/12/2026):** Após revisão sugerida pelo Antigravity (DS Council / Gemini) e entrevista de decisão, Rafael adotou os 6 ajustes registrados em [`sugestoes-aceitas.md`](../sugestoes-aceitas.md): auditoria de coorte sem rótulos antes da etapa 4 e comparação pareada também contra o campeão da etapa anterior; 3 guardrails para `E5` antes da promoção (mantendo o notebook atual da etapa 3 intacto para execução inicial); reformulação de `E6` e priorização de `E8` com descarte de `E7` e `E10` (`E9` apenas como fallback condicional); etapa 5 opcional sem corte rígido em `E11`, com LOO aninhado agrupado por `question_id` em `E12` e `E13` condicionado à auditoria de coorte; e redesenho da etapa 6 (`E14`–`E15`) com escores brutos desacoplados, remoção do gatilho rígido de `disciplina_origem` para `fora` e avaliação nas 100 questões rotuladas.
