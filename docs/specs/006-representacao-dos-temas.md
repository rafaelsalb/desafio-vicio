# Spec 006: representação dos temas (descrições e perfis minerados)

| Campo | Valor |
| --- | --- |
| Status | Proposta |
| Criada em | 16/12/2026 |
| Origem | Parte da v2 da Spec 004, escrita pelo Claude (Claude Code) a partir do conselho de ciência de dados convocado por Rafael e separada por decisão dele em 16/12/2026 ([registro](../sugestoes-aceitas.md)). A mineração de perfis vem da v1 do GLM (OpenCode); as salvaguardas vêm do especialista de RI do conselho. O conteúdo continua proposta |
| Notebook | [`notebooks/1.5-ra-spec006-representacao-temas.ipynb`](../../notebooks/1.5-ra-spec006-representacao-temas.ipynb) (criado quando Rafael mandar começar) |
| Depende de | Portão da etapa 0 da [Spec 004](004-calibracao-e-decisao.md) e etapas 2–3 da [Spec 003](003-estrutura-multimodelos.md). Roda depois da [Spec 005](005-ordenacao-e-especificidade.md), contra o campeão que sair dela |
| Relacionada a | Item "Avaliar se vale escrever descrições para os temas" e `L6` (pulado) em [`decisoes.md`](../decisoes.md); `E9` (pulado) na [Spec 001](001-modelos-simples.md) |

## Contexto

O funil, os fatos medidos e os limites estatísticos estão no [Contexto da Spec 004](004-calibracao-e-decisao.md#contexto). Os que importam aqui:

- **O texto de cada tema é quase só o caminho.** Das 371 descrições ativas, `331` seguem o modelo automático ("Subtema de … N questões no source. Path: …"), `20` têm texto próprio e `20` estão vazias (todas de nível 1). Hoje o `E4` indexa o tema pelo caminho e pelos títulos dos filhos, e nenhuma descrição entra.
- **A recuperação já é alta.** O pool top-15 tem o tema certo em `89/92`. Esta spec só ganha se os perfis melhorarem os escores que o reordenador usa como atributos, não só o pool. Por isso fica por último e depende do portão da etapa 0 da Spec 004.
- **A mineração de perfis é o `E9`** da Spec 001, pulado por Rafael em 16/12/2026 pelo risco de deriva: com ~37–42% de erro no 1º colocado, sementes erradas levam termos ao tema errado, que passa a ganhar mais (efeito ímã).

## Objetivo

Testar duas mudanças no texto dos temas contra o campeão vigente, com a regra de entrada da Spec 004: indexar as 20 descrições com texto próprio (sem o texto de modelo) e acrescentar termos minerados das questões sem rótulo, com salvaguardas contra o efeito ímã.

## Fora do escopo

- Escrever descrições à mão para os temas (o `L6` continua pulado).
- Enriquecer temas por LLM ou embeddings (decisão de Rafael de 15/12/2026).
- Normas citadas e ordenação: [Spec 005](005-ordenacao-e-especificidade.md).
- O que a [Spec 004](004-calibracao-e-decisao.md#fora-do-escopo) já deixa de fora.

## Requisitos

1. **Protocolo comum:** os requisitos 1 a 11 da [Spec 004](004-calibracao-e-decisao.md#requisitos) valem aqui, inclusive a divisão de α (`E22` e `E23` são 2 das 5 comparações primárias, `p < 0,01` cada).
2. **Sem rótulos na construção dos perfis.** A regex do texto de modelo sai da própria coluna `descricao`; as sementes da mineração saem dos escores do `E8`, sem rótulos. A mineração usa o texto das 659 questões, como o IDF do corpus conjunto já aprovado, e vale igual na regeneração.
3. **Termos minerados num campo separado,** com peso próprio, sem alterar o comprimento de documento do BM25 do caminho.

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

### Etapa 3 — tabelas do `previsao.txt`

Se o classificador de produção mudar, refazer as tabelas da [etapa 4 da Spec 004](004-calibracao-e-decisao.md#etapa-4--tabelas-para-o-previsaotxt).

## Tarefas

Uma etapa por vez. A spec é uma proposta: Rafael decide se a aprova e indica quando começar.

- [ ] Etapa 1: `E22`, descrições sem o texto de modelo indexadas em `E4`.
- [ ] Etapa 2: `E23`, perfis minerados com sementes por margem, teto por tema, campo separado, conferência de concentração e sensibilidade.
- [ ] Etapa 3: tabelas do `previsao.txt`, se o classificador de produção mudar.
- [ ] Ao fim: promover o aprovado para `desafio_vde/`, hash do `publicacao.csv` em cada troca, "State of the code" no `AGENTS.md` e escolhas de Rafael em [`decisoes.md`](../decisoes.md).

## Critérios de conclusão

- `E22` e `E23` têm o desfecho primário, o p-valor contra `0,01` e o rótulo "entrou", "inconclusivo" ou "descartado" (ou o registro de que o portão não abriu).
- `E23` tem a conferência de concentração e a sensibilidade registradas.
- `make publicacao` regenera o `publicacao.csv` sem modelo de linguagem, com hash antes e depois de cada troca.
- `AGENTS.md`, [`decisoes.md`](../decisoes.md) e [`sugestoes-aceitas.md`](../sugestoes-aceitas.md) atualizados.

## Perguntas em aberto

Decisões de Rafael; as sugestões são do Claude.

1. **Valores a priori das salvaguardas do `E23`:** sugestão do Claude: semente só acima do p75 das margens do `E8` nas 659 (cerca de 165 sementes para 371 temas) e `m = 5` sementes por tema, para que nenhum tema concentre mais de ~3% das sementes. Os dois valores seriam conferidos sem rótulos antes da medida (quantos temas recebem semente).

## Resultados

A preencher conforme as etapas forem executadas e aprovadas por Rafael.
