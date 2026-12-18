# Spec 013: higiene de streaming (IDF congelado + ScoreCache), validação estratificada de `fora` e auditoria `E17`

| Campo | Valor |
| --- | --- |
| Status | **Concluída** em 17/12/2026: Opção 1 aprovada e promovida para `desafio_vde/` (`retrieval.py`, `cache.py`, `evaluation.py`, `modeling/models.py`, `modeling/validation.py`), `make lint`, `make publicacao` e `make comparar` verificados |
| Criada em | 17/12/2026 |
| Origem | Fase 0 do Plano de Ataque (higiene de engenharia, streaming determinístico, estratificação de `fora_da_taxonomia` em `GroupKFold`, alvo `0,96` em `make comparar` e auditoria das isenções `E17` nas recentes) |
| Notebook | `notebooks/2.2-ra-spec013-higiene-streaming.ipynb` |
| Depende de | [Spec 010](010-higiene-e-diagnosticos-m1-m2.md), [Spec 012](012-promocao-e34-null-lex.md) |
| Relacionada a | `desafio_vde/retrieval.py`, `desafio_vde/cache.py`, `desafio_vde/evaluation.py`, `desafio_vde/modeling/models.py`, `desafio_vde/modeling/validation.py`, `reports/comparacao-modelos.md` |

## Contexto

A auditoria de engenharia após a promoção do `e34-null-lex` ([Spec 012](012-promocao-e34-null-lex.md)) apontou quatro itens de higiene antes da micro-auditoria humana (`Fase 1`) e de novos modelos (`Fase 2`):

1. **IDF indutivo, `ScoreCache` e paridade de inferência unitária (streaming):**
   - `E34NullLexReranker._pairs()` chamava `bm25_scores(..., idf_corpus="combined")` diretamente sobre `data.texts`, sem passar por `ScoreCache`, e recalculava IDF sobre todas as questões da chamada.
   - Da mesma forma, `_subtree_score_matrices()` (`BM25 word (1,2)`, `BM25 char_wb (3,5)` e `TF-IDF char_wb (3,5)`) não preservava índices congelados para inferência unitária (*streaming* 1 questão por vez).
   - No notebook `2.2`, testamos tanto `bank_plus_topics` (`Q0001–Q0359 + temas`) quanto `combined_frozen` (`Q0001–Q0659 + temas` congelado após ajuste para *streaming* de 50k/semana), além do armazenamento de `z_bm25_ficha` em `ScoreCache` e da paridade unitária vs. lote.
2. **Estratificação de `fora_da_taxonomia` em `groupkfold_by_l1`:**
   - Em `desafio_vde/modeling/validation.py`, todas as `8` questões `fora_da_taxonomia == 1` compartilhavam o grupo `-1`, concentrando todas as `8` em uma única dobra de validação e deixando essa dobra com `0` exemplos `fora` no treino para estimar o logit nulo `s0`.
   - Atribuir IDs negativos distintos (`-1, -2, ..., -8`) estratifica `1–2` questões `fora` por dobra de validação (`6–7` no treino).
3. **Alvo `0.96` em `PRECISION_TARGETS` (`desafio_vde/evaluation.py`):**
   - `PRECISION_TARGETS = (0.85, 0.90, 0.95)` omitia `0.96`, impedindo `make comparar` de reportar diretamente o alvo de produção (`PUBLICATION_TARGET = 0.96`).
4. **Auditoria de isenções `E17` nas recentes (`Q0360–Q0659`):**
   - Auditar `Q0549`, `Q0551` e todas as questões recentes com top-1 em título duplicado isentas pelo guardrail `E17` no `e34-null-lex`.

## Objetivo

1. Testar e verificar no notebook `2.2-ra-spec013-higiene-streaming.ipynb` os quatro itens da Fase 0 e seus portões quantitativos (`nested 96% >= 95,0%`, `|Δ eval_pub| <= 5`, `Fisher p > 0,10` e `KS p > 0,10`).
2. Promover para `desafio_vde/` as correções aprovadas, regenerar `publicacao.csv` (`make publicacao`) e `reports/comparacao-modelos.{csv,md}` (`make comparar`), e validar `make lint`.

## Tarefas

- [x] Criar esta spec (`docs/specs/013-higiene-streaming-validacao.md`).
- [x] Criar e executar `notebooks/2.2-ra-spec013-higiene-streaming.ipynb` cobrindo os 4 itens da Fase 0 (`IDF indutivo + ScoreCache + streaming < 1e-12`, `groupkfold_by_l1` estratificado, `PRECISION_TARGETS` com `0.96` e auditoria `E17` nas recentes).
- [x] Registrar falha de portão do `bank_plus_topics` vs. aprovação do `combined_frozen` (Opção 1) e promover correções para `desafio_vde/` (`retrieval.py`, `cache.py`, `evaluation.py`, `modeling/models.py`, `modeling/validation.py`).
- [x] Rodar `make lint`, `make publicacao`, `make comparar` e registrar resultados finais nesta spec.

## Resultados (17/12/2026)

### 1. Item (a): IDF indutivo, `ScoreCache` (`z_bm25_ficha`) e inferência unitária (*streaming*)

Experimento comparativo no notebook `2.2-ra-spec013-higiene-streaming.ipynb`:

| Regime de IDF | Top-1 (92) | LOO aninhado 96% | Erros (tema / fora) | τ (96%) | Eval pub (559) | Δ pub | Banco / Recentes | Fisher p | KS p | Portões Fase 0 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `combined` (atual) | `74/92` | `30/31 (96,8%)` | `0 / 1` | `0,8828` | `150/559` | `0` | `61/259` vs. `89/300` | `0,1255` | `0,2498` | **PASS** |
| `combined_frozen` (`659+temas`, Opção 1) | `74/92` | `30/31 (96,8%)` | `0 / 1` | `0,8828` | `150/559` | `0` | `61/259` vs. `89/300` | `0,1255` | `0,2498` | **PASS** |
| `bank_plus_topics` (`z_bm25_ficha` apenas) | `74/92` | `30/32 (93,8%)` | `1 / 1` | `0,8992` | `141/559` | `-9` | `59/259` vs. `82/300` | `0,2415` | `0,1777` | **FAIL** (`<95%` e `\|Δ\|>5`) |
| `bank_plus_topics` (todos os 4) | `74/92` | `29/31 (93,5%)` | `1 / 1` | `0,8722` | `160/559` | `+10` | `65/259` vs. `95/300` | `0,0918` | `0,1019` | **FAIL** (`<95%`, `\|Δ\|>5`, `Fisher<0,10`) |

- **Diagnóstico da falha do `bank_plus_topics`:** com `Q0001–Q0359 + temas`, o limiar interno da dobra externa de `Q0202` cai de `0,8843` para `0,8539`/`0,8547`, fazendo `Q0202` (`conf = 0,8810`/`0,8687`, `hit = False`) entrar como falso positivo de tema em LOO aninhado (`93,8%` / `93,5% < 95,0%`) e alterando `publicar` em `-9` / `+10`.
- **Decisão (Opção 1 aprovada pelo coordenador):** promovido `combined_frozen` (`FrozenBM25Index`, `FrozenTfidfIndex`, `fit_bm25_index`, `fit_tfidf_index` e parâmetro opcional `reference_documents` em `desafio_vde/retrieval.py`; congelamento automático dos 4 índices lexicais em `E34NullLexReranker.fit()` para inferência indutiva em `predict()` quando o `CaseData` é novo).
- **`ScoreCache` (`CACHE_SCHEMA_VERSION = 2`):** `cached_bm25_ficha` persiste `z_bm25_ficha` em `data/interim/score_matrices/z_bm25_ficha-*.npy` com `cards_sha256` + `idf_corpus` + `text_cleaning` na chave (`misses = 1 -> hits = 1`, bit a bit idêntico; na segunda execução de `make publicacao`, `hits = 8, misses = 0`).
- **Paridade *streaming* unitário vs. lote (10 questões em `desafio_vde` empacotado):** `max_score_diff = 4.441e-16` e `max_conf_diff = 4.441e-16` (`< 1e-12`), com `candidate_ids`, `blocked` e `reasons` idênticos.

### 2. Item (b): Estratificação de `fora_da_taxonomia` em `groupkfold_by_l1`

- **Antes (`fora = -1` único):** `val_fora = [8, 0, 0, 0, 0]`, `s0_null = [1.9158, 3.3154, 3.3873, 3.3411, 3.8955]` (dobra 0 sem nenhum `fora` no treino), `top1 = 74/92`, `tau = 0,8955` → `30/31 (96,8%, 1 fora)`.
- **Depois (`fora = -1, -2, ..., -8` em `validation.py`):** `val_fora = [1, 1, 2, 2, 2]`, `s0_null = [3.3372, 3.1950, 3.0468, 3.2515, 3.3439]`, `top1 = 74/92`, `tau = 0,8957` → **`32/33 (97,0%, 1 fora)`**.

### 3. Item (c): `PRECISION_TARGETS = (0.85, 0.90, 0.95, 0.96)`

- Atualizado em `desafio_vde/evaluation.py`. `make comparar` (`29,1 s` para os 5 modelos) agora inclui a linha `96.0%` em `reports/comparacao-modelos.{csv,md}`:
  - `e34-null-lex` (`96.0%`): `31/100 (31,0%)`, `30 acertos`, `0 erros_tema`, `1 erros_fora`, **`96,8%`**, IC Wilson `[83,8%, 99,4%]`, IC exato `[83,3%, 99,9%]`.
  - Demais modelos em `96.0%`: `e12-reranker` `18/19 (94,7%)`, `e17-dup-title` `18/19 (94,7%)`, `tfidf-baseline` `0/1 (0,0%)`, `e8-rrf-e1a` `0/0 (—)`.

### 4. Item (d): Auditoria das isenções `E17` nas recentes (`Q0360–Q0659`)

- Total de questões recentes com top-1 em título duplicado isentas por `E17` no `e34-null-lex`: **`15`** (`2` `publicar`, `13` `revisar` com confiança `<= 0,8604`):
  - **`Q0549` (`publicar`, `conf = 0,8911`):** `disciplina_origem = "Direito Penal"`, `assunto_origem = ""`, prevista `4703` (`Direito Penal - Legislação Especial > Lei de Execução Penal`), gêmea `6734` (`Processo Penal > Lei de Execução Penal`). Trata de órgãos da execução penal na Lei nº 7.210/84 (art. 61). Apesar de juridicamente defensável em Legislação Especial, depende da `disciplina_origem` ruidosa (cf. `Q0138` na folha-verdade rotulada em `6734`).
  - **`Q0551` (`publicar`, `conf = 0,9524`):** `disciplina_origem = "Processo Penal"`, `assunto_origem = "Condições para o Exercício da Ação Penal"`, prevista `5466` (`Processo Penal > Ação Penal`), gêmea `5063` (`Penal > Ação Penal`). Trata de condições genéricas e específicas da ação penal (CPP) — isenção juridicamente sólida.
  - **`13` questões em `revisar` (`conf` entre `0,2239` e `0,8604`):** `Q0371, Q0428, Q0431, Q0432, Q0442, Q0477, Q0511, Q0517, Q0523, Q0531, Q0581, Q0602, Q0615` — todas abaixo do limiar `0,8828` (12 em `5466 Processo Penal > Ação Penal` e `Q0442` em `5063 Penal > Ação Penal`).

### 5. Verificações finais no pacote

- `make lint`: `21 files already formatted`, `All checks passed!`.
- `make publicacao`: `e34-null-lex (target 96%, threshold 0.8828)`, `git diff --stat publicacao.csv` vazio (preservação exata de `150/559` publicadas).
- `make comparar`: `5 models compared in 29.1 s` em `reports/comparacao-modelos.{csv,md}`.
