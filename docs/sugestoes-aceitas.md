# Sugestões de agentes aceitas

Este arquivo registra **apenas** sugestões feitas por agentes de IA que foram explicitamente aceitas/adotadas por Rafael Albuquerque neste projeto.

Regras de registro:
- Sugestões apresentadas por agentes e ainda não adotadas **não** devem constar como decisões tomadas.
- Sempre que um agente fizer uma sugestão e Rafael decidir segui-la, o agente deve registrá-la aqui com data, origem, o que foi aceito e o contexto/motivo.

## Registro

| Data | Agente | Sugestão aceita | Decisão / escopo adotado | Observações |
| --- | --- | --- | --- | --- |
| 2026-12-10 | Antigravity (Gemini) | **Opção A — Recuperação lexical / RI pura** (sem treino supervisionado nos 92 rótulos), explorando variações simples como BM25, fusão de visões lexicais, separação de campos da questão e expansão taxonômica dos temas. | Adotada como direção inicial para esgotar primeiro as soluções mais simples. | A sugestão anterior do Claude de usar recuperação seguida de reordenação (`docs/decisoes.md`) permanece **não adotada**. |
| 2026-12-10 | Claude (Claude Code) | **Plano de experimentos com modelos simples:** recuo para o tema pai e prior de popularidade; variações de recuperação lexical (BM25, tema indexado pela subárvore, pontuação por campo, stopwords do corpus, fusão de n-gramas, dicionário de leis e artigos); uso das questões sem rótulo (Rocchio, propagação de rótulos); modelos simples com os 92 rótulos; confiança pela margem e regra de `fora`. Ordem sugerida: recuo + prior, BM25 + subárvore, dicionário de leis. | Plano aceito como está, inclusive a ordem. Detalhado em [`docs/specs/001-modelos-simples.md`](specs/001-modelos-simples.md). A execução só começa quando Rafael indicar. | Desdobra a Opção A nos grupos 1 a 3. As opções que treinam com os rótulos ficam para depois, e o reordenador por pares continua **não adotado** como classificador. |
| 2026-12-10 | Claude (Claude Code) | **Forma de executar a Spec 001 no notebook**, a pedido de Rafael (a ideia de trabalhar primeiro em notebook e só depois passar o código ao pacote é dele): um único notebook por spec (`notebooks/1.0-ra-spec001-modelos-simples.ipynb`), com uma seção por etapa; uma etapa por vez; o agente confere que o notebook roda descartando a saída, sem ler os números antes de Rafael; depois da aprovação, o código vai para módulos como `evaluation.py`, `retrieval.py`, `hierarchy.py` e `statutes.py`. | Aceita ao mandar continuar a execução da Spec 001. Regra registrada no `AGENTS.md` ("Notebook first, package after approval") e nos requisitos 5 e 7 da spec. | Os nomes dos módulos são indicativos; cada um só é criado quando Rafael aprovar a etapa correspondente. |
