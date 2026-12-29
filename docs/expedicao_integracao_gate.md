# Exp-PRU e Relatório-PRU: integração Gate

Nomenclatura atual desde 29/12/2026: **Expedição-PRU** substitui Exp-PRU no
submenu, título, permissões e mensagens. IDs de módulo (`exp_pru`) e rotas
(`/expedicao/exp-pru/`) permanecem iguais, preservando acessos e integrações.

## Origem conferida

Foi lido o conteúdo integral dos arquivos do projeto copiado
`minasfalto-kmm-gate`: pipeline, metadados, configuração, Dockerfile, manifesto
Render, documentação e arquivos de exclusão. A pasta original não integra o commit.

- Origem: `minasfalto_kmm_gate.public.kmm_gate_report`.
- API: conexão Basic KMM, relatório `ENTRANCE_GATE_REPORT`.
- Janela: `entrancegatedate`, interpretada no horário de Brasília.
- O HOP remove por `document` e insere novamente. O painel utiliza atualização
  transacional por `id`, incluindo novos movimentos sem apagar o histórico.
- A identidade `id` deve ser estável, preenchida e única. Duplicidades bloqueiam
  a cópia inicial e o salvamento/Refresh dos registros afetados para revisão.
- Os 35 campos do pipeline e `key` são apresentados sem modificar a unidade dos
  pesos. Não há conversão presumida de kg para toneladas nesta origem.

## Regras da tela

Exp-PRU abre consultando o dia atual, de 00:00 até o horário da consulta no
servidor. Data inicial/final permitem outros períodos. Dias fechados excluem
a meia-noite do dia seguinte. Pesquisa é literal e considera todas as colunas,
com paginação no servidor em lotes de 100 linhas.

Desde 29/12/2026, somente em **Exp-PRU**, as datas podem ser iguais ou ter
diferença máxima de um dia (ex.: 20/12 até 21/12). A ordem continua cronológica.
A validação atua ao alterar qualquer campo, antes da consulta no navegador,
e também no servidor (422 para intervalos maiores). O relatório mantém seu
limite anterior de até 367 dias; a janela de Refresh continua independente.

O rodapé de ambas as telas apresenta registros e **Peso total**: soma da coluna
`weight` de todos os resultados do filtro, antes de aplicar paginação. No
Relatório-PRU considera somente as seleções salvas. Contagem, total e linhas são
consultados no mesmo snapshot. A soma usa NUMERIC no PostgreSQL e texto decimal
na API, sem conversão de unidade ou perda de casas decimais na exibição.

Refresh consulta ontem/hoje na API e filtra exatamente desde ontem às 00:00 até
o início da requisição. A resposta inteira é validada antes da gravação.
Atualizações e inclusões são feitas na mesma transação, sem exclusão. Resposta
vazia não remove linhas. Datas inválidas, IDs duplicados e pesos inválidos
interrompem a operação. Não há retry automático que repita uma escrita.

As flags são compartilhadas pelos usuários autorizados, armazenadas na tabela
`exp_pru_selecoes` do banco Scanner. Somente Salvar confirma inclusão/remoção no
relatório. Apenas alterações explícitas são enviadas, com versão de concorrência.
Conflito retorna 409 e desfaz o lote inteiro. Descartar alterações recarrega as
seleções salvas. Flags pendentes desabilitam Refresh para não perder a edição.
Relatório-PRU pesquisa somente os registros selecionados e salvos no período.

Admin e Standard com `exp_pru` podem salvar/atualizar. Viewer apenas consulta.
O acesso a `relatorio_pru` continua independente. Credenciais nunca chegam ao
navegador e não são incluídas em logs, documentação ou Git.

## Configuração dos ambientes e Gate compartilhado

Em 29/12/2026, o proprietário autorizou usar `minasfalto_kmm_gate` original
em homologação e produção, inclusive com Refresh nos dois ambientes. A
exceção se restringe a `KMM_GATE_DATABASE_URL`. Os bancos principais do Scanner
continuam separados; seleções e auditoria são registradas no respectivo Scanner.

No Render, em **Environment** de cada serviço:

1. Configure `KMM_GATE_DATABASE_URL` com a URL PostgreSQL do banco
   **minasfalto_kmm_gate**, com uma conta que possa consultar, inserir e atualizar
   `public.kmm_gate_report`. Use a Internal Database URL quando acessível pelo
   serviço na mesma região/rede; caso contrário, a External Database URL.
2. Mantenha `KMM_GATE_ALLOW_REFRESH=true` e as variáveis KMM existentes.
3. Não altere `DATABASE_URL`: no dev ela continua em `nfe_scanner_dev`; em
   produção, em `nfe_scanner`.
4. Salve e aplique o deploy da configuração. Valide listagem, totais, flags e
   relatório. Um Refresh em homologação agora grava na origem real.

O código não troca a conexão automaticamente e não contém credenciais. A troca
no Render é uma etapa separada do push. Para voltar à cópia isolada em testes,
restaure a conexão anterior de `KMM_GATE_DATABASE_URL`. Para suspender gravações,
configure `KMM_GATE_ALLOW_REFRESH=false` e reaplique o deploy.

Em 29/12/2026, a conexão compartilhada revelou falta de permissão UPDATE para
`kmm_gate_loader` (SELECT, INSERT e DELETE já existiam). Com autorização explícita,
foi concedido somente UPDATE em `public.kmm_gate_report`; SQL e rollback em
[gate_permissao_refresh.sql](gate_permissao_refresh.sql). Validação com o código
real do Refresh e 432 movimentos da KMM simulou 224 inclusões e 208 atualizações
em transação integralmente revertida: 1.251 registros antes e depois. A correção
é de permissão do banco e dispensa novo deploy. A validação não confirmou carga.

Os painéis serializam suas gravações com lock transacional da tabela; falha de
lock retorna erro e desfaz a transação. O HOP continua independente: sua carga
remove por documento e reinsere, podendo ocorrer antes ou depois de um Refresh.
Esse lock não transforma o fluxo inteiro do HOP em uma transação compartilhada
nem impede que uma resposta mais antiga substitua dados mais recentes. Mudanças
na lógica de gravação devem continuar sendo validadas na cópia isolada. Não se
alterou o pipeline, o agendamento do HOP ou a janela ontem/hoje do Refresh.

### Preparação histórica da cópia isolada

Não usar `DATABASE_URL` de produção localmente e não iniciar `app.main` local
para preparar a cópia. O banco de origem também alimenta Power BI e permanece
somente para leitura na preparação. O proprietário autorizou cópia isolada.

Variáveis locais, fornecidas por canal seguro:

```text
KMM_GATE_SOURCE_DATABASE_URL   # origem minasfalto_kmm_gate, somente para copiar
NFE_SCANNER_TEST_DATABASE_URL  # destino nfe_scanner_dev
KMM_BASE_URL                  # endpoint HTTPS da conexão KMM
KMM_USERNAME
KMM_PASSWORD
RENDER_API_KEY                # se a configuração Render for feita pelo agente
```

Para facilitar o preenchimento a partir da tela Environment, execute manualmente
no PowerShell `scripts\configurar_integracao_pru_local.ps1`. Ele solicita os campos
com entrada oculta e grava variáveis do usuário no Windows, sem criar `.env` ou
inserir credenciais no repositório. O host do Gate deve ser o endereço externo;
a conexão de homologação é a External Database URL de `nfe-scanner-dev-db`.
O script não conecta nem altera banco/Render. Depois, avise que os valores estão
prontos para que o agente execute a simulação.

Simular e conferir os nomes dos bancos antes de executar:

```powershell
venv\Scripts\python.exe -B scripts\preparar_gate_homologacao.py
venv\Scripts\python.exe -B scripts\preparar_gate_homologacao.py --executar
```

Para usar a cópia isolada no serviço **nfe-scanner-dev**, configurar:

```text
KMM_GATE_DATABASE_URL = conexão da cópia no nfe_scanner_dev
KMM_GATE_ALLOW_REFRESH = true
KMM_BASE_URL
KMM_USERNAME
KMM_PASSWORD
```

Não alterar a `DATABASE_URL` existente. O banco Gate permitido em produção é
`minasfalto_kmm_gate`; para homologação, `nfe_scanner_dev`,
`minasfalto_kmm_gate_dev` ou, por autorização explícita, `minasfalto_kmm_gate`.
O banco principal produtivo `nfe_scanner` continua bloqueado como origem Gate.
Refresh permanece bloqueado por padrão sem `KMM_GATE_ALLOW_REFRESH=true`.

## Esquema, validação e publicação

Validação realizada em 28/12/2026: origem conferida em modo de leitura; cópia
inicial de 1.040 linhas dos últimos sete dias em `nfe_scanner_dev`; consulta KMM
autenticada; Refresh real na cópia com 246 inclusões e repetição com zero
inclusões/246 atualizações; consulta diária com paginação; Salvar, entrada no
relatório e desmarcação restaurando a seleção. Contagens de usuários/notas
permaneceram iguais. A configuração das variáveis no Render será feita pelo
proprietário; a validação da URL publicada depende dessa etapa.

A inicialização registra uma tabela nova `exp_pru_selecoes` no banco Scanner,
sem alterar tabelas de notas, metas, usuários ou o esquema do Gate.
Executar os testes isolados e depois validar a cópia no banco de homologação,
API KMM, listagem do dia, pesquisa, paginação, flags, desmarcação, concorrência,
histórico de auditoria e permissões antes de promover.

Os testes automatizados não importam main/config/.env. Usam memória e cobrem
meia-noite, instante de corte, virada de ano, decimais, conflitos, rollback,
resposta vazia, duplicidade e isolamento entre os bancos.

Antes de produção: aprovação do proprietário, backup recuperável do Scanner
e da origem Gate, revisão da identidade dos registros e configuração das contas.
Para rollback, bloquear Refresh (`KMM_GATE_ALLOW_REFRESH=false`) e reverter o
código. Não apagar a tabela de seleções. Reverter código não desfaz atualizações
já feitas no Gate. Se a auditoria local falhar após a atualização do outro banco,
a API informa explicitamente que o Refresh concluiu sem registrar a auditoria.

## Exportação Excel do Relatório-PRU

### Colunas visíveis (29/12/2026)

Exp-PRU apresenta Select, Documento, Entrada na portaria, Placa, Produto, Peso,
Transportador e Entrada balança, nessa ordem. Relatório-PRU e seu Excel usam as
mesmas sete colunas de dados, sem o controle Select. As demais colunas ficam
ocultas na apresentação; não são excluídas do banco, da integração ou da API.
A pesquisa do Exp-PRU continua considerando todos os campos da origem.
Listas de apresentação em `backend/panel/exp_pru.js` (`visibleColumns`) e
`backend/app/expedicao_excel.py` (`VISIBLE_COLUMNS`) permitem restaurá-las.

O botão **Baixar Excel**, ao lado de Pesquisar, exporta em `.xlsx` todas as
páginas dos registros marcados e salvos dentro do período aplicado. Alterar as
datas exige clicar novamente em Pesquisar antes de exportar. O instante de
corte da consulta é enviado à exportação para manter o mesmo período.

Rota somente de leitura: `GET /expedicao/relatorio-pru/exportar/excel/`, com
`data_inicial`, `data_final` e `referencia`. Exige acesso de download ao módulo
`relatorio_pru`, inclusive para Viewer autorizado. Não atualiza o Gate nem as
seleções. Não exige novas variáveis no Render.

A aba Relatório-PRU mantém as colunas e sua ordem na tela, sem Select. A aba
Resumo registra período, corte em Brasília, quantidade e peso total. Pesos
mantêm a unidade da origem, sem conversão. IDs/documentos permanecem texto;
textos semelhantes a fórmulas não são executados pelo Excel. Pesos são células
numéricas; valores acima da precisão de 15 algarismos do Excel ficam como texto
para preservar o conteúdo. O limite é 50.000 registros por arquivo: acima dele,
a API solicita reduzir o período e nunca entrega um arquivo parcial.

Implementação: `backend/app/expedicao_excel.py`, rota em `expedicao_api.py`,
permissão em `access_control.py` e botão/ação em `backend/panel/index.html` e
`exp_pru.js`. Testes isolados em `backend/tests/test_expedicao_excel.py` cobrem
mais de uma página, filtros, corte, totais, permissões e precisão dos valores.
