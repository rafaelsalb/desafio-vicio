# Spec 005: normas citadas, ordenação e descida ao nível 2

| Campo | Valor |
| --- | --- |
| Status | Proposta |
| Criada em | 16/12/2026 |
| Origem | Parte da v2 da Spec 004, escrita pelo Claude (Claude Code) a partir do conselho de ciência de dados convocado por Rafael e separada por decisão dele em 16/12/2026 ([registro](../sugestoes-aceitas.md)). O registro de normas em arquivo de dados é sugestão do Claude, aceita por Rafael com a exigência de ser fácil de atualizar quando a lei muda ou chegam questões de outros temas; a descida ao nível 2 vem da decisão de Rafael de que a especificidade importa. O conteúdo continua proposta |
| Notebook | [`notebooks/1.4-ra-spec005-ordenacao-especificidade.ipynb`](../../notebooks/1.4-ra-spec005-ordenacao-especificidade.ipynb) (criado quando Rafael mandar começar) |
| Depende de | [Spec 004](004-calibracao-e-decisao.md) (etapa 0 para o portão das etapas 2–3; `E16` para a calibração da descida) e etapas 2–3 da [Spec 003](003-estrutura-multimodelos.md) |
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
- Importar listas de leis de fontes externas (pergunta em aberto 2).
- Representação dos temas (descrições, perfis minerados): [Spec 006](006-representacao-dos-temas.md).
- O que a [Spec 004](004-calibracao-e-decisao.md#fora-do-escopo) já deixa de fora (LLM, embeddings, `extras_ids`, `E13`, gerar o `previsao.txt` por código).

## Requisitos

1. **Protocolo comum:** os requisitos 1 a 11 da [Spec 004](004-calibracao-e-decisao.md#requisitos) valem aqui, inclusive a divisão de α (`E20` e `E21` são 2 das 5 comparações primárias, `p < 0,01` cada).
2. **Nenhuma lei no código.** `desafio_vde/statutes.py` contém só a gramática genérica das citações e a lógica de carga, validação e ligação. Nomes, números, siglas e situação das normas ficam no arquivo de dados.
3. **Nenhum `tema_id` no registro.** A ligação norma → tema é calculada a cada execução a partir de `temas.csv`, para que temas novos ou renomeados não exijam editar o registro.
4. **Atualização sem mexer em código.** Lei nova, revogação, sucessão e questões novas (inclusive de outras disciplinas) se resolvem editando uma linha do registro ou rodando `make normas`. A única mudança de código prevista é uma forma de citação nova na gramática, conferida por `assert`.
5. **Sem rótulos na construção do registro e da ligação.** O registro sai do texto das questões; a ligação sai do texto dos temas. Os rótulos só entram na avaliação.
6. **Regeneração.** `make publicacao` lê o registro versionado em `references/normas/` (gerado de `data/raw/` por `make normas`) e continua sem modelo de linguagem.

## Plano

### Registro de normas (etapa 1)

**Arquivos:**

| Caminho | Conteúdo | Quem escreve |
| --- | --- | --- |
| `references/normas/normas.csv` | Uma linha por norma: `norma_id` canônico (`lei:11343:2006`, `decreto-lei:2848:1940`), `tipo`, `numero`, `ano`, `nomes` (apelidos separados por `;`, ex.: "Lei de Drogas"), `siglas` (ex.: "CP"), `situacao` (`vigente` ou `revogada`), `sucedida_por` (`norma_id`), `origem` (`minerado` ou `curado`), `evidencia` (nº de questões e ids de exemplo), `atualizado_em` | `make normas` (linhas `minerado`); Rafael, se quiser (linhas `curado`) |
| `desafio_vde/statutes.py` | Gramática genérica (tipo + número + ano, `art. N do X`, súmula), `parse_citations`, `load_registry` com validação, `resolve` (segue `sucedida_por`), `link_to_topics`, `canonical_tokens` | Código, sem conteúdo de lei |
| `scripts/update_normas.py` + `make normas` | Atualização incremental do registro e relatório de diferenças | Código |
| `reports/normas-diff.md` | Normas novas, apelidos novos, citações sem norma no registro, normas sem tema ligado | `make normas` |

`references/` é versionado (o `.gitignore` ignora o conteúdo de `data/external/` e `data/interim/`), e é a pasta do CCDS para dicionários de dados.

**Como cada peça funciona:**

- **Gramática (`parse_citations`):** padrões genéricos de citação, não de leis específicas: "Lei nº 11.340/2006", "Lei 11340", "L. 11.340/06", "Decreto-Lei 2.848/40", "LC 64/90", "art. 121 do CP", "Súmula 231 do STJ". Cada citação vira `NormRef(norma_id, artigo)`. Siglas e nomes ("CP", "Lei Maria da Penha") são resolvidos pelo registro, não pelo código.
- **Mineração (`make normas`):** percorre as questões e propõe normas e apelidos com evidência: número de lei ao lado de um nome entre parênteses ou em aposto ("Lei nº 11.340/2006 (Lei Maria da Penha)", "Lei de Drogas (Lei 11.343/06)"). Cada proposta traz o número de questões e ids de exemplo.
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

- **Candidatos:** os subtemas ativos do tema de nível 1 escolhido (publicado ou sugerido em `revisar`). Tema sem filhos fica no nível 1.
- **Pontuação entre irmãos:** LR L2 por pares só entre os filhos do tema escolhido (`C = 1,0` fixo a priori, como o `E12`), com **alvo estrito**: positivo é o filho que é o central ou um extra. Atributos: z-scores entre irmãos de BM25 `word`, BM25 `char_wb` e TF-IDF sobre o caminho do próprio subtema (sem a subárvore), mais `norma_no_candidato` se o `E20` tiver entrado. Treinam só as questões em que o tema escolhido está certo e o central ou extra é um filho dele (contagem na etapa 0 da Spec 004).
- **Confiança:** P(filho certo | tema certo) por Platt duplamente aninhado, como no `E16`. A `confianca` publicada ao descer é `p_tema × p_filho`, a chance de o tema publicado estar certo pela regra da árvore. Quando o central é o próprio tema de nível 1, qualquer filho conta como certo, e o rótulo do Platt reflete isso.
- **Decisão:** desce se `p_filho ≥ τ₂`, com τ₂ o menor limiar de precisão pontual OOF ≥ 95% entre as descidas (mesmo alvo do τ); senão publica no nível 1.
- **Regra de entrada (não é teste de superioridade e não gasta α):** a descida entra se, no LOO aninhado, **não acrescentar nenhum erro** entre as publicadas e descer pelo menos uma. Tabela: fração das publicadas que desce, com Wilson; erros acrescentados; fração que desce nas 559, por coorte.

### Etapa 5 — tabelas do `previsao.txt`

Se o classificador de produção mudar, refazer as tabelas da [etapa 4 da Spec 004](004-calibracao-e-decisao.md#etapa-4--tabelas-para-o-previsaotxt), acrescentando a fração publicada no nível 2.

## Tarefas

Uma etapa por vez. A spec é uma proposta: Rafael decide se a aprova e indica quando começar.

- [ ] Etapa 1: `E19`, gramática, registro em `references/normas/normas.csv`, `make normas` com fusão incremental e relatório de diferenças, ligação aos temas; medidas sem rótulos.
- [ ] Etapa 2: `E20`, atributo `norma_no_candidato` (se o portão da etapa 0 da Spec 004 abrir).
- [ ] Etapa 3: `E21`, visão "foco" como atributo (mesmo portão).
- [ ] Etapa 4: `E24`, descida controlada ao nível 2 com alvo estrito entre irmãos.
- [ ] Etapa 5: tabelas do `previsao.txt`, se o classificador de produção mudar.
- [ ] Ao fim: promover o aprovado para `desafio_vde/` (`statutes.py`, `scripts/update_normas.py`, alvo `make normas`), hash do `publicacao.csv` em cada troca, "State of the code" no `AGENTS.md` e escolhas de Rafael em [`decisoes.md`](../decisoes.md).

## Critérios de conclusão

- O registro valida, a atualização é idempotente, o relatório de diferenças existe e nenhuma lei ou `tema_id` está no código.
- Cada fluxo da tabela de atualização foi exercitado no notebook com um exemplo (lei nova, revogação com sucessora, lote novo de questões, tema renomeado), com `assert` do resultado esperado.
- `E20` e `E21` têm o desfecho primário, o p-valor contra `0,01` e o rótulo "entrou", "inconclusivo" ou "descartado" (ou o registro de que o portão não abriu).
- `E24` tem a tabela de especificidade e erros acrescentados e a decisão de Rafael.
- `make publicacao` regenera o `publicacao.csv` sem modelo de linguagem, com hash antes e depois de cada troca.
- `AGENTS.md`, [`decisoes.md`](../decisoes.md) e [`sugestoes-aceitas.md`](../sugestoes-aceitas.md) atualizados.

## Perguntas em aberto

Decisões de Rafael; as sugestões são do Claude.

1. **Onde fica o registro:** `references/normas/` (sugestão do Claude: versionado e é a pasta do CCDS para dicionários) ou outro lugar?
2. **Fontes externas:** além da mineração das questões, importar uma lista oficial de leis (nomes e números) para preencher o registro? Exige baixar um arquivo de fora, com autorização de Rafael. Sugestão do Claude: começar só com a mineração e decidir depois da etapa 1, vendo quantas citações ficaram sem norma.
3. **Descida em `revisar`:** a sugestão de tema das questões em `revisar` também desce ao nível 2 quando `p_filho ≥ τ₂`? Sugestão do Claude: sim, porque o revisor ganha um ponto de partida mais específico sem afetar a precisão das publicadas.

## Resultados

A preencher conforme as etapas forem executadas e aprovadas por Rafael.
