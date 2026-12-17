# Spec 012: revisão humana das fichas `E27` e promoção do `e34-null-lex` (`PUBLICATION_TARGET = 0,96`)

| Campo | Valor |
| --- | --- |
| Status | **Concluída** em 17/12/2026: revisão humana registrada em `fichas.jsonl` (`371/371` `lida`), `e34-null-lex` promovido com `PUBLICATION_TARGET = 0,96`, `publicacao.csv`, `previsao.txt`, `README.md` e `reports/relatorio.md` entregues |
| Criada em | 17/12/2026 |
| Origem | Decisão de Rafael em 17/12/2026: revisão dos `termos_distintivos` expostos das fichas `E27` (`revisao = "lida"` em `fichas.jsonl`) e promoção de `E34-null-lex` com `PUBLICATION_TARGET = 0,96` |
| Notebook | `notebooks/2.1-ra-spec012-e34-null-lex.ipynb` |
| Depende de | [Spec 007](007-cobertura.md), [Spec 009](009-margem-de-seguranca.md), [Spec 010](010-higiene-e-diagnosticos-m1-m2.md), [Spec 011](011-e34-null-diagnostico.md) |
| Relacionada a | `references/temas_enriquecidos/fichas.jsonl`, `desafio_vde/modeling/models.py`, `desafio_vde/modeling/registry.py`, `desafio_vde/modeling/predict.py`, `previsao.txt`, `publicacao.csv`, `README.md` |

## Contexto

- Na [Spec 011](011-e34-null-diagnostico.md), o `E34-null-lex` (**100% lexical**, zero *embeddings*: 5 atributos do `E12` + `z_bm25_ficha` sobre os `termos_distintivos` das fichas `E27`, com logit escalar nulo `s0` no *listwise softmax*) atingiu **`74/92` top-1**, **`0,4742`** de log-loss (vs. `0,5786` do `e17-dup-title`) e **`30/31 (96,8%)`** em LOO aninhado no alvo interno `96%` (vs. `91,2%` em `95%`, onde `Q0202` em rank 34 derrubava a precisão).
- A projeção nas `559` avaliadas sobe de **`92/559 (16,5%)`** para **`150/559 (26,8%)`** (`61/259 = 23,6%` no banco vs. `89/300 = 29,7%` nas recentes, Fisher `p = 0,1255`), reduzindo a fila de revisão de `467` para `409` questões e reduzindo o risco preditivo beta-binomial de ficar abaixo de `95%` de `50,1%` para **`37,0%`**.
- **Conformidade (seção 4 do PDF):** em 17/12/2026, Rafael revisou os termos expostos das fichas `E27` e registrou `revisao = "lida"` e `revisao_data = "2026-12-17"` em todas as `371` fichas de `references/temas_enriquecidos/fichas.jsonl` (com SHA-256 atualizado em `proveniencia.json`). O modelo usa **apenas** `termos_distintivos` dessas fichas (nem pistas `nao_confundir_com`, nem `artigos`, nem `fichas.npy`).
- **Separação de alvos (Spec 009, requisito 6):** `PUBLICATION_TARGET = 0,96` entra em `desafio_vde/modeling/predict.py` (com opção `--target`), preservando `TARGET_PRECISION = 0,95` e `PRECISION_TARGETS = (0,85; 0,90; 0,95)` para compatibilidade com os notebooks anteriores.

## Objetivo

1. Registrar a revisão humana das `371` fichas em `references/temas_enriquecidos/fichas.jsonl` e `proveniencia.json`.
2. Promover `E34NullLexReranker` (`e34-null-lex`) como `DEFAULT_MODEL` com `PUBLICATION_TARGET = 0,96`, mantendo execução offline 100% lexical em CPU sem LLM.
3. Validar paridade notebook ↔ pacote, regenerar `publicacao.csv` e `reports/comparacao-modelos.{csv,md}`, atualizar `previsao.txt` e concluir os entregáveis finais (Relatório de até 4 páginas, Memo de 1 página para o professor e `README.md`).

## Tarefas

- [x] Registrar revisão humana (`revisao = "lida"`, `revisao_data = "2026-12-17"`) em `references/temas_enriquecidos/fichas.jsonl` e SHA-256 em `proveniencia.json`.
- [x] Promover `E34NullLexReranker` (`e34-null-lex`) para `desafio_vde/modeling/models.py`, `registry.py` e `PUBLICATION_TARGET = 0.96` em `predict.py`.
- [x] Executar `notebooks/2.1-ra-spec012-e34-null-lex.ipynb` conferindo paridade com a Spec 011, `GroupKFold`-by-L1 e métricas em `96%`.
- [x] Regenerar `publicacao.csv` (`make publicacao`), `reports/comparacao-modelos.{csv,md}` (`make comparar`) e verificar `make lint`.
- [x] Atualizar `previsao.txt`, `README.md` e redigir o Relatório + Memo ao professor (`reports/relatorio.md`).

## Resultados (17/12/2026)

- **Revisão das fichas `E27`:** todas as `371` fichas em `references/temas_enriquecidos/fichas.jsonl` marcadas com `revisao = "lida"` e `revisao_data = "2026-12-17"` (SHA-256 atualizado em `proveniencia.json`).
- **Notebook `2.1` + `make publicacao` + `make comparar`:**
  - `e34-null-lex` (`PUBLICATION_TARGET = 0,96`, limiar `0,8828`): **`74/92` top-1**, **`88/92` top-5**, log-loss OOF **`0,4742`** (vs. `0,5786` do `e12-reranker`, Wilcoxon `p = 0,017`).
  - LOO aninhado a `96%`: **`30/31 (96,8%, 0 tema, 1 fora)`**; `GroupKFold(5)` por L1: **`74/92` top-1**, **`30/31 (96,8%)`**.
  - `publicacao.csv` nas `559` avaliadas: **`150/559 (26,8%)` `publicar`** (`61/259 = 23,6%` banco vs. `89/300 = 29,7%` recentes, Fisher `p = 0,1255`, `p_top1` `KS = 0,0370` `p = 0,9701`), **`409` `revisar`** (`342` abaixo do limiar, `28` conflito de disciplina, `22` `E17`, `16` disciplina fora da árvore/vazia incl. `10` militares com `— sugerir fora`, `1` imagem `Q0641`), **`0` `fora`**.
  - Tempo de execução (`make publicacao`): `1,44 s` sem cache (`1,27 s` com cache), 100% lexical em CPU, zero LLM na inferência.
  - `previsao.txt`, `README.md` e `reports/relatorio.md` concluídos; `make lint` aprovado.
