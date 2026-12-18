# Spec 014: preparação da micro-auditoria (Fase 1), auditorias `E17`/`E27`/`E37` e protótipo `E36` (Fase 2)

| Campo | Valor |
| --- | --- |
| Status | **Concluída** em 17/12/2026: folha de micro-auditoria (`149` recentes) + manifesto SHA-256 exportados; auditorias `E17`, `E27` e `E37` executadas; protótipo `E36` medido exclusivamente no notebook `2.3` (sem editar pacote nem produção) |
| Criada em | 17/12/2026 |
| Origem | Plano de Ataque (Fase 1 e preparação de protótipo da Fase 2) sobre o campeão `e34-null-lex` (`PUBLICATION_TARGET = 0,96`) |
| Notebook | `notebooks/2.3-ra-spec014-micro-auditoria-e36.ipynb` |
| Depende de | [Spec 010](010-higiene-e-diagnosticos-m1-m2.md), [Spec 011](011-e34-null-diagnostico.md), [Spec 012](012-promocao-e34-null-lex.md), [Rascunho 008](rascunho-008-adicoes.md) |
| Relacionada a | `publicacao.csv`, `references/temas_enriquecidos/fichas.jsonl`, `references/normas/faixas_artigos.csv`, `references/auditoria/micro_auditoria_recentes.csv`, `references/auditoria/micro_auditoria_manifest.json` |

## Contexto

O modelo em produção (`e34-null-lex`, `PUBLICATION_TARGET = 0,96`) alcança `74/92` no 1º colocado e `30/31 (96,8%)` no LOO aninhado a `96%` nos `100` rótulos do banco (`Q0001–Q0359`), publicando `150/559 (26,8%)` questões avaliadas (`61/259 = 23,6%` no banco e `89/300 = 29,7%` nas recentes `Q0360–Q0659`). Entretanto, duas frentes precisam de preparação e diagnóstico antes de qualquer nova promoção no pacote:

1. **Fase 1 (Medição externa nas recentes `Q0360–Q0659`):** nenhuma das `300` questões recentes possui rótulo na `folha_verdade.csv`. É necessário exportar uma folha de micro-auditoria estratificada (`149` questões: todas as `89` `publicar` + amostra estratificada determinística de `60` `revisar`, `seed = 42`) com pré-registro em manifesto SHA-256 para julgamento humano externo, além de auditar juridicamente as isenções do guardrail `E17` nas recentes (especialmente `Q0549` e `Q0551`).
2. **Fase 2 (Higiene `E27`/`E37` e protótipo `E36`, estritamente em notebook):**
   - Medir a higiene das fichas `E27` (termos de exposição zero nas `659`, top `165` fichas que cobrem `80%` da exposição) e testar o impacto da poda desses termos em `N=100`.
   - Auditar a regra de admissão `E37` (`K_MIN >= 20` questões no pool em `N=100`) para atributos candidatos (`E30`, `E20`, pistas `nao_confundir_com`, etc.).
   - Prototipar em 2 estágios o cabeçalho desacoplado de confiança/OOD **`E36`**, preservando a ordenação do `E34-null-lex` e ajustando uma regressão logística regularizada (`C = 1,0`, OOF interno via `GroupKFold(5)`) sobre `(logit(p_top1), margin_12, max_raw_tfidf_e4, max_raw_bm25_ficha)` para prever acerto do 1º colocado e suprimir `fora_da_taxonomia` (como `Q0043`).

## Restrições de escopo

- **Zero edições em** `desafio_vde/`, `publicacao.csv`, `reports/` ou `references/temas_enriquecidos/fichas.jsonl`.
- Todo código experimental da Fase 2 permanece exclusivamente no notebook `2.3` e nos resultados desta spec; os artefatos exportados da Fase 1 ficam em `references/auditoria/`.
- Nenhuma chamada a LLM e nenhuma fabricação de rótulos humanos.

## Objetivo

1. Exportar `references/auditoria/micro_auditoria_recentes.csv` (`149` questões recentes) e `references/auditoria/micro_auditoria_manifest.json` (contagens, estratos e SHA-256 do CSV em branco).
2. Auditar `Q0549`, `Q0551` e todas as demais questões recentes com top-1 em título duplicado isentas pelo `E17` em `publicacao.csv`, avaliando a solidez jurídica de cada isenção.
3. Quantificar a exposição dos `termos_distintivos` em `fichas.jsonl`, o suporte no pool em `N=100` sob `E37` (`K_MIN >= 20`) e o efeito da poda de termos de exposição zero em `N=100`.
4. Prototipar o cabeçalho `E36` no notebook `2.3` e medir LOO agrupado, LOO aninhado (`95%` e `96%`), `GroupKFold(5)` por L1 (`95%` e `96%`), confiança na `Q0043`, faixa `V1` abaixo de `τ`, risco de Jeffreys `< 95%` e paridade entre `banco` e `recentes` (`KS` e `Fisher p`).

## Tarefas

- [x] Criar esta spec (`docs/specs/014-micro-auditoria-e36-prototipo.md`).
- [x] Implementar `notebooks/2.3-ra-spec014-micro-auditoria-e36.ipynb` (texto em pt-BR, código em inglês).
- [x] Executar `notebooks/2.3-ra-spec014-micro-auditoria-e36.ipynb` (`nbconvert --execute --inplace`) gerando `references/auditoria/micro_auditoria_recentes.csv` e `micro_auditoria_manifest.json`.
- [x] Registrar todos os números medidos e conclusões em `Resultados` desta spec e concluir status.

## Resultados (notebook `2.3`, 17/12/2026)

### 1. Exportação da micro-auditoria (Fase 1)

- **Arquivos gerados:**
  - `references/auditoria/micro_auditoria_recentes.csv` (`149` questões recentes de `Q0360–Q0659`, `0` sobreposição com `folha_verdade.csv`). Colunas: `id`, `enunciado_limpo`, `alternativas_limpas`, `disciplina_origem`, `assunto_origem`, `estrato`, `decisao_sistema`, `confianca_sistema`, `motivo_sistema`, `sugestao_tema_id`, `sugestao_caminho`, `veredito_professor` (`Correto`/`Errado`/`Fora`, em branco), `tema_correto_opcional` (em branco) e `observacoes` (em branco).
  - `references/auditoria/micro_auditoria_manifest.json` (contagens, critérios, listas de IDs e hashes de pré-registro).
- **Pré-registro SHA-256:**
  - `micro_auditoria_recentes.csv`: `98c2a0ecc6e1ea0e2c7547469c789bc36fa5f18aa1017154ffcb994f146b7fbe`
  - `publicacao.csv`: `bfd145c76df04b3a485c665a2584b692ff674dfd13b1c80fd24cf2dbe8cd2266`
  - `questoes.jsonl`: `318f1fea970633a4d84eb5a4dd071b2ae76ad3e49288a073ab381f61a09da3f3`
- **Composição dos estratos (`149/300` recentes, `seed = 42`):**
  - `publicar`: **`89`** (todas as `89` questões recentes com `decisao == "publicar"`).
  - `revisar_alta_confianca`: **`20`** (top-20 maior confiança `> 0,75`, abaixo do limiar e sem guardrail: faixa `0,8277` a `0,8807`).
  - `revisar_guardrail_dup_conflito`: **`20`** (amostra aleatória determinística `seed = 42` dentre as `24` retidas por `titulo_duplicado_entre_disciplinas` ou `conflito`).
  - `revisar_baixo_suporte_militar`: **`20`** (todas as `10` questões militares `— sugerir fora` + as `10` questões restantes de menor suporte lexical conjunto `max_raw_tfidf_e4` + `max_raw_bm25_ficha`).

### 2. Auditoria das isenções do `E17` nas recentes (`Q0360–Q0659`)

- Das `33` questões recentes com top-1 em título duplicado em `publicacao.csv`, **`18`** são bloqueadas pelo `E17` e **`15`** são isentas (`2` `publicar`, `13` `revisar` abaixo do limiar com `confianca <= 0,8604`).
- **`Q0549` (`publicar`, `confianca = 0,8911`, `pred = 4703` *Direito Penal - Legislação Especial > Lei de Execução Penal*, gêmeo `6734` *Processo Penal > Lei de Execução Penal*):**
  - `disciplina_origem = "Direito Penal"`, `assunto_origem = ""`. O enunciado pergunta literalmente quais são os órgãos da execução penal na Lei nº 7.210/84 (art. 61: Conselho Penitenciário, Patronato, Defensoria Pública, CNJ).
  - **Diagnóstico jurídico/empírico — ISENÇÃO FRÁGIL:** embora `4703` seja plausível no banco (`Q0052`, `Q0061`, `Q0091`), a `folha_verdade.csv` registra **`Q0138`** com `disciplina_origem = "Direito Penal"` e rótulo **`6734` (`Processo Penal > Lei de Execução Penal`)** sem `4703` nos extras (`Q0324` também lista `6734` nos extras). Como órgãos da execução penal têm forte caráter processual/administrativo da execução e `Q0549` está a apenas `+0,0083` do limiar (`0,8828`), confiar na `disciplina_origem` (`~45%` de ruído) para isentar `4703` vs. `6734` expõe a publicação a erro de gêmeo caso a equipe rotule como `6734`.
- **`Q0551` (`publicar`, `confianca = 0,9524`, `pred = 5466` *Processo Penal > Ação Penal*, gêmeo `5063` *Penal > Ação Penal*):**
  - `disciplina_origem = "Processo Penal"`, `assunto_origem = "Condições para o Exercício da Ação Penal"`. O enunciado cobra condições genéricas e específicas da ação penal (representação/requisição, possibilidade jurídica do pedido, interesse de agir).
  - **Diagnóstico jurídico — ISENÇÃO SÓLIDA:** condições da ação são matéria estritamente processual penal (`5466`), coerente com a origem e com o conteúdo do enunciado.
- **Demais `13` isentas (todas em `revisar`, `confianca` de `0,2239` a `0,8604`):** `12` em `5466` (`Processo Penal > Ação Penal`) e `1` em `5063` (`Q0442`, `Direito Penal`). Mesmo com erro de ranqueamento em `Q0477` (*ação civil ex delicto*) e `Q0511` (*carta rogatória*) e sobreposição CP/CPP em `Q0615`, todas já ficam retidas em `revisar` pelo limiar (`conf <= 0,8604 < 0,8828`).

### 3. Higiene das fichas `E27` e auditoria `E37` (`K_MIN >= 20`)

- **Exposição dos termos (`fichas.jsonl` nas `659` questões):**
  - Total de `termos_distintivos` nas `371` fichas: **`4.518`**.
  - Termos com **exposição zero** nas `659` questões: **`1.930` (`42,7%`)**; termos expostos (`>= 1` questão): `2.588` (`57,3%`).
  - Exposição total: **`15.913`** pares termo–questão.
  - Curva de exposição: **`69`** fichas cobrem `50%`, **`165`** fichas cobrem **`80,0%`**, **`222`** fichas cobrem `90%`.
- **Auditoria `E37` (`K_MIN >= 20` questões no pool em `N = 100`, sem rótulos):**
  - Admitidos (`>= 20/100`): `z_bm25_word12` (`100`), `z_bm25_char` (`100`), `z_tfidf_e4` (`100`), `raw_tfidf_e4` (`100`), `disc_signal` (`98`), `z_bm25_ficha` (`100`), `E20 norma_no_candidato` (`27`), `nao_confundir_com BM25 (pistas)` (`100`) e `nao_confundir_com par-irmao no pool` (`100`).
  - Rejeitado (`< 20/100`): **`E30 artigo_no_candidato` (`9/100`)** — confirmado como atributo esparso sujeito a instabilidade entre dobras.
- **Teste em `N = 100` com `fichas` podadas (removendo os `1.930` termos de exposição zero em memória):**
  - `e34-null-lex (original)`: top-1 `74/92` | log-loss OOF `0,4742` | nested `95%`: `31/34 (91,2%, fora=1)` | nested `96%`: `30/31 (96,8%, fora=1)` | `GroupKFold`-by-L1 `96%`: `30/31 (96,8%)`.
  - `e34-null-lex (fichas podadas)`: top-1 **`74/92`** | log-loss OOF **`0,4623`** (`-0,0119`) | nested `95%`: `37/39 (94,9%, fora=2)` | nested `96%`: `37/39 (94,9%, fora=2)` | `GroupKFold`-by-L1 `96%`: `38/39 (97,4%)`.
  - *Leitura:* a poda reduz o comprimento médio (`avgdl`) do BM25 das fichas e melhora o log-loss global (`0,4742 -> 0,4623`), mas permite o vazamento de uma segunda questão `fora` para o topo da confiança, fazendo o LOO aninhado a `96%` cair abaixo do alvo (`94,9% < 96%`).

### 4. Protótipo do cabeçalho desacoplado `E36` (somente no notebook `2.3`)

- Coeficientes padronizados do ajuste completo (`C = 1,0` sobre OOF `GroupKFold(5)` interno): `logit_p_top1 = +0,6048`, `margin_12 = +0,5531`, `max_raw_tfidf_e4 = +0,5583`, `max_raw_bm25_ficha = -0,1353`, `intercept = +1,4351`.
- Comparação direta no mesmo protocolo (`N = 100` e `559` avaliadas):

| Modelo | Alvo | Top-1 LOO | Log-loss LOO | `Q0043` (`fora` max) | LOO aninhado (Wilson) | `GroupKFold(5)`-by-L1 | Faixa `V1` abaixo de `τ` | `559` avaliadas (`banco` vs `recentes`) | Fisher `p` / KS (`p`) | Risco Jeffreys `< 95%` |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `e34-null-lex` (campeão) | `95%` | `74/92` | `0,4742` | `0,9723` (`0,9723`) | `31/34` (`91,2%`, `2` tema, `1` fora) `[77,0%, 97,0%]` | `30/31` (`96,8%`) | `8/10 (80%)` `[49,0%, 94,3%]` | `150/559` (`26,8%`; `23,6%` vs `29,7%`) | `0,1255` / `0,0849` (`0,2498`) | `81,3%` |
| `e34-null-lex` (campeão) | **`96%`** | `74/92` | `0,4742` | `0,9723` (`0,9723`) | **`30/31` (`96,8%`, `0` tema, `1` fora)** `[83,8%, 99,4%]` | **`30/31` (`96,8%`)** | `8/10 (80%)` `[49,0%, 94,3%]` | `150/559` (`26,8%`; `23,6%` vs `29,7%`) | `0,1255` / `0,0849` (`0,2498`) | **`37,0%`** |
| `e36-head-proto` (notebook) | `95%` | `74/92` | `0,4810` | **`0,9485`** (`0,9485`) | `37/39` (`94,9%`, `1` tema, `1` fora) `[83,1%, 98,6%]` | `25/26` (`96,2%`) | `8/10 (80%)` `[49,0%, 94,3%]` | `149/559` (`26,7%`; `23,9%` vs `29,0%`) | `0,1810` / `0,1029` (`0,0960`) | `54,0%` |
| `e36-head-proto` (notebook) | `96%` | `74/92` | `0,4810` | **`0,9485`** (`0,9485`) | `37/39` (`94,9%`, `1` tema, `1` fora) `[83,1%, 98,6%]` | `25/26` (`96,2%`) | `8/10 (80%)` `[49,0%, 94,3%]` | `149/559` (`26,7%`; `23,9%` vs `29,0%`) | `0,1810` / `0,1029` (`0,0960`) | `54,0%` |

- **Diagnóstico do protótipo `E36`:**
  1. O cabeçalho de 2 estágios reduz a confiança da `Q0043` (`0,9723 -> 0,9485`, `-0,0238`) e eleva o LOO aninhado no alvo `95%` de `31/34 (91,2%)` para `37/39 (94,9%)`, mantendo `GroupKFold(5)`-by-L1 em `25/26 (96,2%)` e boa paridade entre coortes (`Fisher p = 0,1810`).
  2. Contudo, como `Q0043` possui suporte lexical bruto acima da mediana in-taxonomy (`max_raw_tfidf_e4 = 0,2454` vs. mediana `0,2290`; `max_raw_bm25_ficha = 60,94` vs. mediana `53,36`), a supressão puramente lexical não retira `Q0043` do topo (`0,9485 >= tau_prod 0,8914`), e no alvo `96%` o protótipo fica em `37/39 (94,9% < 96%)`, elevando o risco de Jeffreys `< 95%` de `37,0%` (`e34-null-lex`) para `54,0%` e deixando o `KS` da confiança em `0,1029 (p = 0,0960)`.
  3. **Conclusão:** manter `e34-null-lex` (`PUBLICATION_TARGET = 0,96`) em produção na Fase 1/Fase 2 atual e aguardar o retorno humano da micro-auditoria das `149` recentes antes de qualquer alteração de modelo ou `E17` em `4703`/`6734`.
