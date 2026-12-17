# Relatório do registro de normas (`normas-diff.md`)

Gerado por `make normas` a partir do instantâneo oficial do Senado Federal (`references/normas/senado_apelidos.csv`) e de `data/raw/` (sem rótulos).

## Resumo do registro
- Normas em `references/normas/normas.csv`: `656`
- Normas novas nesta execução: `0`
- Apelidos novos acrescentados a normas existentes: `0`
- Siglas novas acrescentadas a normas existentes: `0`
- Linhas `curado` preservadas intactas: `15`
- Normas ligadas a pelo menos 1 tema ativo: `36` (`76` ligações)
- Colisões de apelidos descartadas na ingestão do Senado: `32`
- Colisões de siglas descartadas na ingestão do Senado: `6`

## Cobertura nas 659 questões (sem rótulos)

| grupo | n_questoes | com_citacao | com_norma_no_registro | com_norma_ligada_a_tema | com_sumula | com_citacao_sem_norma |
| --- | --- | --- | --- | --- | --- | --- |
| Total (659) | 659 | 269/659 (40.8%) | 268/659 (40.7%) | 261/659 (39.6%) | 3/659 (0.5%) | 0/659 (0.0%) |
| Banco próprio (Q0001–Q0359) | 359 | 140/359 (39.0%) | 139/359 (38.7%) | 134/359 (37.3%) | 2/359 (0.6%) | 0/359 (0.0%) |
| Concursos recentes (Q0360–Q0659) | 300 | 129/300 (43.0%) | 129/300 (43.0%) | 127/300 (42.3%) | 1/300 (0.3%) | 0/300 (0.0%) |

## Citações sem norma resolvida no registro (excluindo súmulas)
- Nenhuma.

## Normas citadas nas questões sem tema ligado em `temas.csv`

| norma_id | n_questoes | origem | nomes | siglas |
| --- | --- | --- | --- | --- |
| lei:8069:1990 | 4 | curado | Estatuto da Criança e do Adolescente; Lei da Criança e do Adolescente | ECA |
| lei:12683:2012 | 2 | minerado |  |  |
| lei:13146:2015 | 1 | senado+minerado | Lei Brasileira de Inclusão; Lei Brasileira de Inclusão da Pessoa com Deficiência; Estatuto da Pessoa com Deficiência | LBI |
| lei:10216:2001 | 1 | senado+minerado | Lei da Reforma Psiquiátrica; Lei Paulo Delgado; Lei Antimanicomial |  |
| lei:12015:2009 | 1 | minerado |  |  |
| lei:9029:1995 | 1 | senado+minerado | Lei da Discriminação no Emprego |  |
| decreto:7046:2009 | 1 | minerado |  |  |
| lei:14597:2023 | 1 | senado+minerado | Lei Geral do Esporte |  |
| lei:11340:2016 | 1 | minerado |  |  |
| lei:9609:1998 | 1 | senado+minerado | Lei de Propriedade Intelectual de Programa de Computador; Lei do Software |  |
| lei-complementar:75:1993 | 1 | senado | Lei Orgânica do Ministério Público da União | MPU |
| decreto-lei:5452:1943 | 1 | senado | Consolidação das Leis do Trabalho | CLT |
| lei:12527:2011 | 1 | senado | Lei de Acesso à Informação | LAI |
| decreto-lei:201:1967 | 1 | minerado |  |  |
| lei-complementar:123:2006 | 1 | senado+minerado | Estatuto da Micro e Pequena Empresa; Estatuto Nacional da Microempresa e da Empresa de Pequeno Porte; Lei do Simples Nacional |  |
| lei-complementar:116:2003 | 1 | senado+minerado | Lei do Imposto sobre Serviços de Qualquer Natureza | ISS |
| lei:14133:2021 | 1 | senado+minerado | Lei de Licitações e Contratos |  |
| lei:4595:1964 | 1 | senado | Lei da Reforma Bancária; Lei do Sistema Financeiro Nacional | SFN |
| lei:15397:2026 | 1 | minerado |  |  |
| lei:15358:2026 | 1 | senado+minerado | Lei Raul Jungmann; Marco Legal do Combate ao Crime Organizado no Brasil; Lei Antifacção |  |

## Ligações `norma_id -> tema_id` (resumo por norma)

| norma_id | nomes | n_temas | n_nivel1 | n_nivel2 | metodos |
| --- | --- | --- | --- | --- | --- |
| decreto-lei:3689:1941 | Código de Processo Penal | 18 | 7 | 11 | exato_apelido, exato_sigla |
| constituicao:0:1988 | Constituição da República Federativa do Brasil; Constituição Federal | 8 | 2 | 6 | exato_apelido |
| lei:9099:1995 | Lei dos Juizados Especiais Cíveis e Criminais; Lei do Juizado Especial Criminal | 4 | 1 | 3 | nucleo_apelido, numero_no_tema |
| decreto-lei:2848:1940 | Código Penal; Código Penal Brasileiro | 3 | 1 | 2 | exato_apelido |
| lei:7210:1984 | Lei de Execução Penal | 3 | 3 | 0 | exato_apelido |
| lei:10741:2003 | Lei do Idoso; Estatuto da Pessoa Idosa | 2 | 2 | 0 | exato_apelido |
| lei:11340:2006 | Lei Maria da Penha | 2 | 2 | 0 | exato_apelido |
| lei:11343:2006 | Lei de Entorpecentes; Lei Antitóxicos | 2 | 2 | 0 | nucleo_apelido |
| lei:12850:2013 | Lei de Combate ao Crime Organizado; Lei de Organização Criminosa | 2 | 2 | 0 | nucleo_apelido |
| lei:13869:2019 | Lei do Abuso de Autoridade | 2 | 2 | 0 | nucleo_apelido |
| lei:9296:1996 | Lei da Escuta Telefônica; Lei de Interceptação Telefônica | 2 | 1 | 1 | nucleo_apelido |
| lei:9605:1998 | Lei da Natureza; Lei dos Crimes contra o Meio Ambiente | 2 | 2 | 0 | nucleo_apelido |
| lei:9613:1998 | Lei de Lavagem de Dinheiro | 2 | 2 | 0 | nucleo_apelido |
| lei:9677:1998 | Lei dos Crimes Contra a Saúde Pública | 2 | 1 | 1 | nucleo_apelido |
| decreto-lei:3688:1941 | Lei das Contravenções Penais | 1 | 1 | 0 | nucleo_apelido |
| lei:10826:2003 | Lei do Porte de Armas; Estatuto do Desarmamento | 1 | 1 | 0 | exato_apelido |
| lei:11105:2005 | Lei da Engenharia Genética; Lei de Biossegurança | 1 | 1 | 0 | nucleo_apelido |
| lei:11419:2006 | Lei do Processo Judicial Eletrônico; Lei de Informatização do Processo Judicial | 1 | 0 | 1 | numero_no_tema |
| lei:12016:2009 | Lei do Mandado de Segurança | 1 | 0 | 1 | nucleo_apelido |
| lei:12037:2009 | Lei de Identificação Criminal | 1 | 1 | 0 | nucleo_apelido |
| lei:12965:2014 | Marco Civil da Internet | 1 | 0 | 1 | numero_no_tema |
| lei:13104:2015 | Lei do Feminicídio | 1 | 0 | 1 | nucleo_apelido |
| lei:13260:2016 | Lei Antiterrorismo; Lei de Terrorismo | 1 | 1 | 0 | nucleo_apelido |
| lei:13964:2019 | Lei Anticrime | 1 | 0 | 1 | numero_no_tema |
| lei:1521:1951 | Lei dos Crimes Contra a Economia Popular | 1 | 1 | 0 | nucleo_apelido |
| lei:2889:1956 | Lei do Genocídio | 1 | 1 | 0 | nucleo_apelido |
| lei:4320:1964 | Lei das Finanças Públicas; Lei do Direito Financeiro | 1 | 1 | 0 | nucleo_apelido |
| lei:4737:1965 | Código Eleitoral; Lei dos Crimes Eleitorais | 1 | 1 | 0 | nucleo_apelido |
| lei:7492:1986 | Lei dos Crimes contra o Sistema Financeiro Nacional; Lei dos Crimes contra o Sistema Financeiro | 1 | 1 | 0 | nucleo_apelido |
| lei:7716:1989 | Lei Caó; Lei dos Crimes Raciais | 1 | 1 | 0 | nucleo_apelido |
| lei:7960:1989 | Lei da Prisão Temporária | 1 | 0 | 1 | nucleo_apelido |
| lei:8072:1990 | Lei dos Crimes Hediondos | 1 | 1 | 0 | nucleo_apelido |
| lei:8078:1990 | Código de Proteção e Defesa do Consumidor; Código de Defesa do Consumidor | 1 | 1 | 0 | exato_sigla |
| lei:8137:1990 | Lei de Crimes Contra a Ordem Tributária; Lei de Sonegação Fiscal | 1 | 1 | 0 | nucleo_apelido |
| lei:9455:1997 | Lei dos Crimes de Tortura; Lei de Tortura | 1 | 1 | 0 | nucleo_apelido |
| lei:9503:1997 | Código de Trânsito Brasileiro; Lei de Crimes de Trânsito | 1 | 1 | 0 | nucleo_apelido |
