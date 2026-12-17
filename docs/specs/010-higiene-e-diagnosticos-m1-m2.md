# Spec 010: higiene de produção (M1) e diagnósticos de validação (M2)

| Campo | Valor |
| --- | --- |
| Status | **Concluída** em 17/12/2026: M1 aplicado (`predict.py`, `models.py`, `validation.py`, `publicacao.csv`, `previsao.txt`) e todos os diagnósticos M2 aprovados no notebook `1.9` |
| Criada em | 17/12/2026 |
| Origem | Plano consolidado da Fase 3 (Marcos M1 e M2), com aprovação explícita de Rafael em 17/12/2026 (mantendo Direito Penal Militar em `revisar` e condicionando M4 à revisão humana de `E27` em M3) |
| Notebook | `notebooks/1.9-ra-spec010-higiene-diagnosticos.ipynb` |
| Depende de | [Spec 004](004-calibracao-e-decisao.md), [Spec 007](007-cobertura.md), [Spec 009](009-margem-de-seguranca.md) |
| Relacionada a | `desafio_vde/modeling/predict.py`, `desafio_vde/modeling/models.py`, `desafio_vde/modeling/train.py`, `desafio_vde/modeling/validation.py`, `previsao.txt`, `publicacao.csv` |

## Contexto

A auditoria forense do repositório identificou quatro pendências concretas de higiene no campeão atual (`e17-dup-title`) e três diagnósticos de leitura (0 graus de liberdade novos) necessários antes da revisão humana das fichas `E27` (M3) e de qualquer teste do `E34-null` (M4):

- **Pendências M1 (higiene de produção, risco zero):**
  1. `desafio_vde/modeling/predict.py` (`classify()`, linha 88) ainda instancia `E12Reranker()` fixo em vez de `get_model(DEFAULT_MODEL)` (`e17-dup-title`), e a docstring ainda cita `e12-reranker` como padrão.
  2. `E17` (`dup_title_unconfirmed` em `desafio_vde/modeling/models.py`, linhas 328–346) tem assimetria em `Processo Penal`: como `IN_TREE_DISCIPLINE_MAP["Processo Penal"] == {"Processo Penal"}`, títulos duplicados como `6734` (*Lei de Execução Penal*, Processo Penal vs. `4703`, Legislação Especial) não são bloqueados quando `disciplina_origem == "Processo Penal"`, confiando numa disciplina de origem com ~45% de ruído.
  3. As 10 questões de `Direito Penal Militar` e `Direito Processual Penal Militar` em `Q0360–Q0659` ficam em `revisar` (decisão de Rafael), mas ganham clareza operacional com `motivo` explícito sugerindo `fora` ao professor.
  4. `previsao.txt` está desatualizado: ainda cita `e12-reranker` (`94/559 = 0,17`, sem o guardrail `E17`) e usa um intervalo híbrido Clopper–Pearson/Wilson para o parâmetro `p` em vez do intervalo preditivo beta-binomial de Jeffreys (Spec 009) acompanhado de ressalvas explícitas de coorte `C2` (`Q0360–Q0659`) e viés de pós-seleção em `N=100`.
- **Diagnósticos M2 (somente leitura, 0 parâmetros novos):**
  1. **`GroupKFold`-by-L1:** verificar paridade de precisão em temas L1 nunca vistos no treino (310/371 temas ativos não aparecem na `folha_verdade.csv`).
  2. **Direção de varredura de `select_threshold_for_target`:** comparar varredura crescente (atual) vs. decrescente (estilo FST) no LOO aninhado, verificando se a varredura decrescente colapsa para cobertura `0%` quando há um erro no top-10 (`min_pub = 10`).
  3. **Paridade de IDF indutivo (produção 50k/semana):** comparar `idf_corpus="combined"` (659 questões + temas) vs. IDF congelado no banco (`Q0001–Q0359`) ou só nos temas, validando ausência de deriva no modo streaming.

## Objetivo

1. Executar os diagnósticos M2 (e auditar o impacto exato da assimetria `E17` em `6734`) no notebook `1.9`.
2. Aplicar os ajustes M1 no pacote (`predict.py`, `models.py`), regenerar `publicacao.csv` e `reports/comparacao-modelos.{csv,md}`, atualizar `previsao.txt` e validar `make lint`.

## Tarefas

- [x] Criar esta spec (`docs/specs/010-higiene-e-diagnosticos-m1-m2.md`).
- [x] Rodar notebook `notebooks/1.9-ra-spec010-higiene-diagnosticos.ipynb` (auditoria `E17`, `GroupKFold`-by-L1, varredura de limiar, IDF indutivo, intervalo preditivo beta-binomial).
- [x] Aplicar correções M1 em `desafio_vde/modeling/predict.py`, `desafio_vde/modeling/models.py` e `desafio_vde/modeling/validation.py` (`groupkfold_by_l1`).
- [x] Regenerar `publicacao.csv` (`make publicacao`), `reports/comparacao-modelos.md` (`make comparar`), atualizar `previsao.txt` e validar `make lint`.
- [x] Registrar resultados finais nesta spec.

## Resultados

### Diagnósticos M2 e auditoria `E17` (notebook `1.9`, 17/12/2026)

1. **Auditoria `E17` (`Processo Penal` / `6734`):** das `62` questões com top-1 em título duplicado, **0** questões em `6734` (*Lei de Execução Penal*, Processo Penal) foram isentas pelo `E17`. Das `28` isentas no total, apenas **`Q0019`** (`Processo Penal`, `5466 Ação Penal`, `conf = 0,9525`) é publicada (já validada na Spec 004); as outras `27` ficam abaixo de `0,7365` e já vão para `revisar`. **Decisão:** manter `dup_title_unconfirmed` inalterado (risco zero).
2. **M2.1 — `GroupKFold(5)` por tema L1 (100% temas L1 inéditos na validação):**
   - `Grouped LOO (question_id)`: `58/92` top-1 | `τ = 0,8836` → `22/23 (95,7%, 0 fora)`.
   - `GroupKFold(5) por L1`: **`58/92` top-1** | `τ = 0,8751` → **`21/22 (95,5%, 0 fora)`** | no `τ` de produção (`0,8836`) → **`20/21 (95,2%)`**.
   - **PASS:** zero inflação por tema visto. Utilitário `groupkfold_by_l1` promovido para `desafio_vde/modeling/validation.py` para reuso no M4.
3. **M2.2 — Varredura de limiar (`select_threshold_for_target`):**
   - Atual (crescente): LOO aninhado **`22/23 (95,7%, 0 fora)`**, `τ = 0,8836`, `0/100` dobras `inf`.
   - Decrescente (estilo FST): LOO aninhado `19/20 (95,0%, 0 fora)`, `τ = 0,9299` (colapso de cobertura `92 → 67/559` idêntico à Spec 009), `0/100` dobras `inf`.
   - **PASS (manter regra atual):** a varredura decrescente perde cobertura e piora a precisão aninhada.
4. **M2.3 — Paridade de IDF indutivo (streaming 50k/semana):**
   - `combined` (659 + temas): `58/92` top-1 | aninhado `22/23 (95,7%)` | `τ = 0,8836` | `92/559` publicadas.
   - `bank_plus_topics` (`Q0001–Q0359` + temas, congelado sem ver `C2`): **`58/92` top-1** | aninhado **`20/21 (95,2%)`** | `τ = 0,8912` | **`93/559` publicadas**.
   - `topics_only` (sem questões): `65/92` top-1 | aninhado `17/19 (89,5%)` | `τ = 0,9117` | `76/559` publicadas.
   - **PASS:** congelar o IDF no banco reproduz o desempenho de produção sem deriva transdutiva→indutiva (e confirma a necessidade de incluir questões de referência no IDF em streaming).
5. **Intervalo preditivo beta-binomial de Jeffreys (`Beta(22,5; 1,5)` em `N = 92`):** média posterior `93,8%`, **IC preditivo 95% = `[80,4%, 100,0%]` (`0.80-1.00`)**, `P(prec < 95%) = 50,1%`.

### Correções M1 aplicadas (17/12/2026)

- `desafio_vde/modeling/predict.py`: `classify()` corrigido para usar `get_model(DEFAULT_MODEL)` (`e17-dup-title`) em vez de `E12Reranker()`; docstring atualizada.
- `desafio_vde/modeling/models.py`: nas `10` questões de `Direito Penal Militar` / `Direito Processual Penal Militar` (`Q0360–Q0659`), mantidas em `revisar`, o `motivo` agora termina com ` — sugerir fora`.
- `desafio_vde/modeling/validation.py`: adicionado `groupkfold_by_l1` (somente diagnóstico, 0 parâmetros).
- `publicacao.csv` regenerado (`make publicacao`): **`92/559` (`16,5%`) `publicar`** (`40/259 = 15,4%` banco, `52/300 = 17,3%` recentes, Fisher `p = 0,5692`), **`467` `revisar`** (`19` bloqueadas por `E17`, `10` militares com `— sugerir fora`), **`0` `fora`**.
- `previsao.txt` sincronizado com `e17-dup-title` (`precisao_prevista: 0.95`, `precisao_intervalo: 0.80-1.00`, `cobertura_prevista: 0.16`, `cobertura_intervalo: 0.14-0.20`), incluindo ressalvas explícitas de coorte `C2` e viés de pós-seleção.
- `make comparar` e `make lint` verificados com sucesso.
