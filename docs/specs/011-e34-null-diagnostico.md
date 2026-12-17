# Spec 011: diagnóstico M4 — `E34-null` enxuto (6 e 7 atributos + logit nulo `s0`)

| Campo | Valor |
| --- | --- |
| Status | **Concluída** em 17/12/2026: **REPROVADO no critério M4** — ambas as variantes `E34-null` falham na régua de 95% no LOO aninhado (`91,2%` e `91,9%`, vazando `fora` até `p = 0,972`); campeão `e17-dup-title` mantido e revisão M3 dispensada para este ciclo |
| Criada em | 17/12/2026 |
| Origem | Marco M4 do plano consolidado (Fase 3), executado como diagnóstico pré-M3 para medir se `E34-null` justifica o esforço de revisão humana das 165 fichas `E27` (M3) |
| Notebook | `notebooks/2.0-ra-spec011-e34-null.ipynb` |
| Depende de | [Spec 007](007-cobertura.md), [Spec 008](008-confianca-e-rotulos-recentes.md), [Spec 010](010-higiene-e-diagnosticos-m1-m2.md) |
| Relacionada a | `references/temas_enriquecidos/fichas.jsonl`, `references/embeddings/fichas.npy`, `desafio_vde/modeling/validation.py` (`groupkfold_by_l1`) |

## Contexto

- Na Spec 007/008, `E34` (*listwise* softmax com 13 atributos) elevou o top-1 de `58/92` para `75/92` (`-0,1153` de log-loss nas 92 válidas), mas falhou no alvo de 95% em LOO aninhado (`22/24 = 91,7%`) e sofreu penalidade de `+6,76` nats nas 8 questões `fora` por forçar $\sum_{j=1}^{15} p_j = 1$ (além da instabilidade do atributo esparso `E30`).
- A Fase 3 propôs testar **uma** família enxuta (`E34-null`, `C = 1,0` fixo *a priori*, sem busca de hiperparâmetros) removendo `E30`/`E23`/`E26` e adicionando um único logit escalar absorvente $s_0 \in \mathbb{R}$ no denominador da softmax:
  $$p_k(x) = \frac{\exp(w^\top \phi(x, c_k))}{\exp(s_0) + \sum_{j=1}^{15} \exp(w^\top \phi(x, c_j))}, \qquad p_{\text{null}}(x) = \frac{\exp(s_0)}{\exp(s_0) + \sum_{j=1}^{15} \exp(w^\top \phi(x, c_j))}$$
- **Duas variantes fixadas *a priori*:**
  1. `E34-null-lex` (**6 atributos + $s_0$**, 100% lexical, zero embeddings): 5 atributos do `E12` + `z_bm25_ficha`.
  2. `E34-null-lex+e5` (**7 atributos + $s_0$**): 5 atributos do `E12` + `z_bm25_ficha` + `cos_e5_ficha`.
- **Bloqueio de conformidade (seção 4 do PDF):** este notebook é estritamente diagnóstico. Mesmo que uma variante passe todos os critérios, **nenhum modelo com `E27` entra em produção antes da revisão humana (M3) das fichas**. Se ambas falharem, poupa-se o esforço de M3 e segue-se direto para M5 (relatório + memo ao professor) com `e17-dup-title`.

## Critérios de aprovação (todos obrigatórios para justificar M3)

1. LOO aninhado a 95%: precisão `>= 95,0%` com **`0` erros `fora`**.
2. Cobertura no LOO aninhado a 95%: acertos publicados **estritamente `> 22`** (ganho real sobre os `22/23` do `e17-dup-title`).
3. Paridade zero-shot (`groupkfold_by_l1`): sem degradação relevante em temas L1 inéditos.
4. Estabilidade entre coortes nas 559 avaliadas: teste exato de Fisher (`Q0001–Q0359` vs. `Q0360–Q0659`) com `p >= 0,05`.

## Tarefas

- [x] Criar esta spec (`docs/specs/011-e34-null-diagnostico.md`).
- [x] Rodar `notebooks/2.0-ra-spec011-e34-null.ipynb` (LOO, LOO aninhado, log-loss válidas vs. `fora`, `groupkfold_by_l1`, projeção 559 e Fisher por coorte).
- [x] Registrar veredito M4 em `Resultados`.

## Resultados (notebook `2.0`, 17/12/2026)

| Modelo | LOO top-1 | Log-loss (all / in-tax / `fora` sum) | `fora` max `p` | LOO aninhado 95% (`tema` / `fora`) | `GroupKFold`-by-L1 | 559 aval. (banco / rec., Fisher `p`) | Risco `<95%` (Beta-Binom) | Veredito M4 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `e17-dup-title` (campeão) | `58/92` | `0,5786` / `0,5478` / `7,46` | `0,8701` | **`22/23` (`95,7%`, `1`/`0`)** | `58/92`, `21/22` (`95,5%`) | `92/559` (`16,5%`; `15,4%`/`17,3%`, `p=0,5692`) | **`50,1%`** | **Mantido** |
| `E34-null-lex` (`6` feat + `s0`) | `74/92` | `0,4742` / `0,4140` / `9,33` | `0,9723` | `31/34` (`91,2%`, `2`/`1`) | `74/92`, `30/31` (`96,8%`, `1` fora) | `150/559` (`26,8%`; `23,6%`/`29,7%`, `p=0,1255`) | `81,3%` | **REPROVADO** |
| `E34-null-lex+e5` (`7` feat + `s0`) | `75/92` | `0,4677` / `0,4101` / `9,04` | `0,9692` | `34/37` (`91,9%`, `1`/`2`) | `75/92`, `36/37` (`97,3%`, `1` fora) | `158/559` (`28,3%`; `23,9%`/`32,0%`, `p=0,0384`) | `80,0%` | **REPROVADO** |

### Diagnóstico do mecanismo
- **Ganho real de ranqueamento e log-loss:** `E34-null-lex` e `E34-null-lex+e5` cortam o log-loss global em `-0,104` a `-0,111` nats (`0,5786 → 0,4677`) e elevam top-1 para `74–75/92`, com excelente paridade zero-shot em `GroupKFold`-by-L1 (`74–75/92`).
- **Por que ambos falham na régua de 95%:** o logit escalar constante `s0` (`≈ 3,3`) não compensa a cegueira de escala absoluta para questões `fora` quando `z_bm25_ficha` (`+1,51` / `+1,36`) e `disc_signal` (`+1,25` / `+1,30`) dominam o escore (`raw_tfidf_e4` fica em `+0,02–0,08` e `cos_e5_ficha` tem AUROC OOD de apenas `0,645`). Assim, uma questão `fora` com pico lexical em `z_bm25_ficha` atinge `p = 0,972` e vaza para `publicar`, derrubando a precisão aninhada para `91,2%–91,9%` e elevando o risco beta-binomial de ficar abaixo de 95% para `80%–81%` (além de `E34-null-lex+e5` violar estabilidade de coorte, Fisher `p = 0,0384`).
- **Decisão operacional:** produção permanece congelada em **`e17-dup-title`** (`publicacao.csv` e `previsao.txt` inalterados). Não é necessário investir tempo na revisão manual das 165 fichas `E27` (M3) neste ciclo; o projeto está pronto para o **M5** (Relatório de 4 páginas, Memo de 1 página para o professor e atualização final do `README.md`).
