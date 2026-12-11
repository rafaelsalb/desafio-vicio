# Spec 001: experimentos com modelos simples

| Campo | Valor |
| --- | --- |
| Status | Em andamento (etapa 1) |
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

- Embeddings locais e LLM: dependem da regra de regeneração (seção 4 do PDF), ainda não confirmada.
- Escolher o limiar de publicação e os números do `previsao.txt`: são decisões de Rafael, tomadas depois destes resultados.
- Rotular as questões recentes (Q0360–Q0659).

## Requisitos para todos os experimentos

1. Não chamar modelo de linguagem; cada resultado deve ser reproduzível por um comando do repositório.
2. Medir nas 92 questões rotuladas que têm tema, com `desafio_vde.scoring.is_correct`, e informar pelo menos os acertos do 1º colocado e dos 5 primeiros.
3. Comparar com a linha de base (49/92 no 1º colocado) nas mesmas condições.
4. Medir deixando uma de fora sempre que o experimento usar os rótulos.
5. Escrever cada experimento no notebook da spec, que Rafael roda e edita. O código só passa para `desafio_vde/` depois que Rafael roda a etapa e a aprova; até lá, o notebook importa apenas o que já está no pacote.
6. Manter poucos parâmetros livres: cada ajuste é escolhido sobre as mesmas 92 questões, todas do banco próprio.
7. Registrar na seção [Resultados](#resultados) os números da execução de Rafael, depois que ele aprovar a etapa. O agente confere que o notebook roda sem erros, descartando a saída, e não lê nem relata os números antes de Rafael.

## Experimentos

**Nada foi executado ainda:** a coluna "por que pode ajudar" é raciocínio sobre os dados, não resultado medido.

| ID | Grupo | Opção | Por que pode ajudar | Custo ou risco |
| --- | --- | --- | --- | --- |
| E1 | Regra de pontuação | Recuo para o tema pai: somar a pontuação dos filhos no pai e publicar o nó mais específico que concentre pontuação suficiente | Publicar o pai conta como acerto quando o central (ou um extra) é qualquer filho dele. A confusão mais provável é entre subtemas irmãos, que contam como erro | Só vale um nível: publicar a disciplina não acerta um subtema central, que é neto dela |
| E2 | Regra de pontuação | Prior de popularidade, lido de "N questões no source" na `descricao` | Em texto ambíguo, favorece temas com muitas questões na origem, como num naive Bayes | A contagem é da origem, não deste conjunto |
| E3 | Recuperação lexical | BM25 no lugar do cosseno do TF-IDF | Normaliza o comprimento e satura termos repetidos. As questões são longas e os temas, curtos | Dois parâmetros a mais |
| E4 | Recuperação lexical | Tema indexado pela subárvore (título, pai e filhos) | O tema passa a ser encontrado pelo vocabulário dos subtemas, o que reforça o recuo para o pai | Temas com muitos filhos podem ficar diluídos |
| E5 | Recuperação lexical | Dicionário de leis e artigos por expressão regular (`Lei 11.343`, arts. 121 a 128 do CP → crimes contra a vida) | Citação de lei é evidência muito precisa e não aparece no texto dos temas | Trabalho manual. Escrever a partir da lei, não dos 92 rótulos, para não ajustar demais |
| E6 | Recuperação lexical | Pontuação separada por campo (enunciado, comando, alternativas) | O comando costuma nomear o tema; as alternativas trazem distratores de temas vizinhos | Mais pesos a escolher com só 92 rótulos |
| E7 | Recuperação lexical | Stopwords tiradas do próprio corpus (termos presentes na maioria das 659 questões) | Remove ruído como “assinale”, “julgue o item” e nomes de bancas | Baixo |
| E8 | Recuperação lexical | Fusão de n-gramas de caracteres e de palavras por *reciprocal rank fusion* | Caracteres lidam com variações (homicídio, homicida); palavras são mais precisas | Baixo |
| E9 | Questões sem rótulo | Realimentação por pseudorrelevância (Rocchio): acrescentar ao tema o vocabulário das questões atribuídas a ele com mais confiança | Os títulos têm de 3 a 6 palavras; as questões trazem o vocabulário real de cada tema | Erros iniciais se reforçam |
| E10 | Questões sem rótulo | Propagação de rótulos num grafo de similaridade entre questões | Questões do mesmo tema se parecem mais entre si do que com o título do tema | O mesmo risco de reforçar erros |
| E11 | Com os 92 rótulos | Classificação de cima para baixo: primeiro a disciplina, depois só a subárvore dela | 4 classes cabem em 92 exemplos, e restringir a subárvore elimina candidatos parecidos de outros ramos | Erro de disciplina não tem conserto depois; sai da Opção A |
| E12 | Com os 92 rótulos | Reordenador por pares (questão, candidato) com atributos genéricos e regressão logística | Como os atributos não dependem do tema, 92 questões viram cerca de 1.400 pares | É a sugestão anterior do Claude, que continua não adotada como classificador |
| E13 | Com os 92 rótulos | `assunto_origem` como voto separado, não somado ao texto | Somado ao texto piorou; como sinal à parte ainda pode desempatar | A origem pode estar errada |
| E14 | Confiança e `fora` | Margem entre o 1º e o 2º colocados, medida depois do recuo para o pai e calibrada em faixas, deixando uma de fora | Mede a dúvida real: irmãos deixam de dividir a pontuação | Com 92 exemplos, as faixas ficam largas |
| E15 | Confiança e `fora` | Regra de `fora` com duas condições: disciplina de origem fora da árvore e pontuação máxima baixa | Com só 8 exemplos, uma regra simples é mais defensável que um limiar aprendido | Pode não pegar questões de fora com disciplina de origem válida |

## Tarefas

Na ordem combinada. Rafael indica quando começar e se passa de uma etapa para a próxima.

- [ ] Etapa 1: E1 (recuo para o tema pai) e E2 (prior de popularidade).
- [ ] Etapa 2: E3 (BM25) e E4 (tema indexado pela subárvore).
- [ ] Etapa 3: E5 (dicionário de leis e artigos).
- [ ] Etapa 4: E6 a E10 (demais variações sem treino), conforme os resultados.
- [ ] Etapa 5: E11 a E13 (usam os rótulos), só se Rafael decidir usar os rótulos.
- [ ] Etapa 6: E14 e E15 (confiança e `fora`), sobre o melhor arranjo das etapas anteriores.

## Critérios de conclusão

- Cada experimento das etapas 1 a 3 foi medido conforme os requisitos e registrado em [Resultados](#resultados), ou foi descartado com o motivo registrado.
- Rafael escolheu, com base nos resultados, o que entra no `classify`, e a escolha está em [`decisoes.md`](../decisoes.md).

## Perguntas em aberto

- Usar os 92 rótulos para treinar (etapa 5) ou só para medir: decisão de Rafael.
- A regra de regeneração (seção 4 do PDF) permite embeddings locais? Se sim, eles entram numa spec própria.

## Resultados

| ID | Data | 1º colocado | 5 primeiros | Comando | Observação |
| --- | --- | --- | --- | --- | --- |
| Linha de base | 10/12/2026 | 49/92 | 72/92 | `uv run python scripts/baselines.py` | TF-IDF de n-gramas de caracteres (3 a 5), texto da questão × caminho do tema, com o texto limpo da [Spec 002](002-limpeza-texto-baseline.md) (L5b). Antes da limpeza: 49/92 e 71/92 |
