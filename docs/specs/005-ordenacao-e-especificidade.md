# Spec 005: normas citadas, ordenação e descida ao nível 2

| Campo | Valor |
| --- | --- |
| Status | Concluída (em 17/12/2026) |
| Criada em | 16/12/2026 |
| Origem | Parte da v2 da Spec 004, escrita pelo Claude (Claude Code) a partir do conselho de ciência de dados convocado por Rafael e separada por decisão dele em 16/12/2026 ([registro](../sugestoes-aceitas.md)). O registro de normas em arquivo de dados é sugestão do Claude, aceita por Rafael com a exigência de ser fácil de atualizar quando a lei muda ou chegam questões de outros temas; a descida ao nível 2 vem da decisão de Rafael de que a especificidade importa. Aprovada por Rafael em 16/12/2026, com decisões sobre as 3 perguntas em aberto (incluindo importar fonte oficial externa de leis — API de Dados Abertos do Senado Federal, sugerida pelo Antigravity / Gemini) e abertura do portão para as etapas 2–3 |
| Notebook | [`notebooks/1.4-ra-spec005-ordenacao-especificidade.ipynb`](../../notebooks/1.4-ra-spec005-ordenacao-especificidade.ipynb) |
| Depende de | [Spec 004](004-calibracao-e-decisao.md) (concluída em 16/12/2026: etapa 0 abriu o portão de ordenação com teto de `31` acertos no pool; `E16` não entrou; campeão vigente `e17-dup-title`) e [Spec 003](003-estrutura-multimodelos.md) (concluída em 16/12/2026) |
| Relacionada a | [Spec 006](006-representacao-dos-temas.md); [`decisoes.md`](../decisoes.md); [`sugestoes-aceitas.md`](../sugestoes-aceitas.md) |

## Contexto

O funil, os fatos medidos e os limites estatísticos estão no [Contexto da Spec 004](004-calibracao-e-decisao.md#contexto). Os que importam aqui:

- **31 das 34 perdas no 1º colocado acontecem dentro do pool** (`89/92` no pool, `58/92` em 1º). Ordenar melhor é onde há mais a ganhar.
- **Normas citadas não pontuam hoje.** `91` das 659 questões citam uma lei ("Lei nº 11.340", "Lei 9.099"), mas nenhum caminho de tema tem número de lei e o BM25 `word` monta o vocabulário só com o texto dos temas. O tokenizador padrão ainda parte `11.340` em `11`/`340`.
- **O `E5` foi descartado em 16/12/2026 por ser manual demais.** Ao decidir as perguntas da Spec 004 v2, Rafael aceitou dicionários de normas, mas não um script com as leis fixas no código: quer um desenho fácil de atualizar quando a lei muda (lei nova, revogada, renumerada) ou chegam questões de outros temas.
- **Descer ao nível 2 só ganha especificidade.** Um subtema publicado só conta como certo se o tema pai também contar ([dedução na Spec 004](004-calibracao-e-decisao.md#contexto)); quando o central é o próprio tema de nível 1, qualquer filho conta como certo, e quando o central é um subtema, um irmão conta como erro. Rafael decidiu que a especificidade importa, então a descida entra com o custo em precisão medido.

## Objetivo

1. Dar ao classificador um **registro de normas** que vive em arquivo de dados versionado, se atualiza por comando a partir das questões, se liga aos temas sem tema nenhum escrito à mão e alimenta um atributo do reordenador.
2. Testar duas extensões do reordenador (normas citadas, visão "foco") contra o campeão, com a regra de entrada da Spec 004.
3. Publicar no nível 2 quando a descida não custar precisão, medindo quanto de especificidade se ganha.

## Fora do escopo

- Dicionário de leis e artigos escrito à mão no código (`E5`, descartado em 16/12/2026).
- Ligar artigos a temas (faixas de artigos por tema). O registro guarda o artigo citado, e a mesma estrutura aceitaria um arquivo de faixas no futuro, mas escrevê-lo é trabalho manual que esta spec não faz.
- Representação dos temas (descrições, perfis minerados): [Spec 006](006-representacao-dos-temas.md).
- O que a [Spec 004](004-calibracao-e-decisao.md#fora-do-escopo) já deixa de fora (LLM, componentes densos como embeddings, `extras_ids`, `E13`, gerar o `previsao.txt` por código).

## Requisitos

1. **Protocolo comum:** os requisitos 1 a 11 da [Spec 004](004-calibracao-e-decisao.md#requisitos) valem aqui, inclusive a divisão de α (`E20` e `E21` são 2 das 7 comparações primárias, `p < 0,05/7 ≈ 0,0071` cada; contagem redividida na v3 da Spec 006, 16/12/2026).
2. **Nenhuma lei no código.** `desafio_vde/statutes.py` contém só a gramática genérica das citações e a lógica de carga, validação e ligação. Nomes, números, siglas e situação das normas ficam no arquivo de dados.
3. **Nenhum `tema_id` no registro.** A ligação norma → tema é calculada a cada execução a partir de `temas.csv`, para que temas novos ou renomeados não exijam editar o registro.
4. **Atualização sem mexer em código.** Lei nova, revogação, sucessão e questões novas (inclusive de outras disciplinas) se resolvem editando uma linha do registro ou rodando `make normas`. A única mudança de código prevista é uma forma de citação nova na gramática, conferida por `assert`.
5. **Sem rótulos na construção do registro e da ligação.** O catálogo oficial externo vem da API de Dados Abertos do Senado Federal (`legis.senado.leg.br/dadosabertos/legislacao/`, versionado como instantâneo em `references/normas/` com data, URL e hash); a mineração complementar sai do texto das questões; a ligação sai do texto dos temas. Os rótulos só entram na avaliação.
6. **Regeneração.** `make publicacao` lê o registro versionado em `references/normas/normas.csv` (gerado offline a partir do instantâneo oficial versionado + `data/raw/` por `make normas`, com opção de refrescar da API do Senado quando desejado) e continua offline, determinístico e sem modelo de linguagem.

## Plano

### Registro de normas (etapa 1)

**Arquivos:**

| Caminho | Conteúdo | Quem escreve |
| --- | --- | --- |
| `references/normas/senado_apelidos.csv` (e `senado_proveniencia.json`) | Instantâneo versionado do catálogo oficial da API de Dados Abertos do Senado Federal (`legis.senado.leg.br/dadosabertos/legislacao/lista` e `/{id}`): normas federais com `apelido` oficial (`LEI`, `DEL`, `LCP`, `CON`), ementa, `situacao` e revogação total (`sucedida_por`), com data, URLs e SHA-256 | Importação da API oficial do Senado (atualizável por comando; versionado para execução offline) |
| `references/normas/normas.csv` | Uma linha por norma: `norma_id` canônico (`lei:11343:2006`, `decreto-lei:2848:1940`), `tipo`, `numero`, `ano`, `nomes` (apelidos separados por `;`, ex.: "Lei de Drogas"), `siglas` (ex.: "CP"), `situacao` (`vigente` ou `revogada`), `sucedida_por` (`norma_id`), `origem` (`senado`, `minerado`, `senado+minerado` ou `curado`), `evidencia` (nº de questões e ids de exemplo ou id do Senado), `atualizado_em` | `make normas` (fusão do catálogo do Senado com mineração de `data/raw/`); Rafael, se quiser (linhas `curado`) |
| `desafio_vde/statutes.py` | Gramática genérica (tipo + número + ano, `art. N do X`, súmula), `parse_citations`, `load_registry` com validação, `resolve` (segue `sucedida_por`), `link_to_topics`, `canonical_tokens` | Código, sem conteúdo de lei |
| `scripts/update_normas.py` + `make normas` | Atualização incremental do registro (mesclando o instantâneo do Senado + mineração das questões, preservando `curado`) e relatório de diferenças | Código |
| `reports/normas-diff.md` | Normas novas, apelidos novos, citações sem norma no registro, normas sem tema ligado | `make normas` |

`references/` é versionado (o `.gitignore` ignora o conteúdo de `data/external/` e `data/interim/`), e é a pasta do CCDS para dicionários de dados.

**Como cada peça funciona:**

- **Gramática (`parse_citations`):** padrões genéricos de citação, não de leis específicas: "Lei nº 11.340/2006", "Lei 11340", "L. 11.340/06", "Decreto-Lei 2.848/40", "LC 64/90", "art. 121 do CP", "Súmula 231 do STJ". Cada citação vira `NormRef(norma_id, artigo)`. Siglas e nomes ("CP", "Lei Maria da Penha") são resolvidos pelo registro, não pelo código.
- **Importação oficial (Senado Federal):** consulta pública e sem autenticação à API de Dados Abertos do Senado Federal (`legis.senado.leg.br/dadosabertos/legislacao/lista` e `/{id}`), trazendo `apelido` (que já inclui nomes populares e siglas oficiais como `CP`, `CPP`, `ECA`, `CTB`), `situacao` (`vigente`/`revogada`) e revogação total (`Declaração de Revogação Permanente da Norma no Todo` → `sucedida_por`). O resultado é salvo como instantâneo versionado em `references/normas/senado_apelidos.csv` (com metadados e hash em `senado_proveniencia.json`) para reprodutibilidade offline.
- **Mineração (`make normas`):** percorre as questões e propõe normas e apelidos adicionais com evidência: número de lei ao lado de um nome entre parênteses ou em aposto ("Lei nº 11.340/2006 (Lei Maria da Penha)", "Lei de Drogas (Lei 11.343/06)"), complementando o catálogo do Senado e registrando a evidência no corpus.
- **Fusão incremental:** a atualização acrescenta normas e apelidos novos e atualiza a evidência, mas **nunca sobrescreve uma linha `curado`**. Rodar duas vezes seguidas não muda nada (idempotência conferida por `assert`). O relatório de diferenças mostra o que mudou para Rafael revisar antes do commit.
- **Validação (`load_registry`):** `norma_id` único; nenhum apelido ou sigla apontando para duas normas; cadeia de `sucedida_por` sem ciclo e terminando numa norma `vigente`; ano plausível. Registro inválido para a execução com a linha culpada.
- **Sucessão (`resolve`):** questões antigas que citam uma lei revogada (ex.: a antiga Lei de Drogas, sucedida pela Lei 11.343/2006) contam para os temas da sucessora.
- **Ligação (`link_to_topics`):** um nome, apelido ou sigla da norma que aparece (normalizado) no título, caminho ou descrição de um tema ativo liga a norma a esse tema. Método fixado a priori; sai como tabela (`norma_id`, `tema_id`, `metodo`, `evidencia`) para auditoria. Norma sem tema ligado é mantida no registro: pode ser de outra disciplina, e só não gera atributo.

**Fluxos de atualização:**

| Evento | O que fazer | Código muda? |
| --- | --- | --- |
| Lei nova, revogada ou sucedida | Editar a linha no registro (`situacao`, `sucedida_por`) ou rodar `make normas` quando ela aparecer nas questões | Não |
| Lote novo de questões, inclusive de outras disciplinas | `make normas`, revisar `reports/normas-diff.md`, commit | Não |
| Tema novo ou renomeado em `temas.csv` | Nada: a ligação é recalculada a cada execução | Não |
| Forma de citação nova (ex.: "MP nº") | Uma linha na gramática, com `assert` de um exemplo | Sim |

### Etapa 1 — `E19`, gramática, registro e ligação (sem rótulos)

Construir os quatro artefatos acima no notebook. Medidas, todas sem rótulos: normas e apelidos minerados, fração das 659 questões com pelo menos uma citação resolvida (por coorte), tabela de ligação norma → tema (quantos temas por norma), citações sem norma, idempotência da atualização e validação do registro. Não há desfecho primário: a etapa é infraestrutura para as etapas 2 e 4.

### Etapa 2 — `E20`, atributo de normas no reordenador

Condicionada ao portão da [etapa 0 da Spec 004](004-calibracao-e-decisao.md#etapa-0--diagnóstico-sem-componente-novo-pode-rodar-antes-da-spec-003) (teto de ordenação acima do ganho mínimo detectável) e à ordem de Rafael.

Um atributo por par (questão, candidato): `norma_no_candidato` = maior valor de `1 / nº de temas ligados à norma` entre as normas citadas na questão cuja ligação cai no candidato ou na sua subárvore; `0` sem citação ligada. O peso `1/n` foi fixado a priori, com a mesma lógica do IDF: "CP", ligado a muitos temas, quase não pesa; uma lei ligada a um tema só pesa 1. É atributo, nunca regra de decisão. Desfecho primário: 1º colocado contra o campeão vigente (requisito 3 da Spec 004).

### Etapa 3 — `E21`, visão "foco" como atributo

Mesmo portão da etapa 2. Escore BM25 `word` sobre enunciado + comando (sem alternativas), z-score por questão, como atributo a mais do reordenador. Nunca como entrada do RRF: o `E6` mostrou que tirar as alternativas da recuperação derruba o 1º colocado para `32–43/92`. Desfecho primário: 1º colocado.

### Etapa 4 — `E24`, descida controlada ao nível 2

Não depende do portão: é especificidade, não acerto.

- **Candidatos:** os subtemas ativos do tema de nível 1 escolhido em `publicar` e nas questões em `revisar` **não bloqueadas por guardrail** (decisão de Rafael em 16/12/2026: questões bloqueadas por conflito de disciplina, título duplicado, imagem ou disciplina fora da árvore permanecem no nível 1). Tema sem filhos fica no nível 1.
- **Pontuação entre irmãos:** LR L2 por pares só entre os filhos do tema escolhido (`C = 1,0` fixo a priori, como o `E12`), com **alvo estrito**: positivo é o filho que é o central ou um extra. Atributos: z-scores entre irmãos de BM25 `word`, BM25 `char_wb` e TF-IDF sobre o caminho do próprio subtema (sem a subárvore), mais `norma_no_candidato` se o `E20` tiver entrado. Treinam só as questões em que o tema escolhido está certo e o central ou extra é um filho dele (contagem na etapa 0 da Spec 004).
- **Confiança:** P(filho certo | tema certo) por Platt duplamente aninhado, como no `E16`. A `confianca` publicada ao descer é `p_tema × p_filho`, onde `p_tema` vem do campeão vigente (`e17-dup-title`, probabilidade bruta do `E12`, já que `E16` não entrou), a chance de o tema publicado estar certo pela regra da árvore. Quando o central é o próprio tema de nível 1, qualquer filho conta como certo, e o rótulo do Platt reflete isso.
- **Decisão:** desce se `p_filho ≥ τ₂`, com τ₂ o menor limiar de precisão pontual OOF ≥ 95% entre as descidas (mesmo alvo do τ); senão publica no nível 1.
- **Regra de entrada (não é teste de superioridade e não gasta α):** a descida entra se, no LOO aninhado, **não acrescentar nenhum erro** entre as publicadas e descer pelo menos uma. Tabela: fração das publicadas que desce, com Wilson; erros acrescentados; fração que desce nas 559, por coorte.

### Etapa 5 — tabelas do `previsao.txt`

Se o classificador de produção mudar, refazer as tabelas da [etapa 4 da Spec 004](004-calibracao-e-decisao.md#etapa-4--tabelas-para-o-previsaotxt), acrescentando a fração publicada no nível 2.

## Tarefas

Uma etapa por vez. Spec aprovada por Rafael em 16/12/2026; ele indica se passa de uma etapa para a próxima.

- [x] Etapa 1: `E19`, importação do catálogo oficial do Senado Federal em `references/normas/`, gramática, registro em `references/normas/normas.csv`, `make normas` com fusão incremental e relatório de diferenças, ligação aos temas; medidas sem rótulos.
  - Promovida para `desafio_vde/statutes.py`, `scripts/update_normas.py`, `references/normas/` e alvo `make normas`.
- [x] Etapa 2: `E20`, atributo `norma_no_candidato` (portão aberto por Rafael em 16/12/2026) — **`inconclusivo`** (`58/92` vs `58/92`, `p = 1,0000`).
- [x] Etapa 3: `E21`, visão "foco" como atributo (portão aberto por Rafael em 16/12/2026) — **`inconclusivo`** (`59/92` vs `58/92`, `p = 1,0000`).
- [x] Etapa 4: `E24`, descida controlada ao nível 2 com alvo estrito entre irmãos — **`não entrou`** (`0/23` descidas nas publicadas LOO aninhado, `τ₂ = inf`).
- [x] Etapa 5: verificação de produção e `publicacao.csv` (campeão `e17-dup-title` mantido sem alteração; tabelas do `previsao.txt` da Spec 004 Etapa 4 seguem válidas com `0%` no nível 2).
- [x] Ao fim: promovido `desafio_vde/statutes.py`, `scripts/update_normas.py`, `references/normas/` e alvo `make normas`; hash de `publicacao.csv` conferido (`22cefd814389cd23742b75952b10371581a02b87029b9c68bacef6fb51ca0402`, inalterado); "State of the code" no `AGENTS.md` e seção `Resultados` atualizados.

## Critérios de conclusão

- O registro valida, a atualização é idempotente, o relatório de diferenças existe e nenhuma lei ou `tema_id` está no código.
- Cada fluxo da tabela de atualização foi exercitado no notebook com um exemplo (lei nova, revogação com sucessora, lote novo de questões, tema renomeado), com `assert` do resultado esperado.
- `E20` e `E21` têm o desfecho primário, o p-valor contra `0,05/7 ≈ 0,0071` e o rótulo "entrou", "inconclusivo" ou "descartado".
- `E24` tem a tabela de especificidade e erros acrescentados e a decisão de Rafael.
- `make publicacao` regenera o `publicacao.csv` sem modelo de linguagem, com hash antes e depois de cada troca.
- `AGENTS.md` atualizado e as escolhas de Rafael registradas na seção `Resultados` desta spec.

## Perguntas em aberto

As três perguntas foram decididas por Rafael em 16/12/2026 (junto com a abertura do portão das etapas 2–3):

1. ~~**Onde fica o registro:** `references/normas/` ou outro lugar?~~ **`references/normas/`** (sugestão do Claude), versionado no Git e padrão CCDS para dicionários.
2. ~~**Fontes externas:** começar só com mineração ou importar já uma fonte oficial externa de leis?~~ **Importar já uma fonte oficial externa de leis** (decisão de Rafael). Adotada a API pública de Dados Abertos do Senado Federal (`legis.senado.leg.br/dadosabertos/legislacao/`, proposta técnica do Antigravity / Gemini), versionada como instantâneo em `references/normas/` para regeneração offline.
3. ~~**Descida em `revisar`:** descer também nas sugestões de `revisar`?~~ **Sim, em `revisar` não bloqueadas por guardrail** quando `p_filho ≥ τ₂` (refinamento proposto pelo Antigravity / Gemini sobre a sugestão do Claude); questões bloqueadas por guardrail permanecem no nível 1.

Nenhuma pergunta nova.

## Resultados

### Decisões de Rafael na aprovação (16/12/2026)

- **16/12/2026:** aprovou a Spec 005 e autorizou iniciar pela Etapa 1 (`E19`).
- **16/12/2026:** definiu `references/normas/` como local do registro versionado (sugestão do Claude).
- **16/12/2026:** decidiu importar já uma fonte oficial externa de leis para compor o registro junto à mineração.
- **16/12/2026:** definiu que a descida ao nível 2 (`E24`) aplica-se a `publicar` e às questões em `revisar` não bloqueadas por guardrail (quando `p_filho ≥ τ₂`), mantendo no nível 1 as bloqueadas por guardrail (proposta do Antigravity / Gemini).
- **16/12/2026:** abriu o portão das Etapas 2 e 3 (`E20` e `E21`), com base no teto de `31` acertos no pool medido na Etapa 0 da Spec 004.
- **16/12/2026:** autorizou execução autônoma das Specs 004, 005 e 006 até a conclusão seguindo as recomendações técnicas e regras de entrada definidas em cada spec, salvando as saídas dos notebooks.

### Resultados medidos (16–17/12/2026)

| Etapa | Experimento | Medida primária / critério | Teste / regra (`α = 0,05/7 ≈ 0,0071`) | Decisão |
| --- | --- | --- | --- | --- |
| Etapa 1 | `E19` (registro de normas + ligação dinâmica) | `656` normas (`611` Senado, `23` Senado+minerado, `6` minerado, `16` curadas), `705` apelidos, `75` siglas; `36` normas ligadas a `61` temas ativos (`76` ligações); `269/659` (`40,8%`) questões com citação e `261/659` (`39,6%`) com norma ligada a tema (`134/359 = 37,3%` banco vs. `127/300 = 42,3%` recentes); `0` citações sem norma; idempotência e 4 fluxos operacionais conferidos por `assert` | Infraestrutura sem rótulos | **Promovido** (`desafio_vde/statutes.py`, `scripts/update_normas.py`, `references/normas/`, `make normas`, `reports/normas-diff.md`) |
| Etapa 2 | `E20` (`norma_no_candidato` no reordenador) | Top-1 LOO `58/92` vs. `58/92` (`e17-dup-title`): `0` ganhas, `0` perdidas; Top-5 `86/92` vs. `86/92`; log-loss OOF `0,5889` vs. `0,5786` (`p_wilcoxon = 0,5520`); LOO aninhado 95%: `23/24` (`95,8%`) vs. `22/23` (`95,7%`); coef. `+0,2106` | Sinal exato `p = 1,0000 ≥ 0,0071` | **`inconclusivo`** (não entrou) |
| Etapa 3 | `E21` (`z_bm25_focus`, enunciado + comando sem alternativas) | Top-1 LOO `59/92` vs. `58/92`: `1` ganha, `0` perdidas; Top-5 `87/92` vs. `86/92`; log-loss OOF `0,5692` vs. `0,5786` (`p_wilcoxon = 0,4291`); LOO aninhado 95%: `24/25` (`96,0%`) vs. `22/23` (`95,7%`); coef. `+0,2196`; KS coorte `p = 0,8368` | Sinal exato `p = 1,0000 ≥ 0,0071` | **`inconclusivo`** (não entrou) |
| Etapa 4 | `E24` (descida controlada ao nível 2, alvo estrito + Platt aninhado) | LOO aninhado nas publicadas: `0/23` (`0,0%`, Wilson `[0,0%, 14,3%]`) descem, `0` erros acrescentados; em `revisar` não bloqueadas: `1/68` desce (`1` erro acrescentado); bloqueadas: `0/9`. Nos 100 rótulos: `τ₂ = inf` (Platt coef. `-0,2391`, intercepto `2,1988`), `0/92` descidas nas 559 publicadas (`0/40` banco, `0/52` recentes) | Regra de entrada (sem gasto de α): requer `0` erros acrescentados **e** `≥ 1` descida nas publicadas | **Não entrou** (diagnóstico: ranqueador entre irmãos acerta `49/55 = 89,1%` no geral e `29/35 = 82,9%` no alvo estrito, mas o z-score intra-pai cresce com `√(n_filhos)`, `r(n_filhos, p_raw) = 0,771`, fazendo ramos grandes e mais difíceis terem `p_raw` maior que ramos pequenos) |
| Etapa 5 | Produção e `publicacao.csv` | `DEFAULT_MODEL = e17-dup-title` mantido; `92/559` (`16,5%`) publicadas, `0/559` (`0,0%`) no nível 2; `classify_with` em `2,05s` (cache quente); `publicacao.csv` SHA-256 `22cefd814389cd23742b75952b10371581a02b87029b9c68bacef6fb51ca0402` (inalterado em relação ao fim da Spec 004) | Sem troca de campeão | Tabelas do `previsao.txt` da Spec 004 Etapa 4 mantidas vigentes; segue para Spec 006 |
