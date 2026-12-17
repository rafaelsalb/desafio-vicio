# Comparação de modelos

Gerado por `make comparar` a partir de `data/raw/`. Referência: `e12-reranker`. Tabela completa em `comparacao-modelos.csv`.

## Ranqueamento (LOO) e log-loss

| modelo | top1 | top5 | ganhou | perdeu | p_sinal | log_loss | log_loss_ref | melhorou | piorou | p_wilcoxon |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| e12-reranker | 58 | 86 | — | — | — | 0.5786 | — | — | — | — |
| tfidf-baseline | 49 | 72 | 3 | 12 | 0.035 | — | — | — | — | — |
| e8-rrf-e1a | 56 | 81 | 3 | 5 | 0.727 | — | — | — | — | — |
| e17-dup-title | 58 | 86 | 0 | 0 | 1.0 | 0.5786 | 0.5786 | 0 | 0 | 1.0 |

## Decisão (LOO aninhado)

| modelo | alvo | publicadas | cobertura | acertos | erros_tema | erros_fora | precisao | IC Wilson | IC exato |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| e12-reranker | 85.0% | 32 | 32.0% | 26 | 4 | 2 | 81.2% | [64.7%, 91.1%] | [63.6%, 92.8%] |
| e12-reranker | 90.0% | 25 | 25.0% | 22 | 1 | 2 | 88.0% | [70.0%, 95.8%] | [68.8%, 97.5%] |
| e12-reranker | 95.0% | 23 | 23.0% | 22 | 1 | 0 | 95.7% | [79.0%, 99.2%] | [78.1%, 99.9%] |
| tfidf-baseline | 85.0% | 38 | 38.0% | 32 | 6 | 0 | 84.2% | [69.6%, 92.6%] | [68.7%, 94.0%] |
| tfidf-baseline | 90.0% | 23 | 23.0% | 21 | 2 | 0 | 91.3% | [73.2%, 97.6%] | [72.0%, 98.9%] |
| tfidf-baseline | 95.0% | 2 | 2.0% | 0 | 2 | 0 | 0.0% | [0.0%, 65.8%] | [0.0%, 84.2%] |
| e8-rrf-e1a | 85.0% | 0 | 0.0% | 0 | 0 | 0 | — | — | — |
| e8-rrf-e1a | 90.0% | 0 | 0.0% | 0 | 0 | 0 | — | — | — |
| e8-rrf-e1a | 95.0% | 0 | 0.0% | 0 | 0 | 0 | — | — | — |
| e17-dup-title | 85.0% | 35 | 35.0% | 29 | 4 | 2 | 82.9% | [67.3%, 91.9%] | [66.4%, 93.4%] |
| e17-dup-title | 90.0% | 25 | 25.0% | 22 | 1 | 2 | 88.0% | [70.0%, 95.8%] | [68.8%, 97.5%] |
| e17-dup-title | 95.0% | 23 | 23.0% | 22 | 1 | 0 | 95.7% | [79.0%, 99.2%] | [78.1%, 99.9%] |

## Conclusão

**Conclusão automática da comparação,** calculada a partir das tabelas acima: 4 modelos, referência `e12-reranker`, LOO agrupado por `question_id` nas 100 questões rotuladas (92 com tema no ranqueamento).

Ranqueamento (1º colocado, teste do sinal pareado contra a referência):

- `tfidf-baseline`: 49/92 no 1º colocado contra 58 de `e12-reranker`; ganha 3 questões e perde 12 (menos acertos que a referência), diferença significativa no teste do sinal (p = 0.035).
- `e8-rrf-e1a`: 56/92 no 1º colocado contra 58 de `e12-reranker`; ganha 3 questões e perde 5 (menos acertos que a referência), diferença não significativa no teste do sinal (p = 0.727).
- `e17-dup-title`: 58/92 no 1º colocado contra 58 de `e12-reranker`; ganha 0 questões e perde 0 (tantos acertos que a referência), diferença não significativa no teste do sinal (p = 1.0).
- 1 de 3 comparações têm p < 0,05; por acaso seriam esperadas cerca de 0.2.

Log-loss fora da amostra de P(acerto do 1º colocado), só dos modelos cuja confiança é uma probabilidade:

- `e12-reranker`: log-loss 0.5786 (a referência).
- `tfidf-baseline`: a confiança não é uma probabilidade; sem log-loss.
- `e8-rrf-e1a`: a confiança não é uma probabilidade; sem log-loss.
- `e17-dup-title`: log-loss 0.5786, igual que o de `e12-reranker` (0.5786); perda menor em 0 questões e maior em 0, diferença não significativa no Wilcoxon pareado (p = 1.0).
- 0 de 1 testes de log-loss têm p < 0,05; por acaso seriam esperados cerca de 0.1.

**Conclusão automática (`e12-reranker` em LOO aninhado),** calculada a partir da tabela acima, em 100 questões rotuladas.

- Alvo 85%: publica 32/100 (32%) com 26 acertos, 4 erros de tema e 2 `fora`; a precisão fora da amostra (81.2%) não atinge o alvo, e o limite inferior do IC de Wilson (64.7%) fica abaixo dele.
- Alvo 90%: publica 25/100 (25%) com 22 acertos, 1 erros de tema e 2 `fora`; a precisão fora da amostra (88.0%) não atinge o alvo, e o limite inferior do IC de Wilson (70.0%) fica abaixo dele.
- Alvo 95%: publica 23/100 (23%) com 22 acertos, 1 erros de tema e 0 `fora`; a precisão fora da amostra (95.7%) atinge o alvo, e o limite inferior do IC de Wilson (79.0%) fica abaixo dele.

**Conclusão automática (`tfidf-baseline` em LOO aninhado),** calculada a partir da tabela acima, em 100 questões rotuladas.

- Alvo 85%: publica 38/100 (38%) com 32 acertos, 6 erros de tema e 0 `fora`; a precisão fora da amostra (84.2%) não atinge o alvo, e o limite inferior do IC de Wilson (69.6%) fica abaixo dele.
- Alvo 90%: publica 23/100 (23%) com 21 acertos, 2 erros de tema e 0 `fora`; a precisão fora da amostra (91.3%) atinge o alvo, e o limite inferior do IC de Wilson (73.2%) fica abaixo dele.
- Alvo 95%: publica 2/100 (2%) com 0 acertos, 2 erros de tema e 0 `fora`; a precisão fora da amostra (0.0%) não atinge o alvo, e o limite inferior do IC de Wilson (0.0%) fica abaixo dele.

**Conclusão automática (`e8-rrf-e1a` em LOO aninhado),** calculada a partir da tabela acima, em 100 questões rotuladas.

- Alvo 85%: nenhuma questão publicada.
- Alvo 90%: nenhuma questão publicada.
- Alvo 95%: nenhuma questão publicada.

**Conclusão automática (`e17-dup-title` em LOO aninhado),** calculada a partir da tabela acima, em 100 questões rotuladas.

- Alvo 85%: publica 35/100 (35%) com 29 acertos, 4 erros de tema e 2 `fora`; a precisão fora da amostra (82.9%) não atinge o alvo, e o limite inferior do IC de Wilson (67.3%) fica abaixo dele.
- Alvo 90%: publica 25/100 (25%) com 22 acertos, 1 erros de tema e 2 `fora`; a precisão fora da amostra (88.0%) não atinge o alvo, e o limite inferior do IC de Wilson (70.0%) fica abaixo dele.
- Alvo 95%: publica 23/100 (23%) com 22 acertos, 1 erros de tema e 0 `fora`; a precisão fora da amostra (95.7%) atinge o alvo, e o limite inferior do IC de Wilson (79.0%) fica abaixo dele.
