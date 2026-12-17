# Spec 006: representação dos temas (descrições, perfis e embeddings)

| Campo | Valor |
| --- | --- |
| Status | Proposta |
| Criada em | 16/12/2026 |
| Origem | Parte da v2 da Spec 004, escrita pelo Claude (Claude Code) a partir do conselho de ciência de dados convocado por Rafael e separada por decisão dele em 16/12/2026 ([registro](../sugestoes-aceitas.md)). A mineração de perfis vem da v1 do GLM (OpenCode); as salvaguardas vêm do especialista de RI do conselho. **v3 (16/12/2026):** etapas densas (`E25`, `E26`) acrescentadas a pedido de Rafael, que liberou embeddings no mesmo dia e pediu a alteração ao GLM (OpenCode); as escolhas de design dele sobre a proposta do agente: gêmeos `E23`/`E26`, `multilingual-e5-small` fixado a priori, matrizes versionadas, duas primárias novas. O conteúdo continua proposta |
| Notebook | [`notebooks/1.5-ra-spec006-representacao-temas.ipynb`](../../notebooks/1.5-ra-spec006-representacao-temas.ipynb) (criado quando Rafael mandar começar) |
| Depende de | Portão da etapa 0 da [Spec 004](004-calibracao-e-decisao.md) e etapas 2–3 da [Spec 003](003-estrutura-multimodelos.md). Roda depois da [Spec 005](005-ordenacao-e-especificidade.md), contra o campeão que sair dela |
| Relacionada a | Item "Avaliar se vale escrever descrições para os temas" e `L6` (pulado) em [`decisoes.md`](../decisoes.md); `E9` (pulado) na [Spec 001](001-modelos-simples.md); seção 4 do [PDF do case](../../data/raw/case-ia-classificacao-de-topicos.pdf), que permite embeddings "documentados e versionados" e exige classificação sem chamar modelo |

## Contexto

O funil, os fatos medidos e os limites estatísticos estão no [Contexto da Spec 004](004-calibracao-e-decisao.md#contexto). Os que importam aqui:

- **O texto de cada tema é quase só o caminho.** Das 371 descrições ativas, `331` seguem o modelo automático ("Subtema de … N questões no source. Path: …"), `20` têm texto próprio e `20` estão vazias (todas de nível 1). Hoje o `E4` indexa o tema pelo caminho e pelos títulos dos filhos, e nenhuma descrição entra.
- **A recuperação já é alta.** O pool top-15 tem o tema certo em `89/92`. Esta spec só ganha se os perfis melhorarem os escores que o reordenador usa como atributos, não só o pool. Por isso fica por último e depende do portão da etapa 0 da Spec 004.
- **A mineração de perfis é o `E9`** da Spec 001, pulado por Rafael em 16/12/2026 pelo risco de deriva: com ~37–42% de erro no 1º colocado, sementes erradas levam termos ao tema errado, que passa a ganhar mais (efeito ímã).
- **Embeddings são permitidos pelo case (v3).** A seção 4 do [PDF](../../data/raw/case-ia-classificacao-de-topicos.pdf) lista embeddings entre os ingredientes que o sistema pode combinar, permite gerá-los "antes da decisão e sempre documentado e versionado" e proíbe chamar modelo de linguagem na hora de classificar. Rafael liberou embeddings em 16/12/2026 (revogando a restrição de 15/12); as matrizes versionadas do requisito 5 mantêm o `make publicacao` sem nenhuma chamada de modelo, o que resolve, para qualquer leitura, a dúvida registrada em `decisoes.md` sobre embeddings contarem como "modelo de linguagem". O risco de deriva que pulou o `E9` vale igual para o centróide denso do `E26`; por isso ele herda as mesmas sementes e o mesmo teto do `E23` (requisito 4).

## Objetivo

Testar quatro mudanças na representação dos temas contra o campeão vigente, com a regra de entrada da Spec 004: indexar as 20 descrições com texto próprio (sem o texto de modelo); acrescentar termos minerados das questões sem rótulo, com salvaguardas contra o efeito ímã; e, desde a v3, acrescentar dois atributos densos ao reordenador — a similaridade da questão com o texto do tema (`E25`) e com o centróide das sementes do tema (`E26`). Os atributos densos atacam o mesmo ponto que os perfis minerados: os escores que o reordenador usa como atributos, não o pool.

## Fora do escopo

- Escrever descrições à mão para os temas (o `L6` continua pulado).
- Enriquecer temas por LLM: a seção 4 do PDF permite, mas continua fora; pede spec própria. Cross-encoders e qualquer componente denso que escolha, gere ou valide tema: fora. Embeddings entram apenas como **atributo do reordenador** (`E25`, `E26`); a "porta de recall" densa continua fora (o pool já tem o tema certo em `89/92`).
- Normas citadas e ordenação: [Spec 005](005-ordenacao-e-especificidade.md).
- O que a [Spec 004](004-calibracao-e-decisao.md#fora-do-escopo) já deixa de fora.

## Requisitos

1. **Protocolo comum:** os requisitos 1 a 11 da [Spec 004](004-calibracao-e-decisao.md#requisitos) valem aqui, inclusive a divisão de α — desde a v3, `E22`, `E23`, `E25` e `E26` são 4 das **7** comparações primárias, `p < 0,05/7 ≈ 0,0071` cada — e a exceção de dependência do requisito 1 da Spec 004 (o pacote de embeddings serve só ao comando de build).
2. **Sem rótulos na construção dos perfis e dos atributos densos.** A regex do texto de modelo sai da própria coluna `descricao`; as sementes da mineração saem dos escores do `E8`, sem rótulos. A mineração usa o texto das 659 questões, como o IDF do corpus conjunto já aprovado, e vale igual na regeneração. O modelo de embeddings é fixado a priori por critérios declarados — multilíngue com desempenho documentado em português, ~118M parâmetros (viável em CPU), pesos fixados por versão e baixados uma vez, licença permissiva: `multilingual-e5-small` — nunca escolhido nem ajustado nos 92 rótulos; trocar de modelo fica fora do escopo.
3. **Termos minerados num campo separado,** com peso próprio, sem alterar o comprimento de documento do BM25 do caminho. Os centróides do `E26` não tocam em campo lexical nenhum: entram só como atributo do reordenador.
4. **Gêmeos `E23`/`E26`.** Os dois perfis usam as mesmas sementes e o mesmo teto por tema (percentil de margem e `m` da etapa 2), para que a comparação entre eles isole o mecanismo de representação (termos minerados vs. centróide denso); a comparação é descritiva e não conta no α.
5. **Matrizes de embeddings versionadas.** Um comando de build, no padrão do `make normas` da [Spec 005](005-ordenacao-e-especificidade.md), gera as matrizes (questões, textos dos temas, centróides) a partir de `data/raw/` com o modelo fixado e as escreve em `references/embeddings/` com versão e hash; `make publicacao` lê as matrizes e **não chama modelo nenhum**, mantendo a regra de regeneração (seção 4 do PDF) sob qualquer leitura. A dependência (`sentence-transformers`, modelo fixado por versão) entra no `pyproject.toml` só quando Rafael aprovar a etapa, e serve apenas ao build.
6. **Calibração junto com o atributo.** Se um atributo denso entrar no campeão, o Platt da etapa 1 da Spec 004 é reajustado fora da amostra como parte da adoção, para a probabilidade publicada continuar calibrada.

## Plano

### Etapa 1 — `E22`, descrições sem o texto de modelo

Remover o texto automático das 331 descrições por regex derivada da própria coluna (o padrão "Subtema de … N questões no source. Path: …"), conferir por `assert` que restam exatamente as 20 com texto próprio e indexá-las junto do caminho em `E4`. Desfecho primário: 1º colocado contra o campeão vigente.

### Etapa 2 — `E23`, perfis minerados com salvaguardas

- **Sementes:** uma questão vira semente do seu 1º colocado do `E8` só quando a margem desse 1º colocado fica acima de um percentil da distribuição de margens nas 659, fixado a priori sem rótulos.
- **Teto por tema:** no máximo `m` sementes por tema, com `m` fixado a priori.
- **Termos:** os de maior log-odds entre as sementes do tema e o resto do corpus, num campo separado (requisito 3).
- **Conferência sem rótulos:** concentração dos 1º colocados nas 659 antes e depois (quantos temas recebem mais de x% das questões) e número de temas que recebem pelo menos uma semente.
- **Sensibilidade:** o mesmo LOO com e sem a questão deixada de fora entre as sementes, para medir quanto ela reforça o próprio tema.

Desfecho primário: 1º colocado contra o campeão vigente.

### Etapa 3 — `E25`, similaridade densa com o texto do tema

- **Modelo:** `multilingual-e5-small` fixado a priori (requisito 2), com os prefixos `query:`/`passage:` documentados no notebook (questão = `query:`, tema = `passage:`).
- **Textos:** questões limpas pela Spec 002 (`question_text`); temas pelo caminho limpo, títulos e as descrições com texto próprio saídas da etapa 1.
- **Atributo:** para cada par do pool, cosseno entre o embedding da questão e o do texto do tema, como atributo novo do `E12`.
- **Desfecho primário:** 1º colocado contra o campeão vigente (`p < 0,05/7 ≈ 0,0071`).
- **Conferência sem rótulos:** distribuição dos cossenos por coorte (`Q0001–Q0359` vs. `Q0360–Q0659`, KS) e concordância com o pool lexical (requisito 7 da Spec 004).

### Etapa 4 — `E26`, perfis densos gêmeos do `E23`

- **Sementes e teto:** exatamente os da etapa 2 — mesma regra de percentil de margem e mesmo `m` por tema (requisito 4).
- **Perfil:** centróide (média dos embeddings) das questões-semente de cada tema.
- **Atributo:** cosseno entre o embedding da questão e o centróide do tema, como atributo do `E12`.
- **Desfecho primário:** 1º colocado contra o campeão vigente; comparação descritiva `E23` vs. `E26` (requisito 4).
- **Conferência sem rótulos:** análogo denso das conferências da etapa 2 — dispersão dos cossenos das sementes de cada tema (concentração) e sensibilidade ao percentil das margens.

### Etapa 5 — tabelas do `previsao.txt`

Se o classificador de produção mudar, refazer as tabelas da [etapa 4 da Spec 004](004-calibracao-e-decisao.md#etapa-4--tabelas-para-o-previsaotxt), com o Platt reajustado fora da amostra (requisito 6) e o tempo medido do build das matrizes e do `make publicacao` (que lê as matrizes, sem chamar modelo).

## Tarefas

Uma etapa por vez. A spec é uma proposta: Rafael decide se a aprova e indica quando começar.

- [ ] Etapa 1: `E22`, descrições sem o texto de modelo indexadas em `E4`.
- [ ] Etapa 2: `E23`, perfis minerados com sementes por margem, teto por tema, campo separado, conferência de concentração e sensibilidade.
- [ ] Etapa 3: `E25`, similaridade densa questão × texto do tema como atributo do `E12`; conferência por coorte.
- [ ] Etapa 4: `E26`, centróides das mesmas sementes do `E23`; comparação descritiva `E23` vs. `E26`.
- [ ] Etapa 5: tabelas do `previsao.txt` (Platt reajustado, tempos de build e de `make publicacao`), se o classificador de produção mudar.
- [ ] Ao fim: promover o aprovado para `desafio_vde/` (incluindo o comando de build das matrizes, no padrão do `make normas`), hash do `publicacao.csv` em cada troca, "State of the code" no `AGENTS.md` e escolhas de Rafael na seção `Resultados` desta spec.

## Critérios de conclusão

- `E22`, `E23`, `E25` e `E26` têm o desfecho primário, o p-valor contra `0,05/7 ≈ 0,0071` e o rótulo "entrou", "inconclusivo" ou "descartado" (ou o registro de que o portão não abriu).
- `E23` e `E26` têm a conferência de concentração e a sensibilidade registradas, e a comparação `E23` vs. `E26` registrada como descritiva.
- As matrizes de `references/embeddings/` têm versão e hash registrados; o build as regenera a partir de `data/raw/` e o `make publicacao` as lê sem chamar modelo.
- `make publicacao` regenera o `publicacao.csv` sem modelo de linguagem, com hash antes e depois de cada troca.
- `AGENTS.md` atualizado e as escolhas de Rafael registradas na seção `Resultados` desta spec.

## Perguntas em aberto

Decisões de Rafael; as sugestões de `E22`–`E23` são do Claude, as das etapas densas (`E25`, `E26`) do GLM (OpenCode).

1. **Valores a priori das salvaguardas do `E23` (e do gêmeo `E26`):** sugestão do Claude: semente só acima do p75 das margens do `E8` nas 659 (cerca de 165 sementes para 371 temas) e `m = 5` sementes por tema, para que nenhum tema concentre mais de ~3% das sementes. Os dois valores seriam conferidos sem rótulos antes da medida (quantos temas recebem semente) e valem iguais para o `E26` (requisito 4).
2. **Ordem entre lexicais e densas:** as etapas seguem a numeração (lexicais primeiro). Se Rafael preferir medir o denso primeiro — um campeão melhor muda a régua das etapas lexicais —, ele indica ao aprovar a spec.

## Resultados

A preencher conforme as etapas forem executadas e aprovadas por Rafael.
