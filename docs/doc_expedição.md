# Documentação completa do módulo Expedição

**Projeto:** NFE Scanner / Painel Scanner Agera — Minasfalto

**Data de referência:** 28/12/2026

**Código documentado:** até o commit `0aa1ebe` da branch `dev_testes`

**Escopo:** painel web e backend; nenhuma alteração no aplicativo Android.

Este documento consolida o desenvolvimento desde a criação do menu Expedição
até a integração com a KMM, persistência das seleções, totais e ajustes visuais.
Os caminhos apresentados são relativos à raiz do repositório `nfe_scanner`.
Senhas, chaves, cookies e URLs com credenciais não fazem parte desta documentação.

## 1. Objetivo e resultado

O módulo permite consultar os movimentos de portaria/pesagem da KMM em
**Expedição → Exp-PRU**, selecionar movimentos e confirmar essas escolhas com
**Salvar**. A tela **Expedição → Relatório-PRU** consulta os movimentos selecionados
e salvos, respeitando o período informado.

O botão **Refresh** consulta a API KMM e atualiza os movimentos desde ontem às
00:00 até a referência capturada pelo servidor, antes da chamada à API.
As seleções ficam em uma tabela separada e são preservadas na atualização.

As duas telas têm permissões independentes, paginação, contagem e peso total
de todos os resultados do filtro. Sempre abrem maximizadas e permitem restaurar
a janela pelo botão do cabeçalho.

## 2. Ambientes e situação da publicação

| Item | Homologação | Produção |
| --- | --- | --- |
| Branch | `dev_testes` | `main` |
| Serviço Render do Scanner | `nfe-scanner-dev` | `nfe-scanner-api` |
| Painel | https://nfe-scanner-dev.onrender.com/painel | https://nfe-scanner-api.onrender.com/painel |
| Recurso PostgreSQL do Scanner | `nfe-scanner-dev-db` | `nfe-scanner-db` |
| Banco lógico do Scanner | `nfe_scanner_dev` | `nfe_scanner` |
| Banco dos movimentos Gate | Cópia isolada dentro de `nfe_scanner_dev` | Origem existente `minasfalto_kmm_gate`, a ser conectada ao módulo após aprovação |
| Último commit de código documentado | `0aa1ebe` | `60418ac` |

Situação em 28/12/2026:

| Funcionalidade | Homologação | Produção |
| --- | --- | --- |
| Menu Expedição e dois submenus | Publicado | Publicado |
| Acessos individuais por submenu | Publicado | Publicado |
| Personalização de módulos para Admin comum | Publicado | Publicado |
| Abertura maximizada e opção de restaurar | Publicado | Publicado |
| Integração real Gate/KMM e listagem diária | Publicado e validado | Não promovido |
| Flags persistentes, Salvar e relatório com os selecionados | Publicado e validado | Não promovido |
| Refresh com gravação de movimentos | Validado somente na cópia de testes | Não habilitado por este desenvolvimento |
| Somatório de peso de todas as páginas | Publicado e validado | Não promovido |
| Resumo do rodapé 15% maior | Publicado e validado | Não promovido |

O banco original Gate já existia e era utilizado pelo HOP/Power BI. Isso não
significa que a integração do Scanner com ele já tenha sido publicada em produção.
O Git promove código; não copia registros, usuários ou flags entre os bancos.

## 3. Navegação e evolução das telas

O menu **Expedição** foi colocado na barra lateral abaixo de **Meta** e antes
de **Swagger API**. Inicialmente era um módulo único com uma tela de apresentação.
Depois passou a ser um grupo expansível com:

1. **Exp-PRU**: consulta, seleção e atualização dos movimentos.
2. **Relatório-PRU**: consulta dos movimentos selecionados e salvos.

As primeiras etapas montaram apenas a interface: campos de período, pesquisa
e botões ainda desabilitados. Posteriormente a estrutura foi conectada ao banco
e os controles passaram a executar as operações reais descritas neste documento.

Foi criada uma coluna inicial **Select**, com checkbox por registro e destaque
da linha marcada. A primeira versão usava um template sem dados; o template
de preparação foi substituído pela geração das linhas recebidas da API.
Não foram mantidos registros fictícios na tela publicada.

As duas telas compartilham a estrutura do modal `expedicaoDialog`, mas exibem
seus próprios filtros, cabeçalhos, resultados e estados de paginação.
O título e a identificação do cabeçalho acompanham o submenu acionado.

## 4. Mapa dos arquivos criados

### 4.1 Backend — `backend/app/`

| Arquivo criado | Responsabilidade |
| --- | --- |
| [expedicao_api.py](../backend/app/expedicao_api.py) | Rotas autenticadas, validação das entradas, permissões por submenu e chamada dos serviços. Inclui os modelos `ExpedicaoEntrada`, `SelecaoInput` e `SelecoesInput`. |
| [expedicao_gate.py](../backend/app/expedicao_gate.py) | Cliente HTTPS KMM, normalização dos 35 campos, períodos, conexão separada ao Gate e classe `GateStore`: consulta, busca, totalização, localização por ID e atualização/inclusão transacional. |
| [expedicao_models.py](../backend/app/expedicao_models.py) | Modelo ORM `ExpPruSelecao`, correspondente à tabela `exp_pru_selecoes` no banco do Scanner. |
| [expedicao_service.py](../backend/app/expedicao_service.py) | Regras de listagem, resposta paginada, seleções salvas, concorrência, Refresh e auditoria. Funções principais: `list_movements`, `save_selections` e `refresh_movements`. |

### 4.2 Interface — `backend/panel/`

| Arquivo criado | Responsabilidade |
| --- | --- |
| [exp_pru.js](../backend/panel/exp_pru.js) | Estado das duas telas, consulta paginada, filtros, pesquisa, renderização, flags pendentes, Salvar, Descartar alterações, Refresh, totais e bloqueios de interface conforme as permissões. Expõe `window.Pru.open`. |

### 4.3 Testes — `backend/tests/`

| Arquivo criado | Responsabilidade |
| --- | --- |
| [test_expedicao_access.py](../backend/tests/test_expedicao_access.py) | Perfis, permissões padrão, permissões legadas, submódulos independentes, personalização de Admin, persistência de módulos, contas protegidas e bloqueio de rotas. |
| [test_expedicao_integration.py](../backend/tests/test_expedicao_integration.py) | Gate, períodos, busca, paginação, pesos, seleção, relatório, concorrência, Refresh, rollback, resposta inválida, falha de auditoria e isolamento entre ambientes. |

### 4.4 Preparação e configuração — `scripts/`

| Arquivo criado | Responsabilidade |
| --- | --- |
| [preparar_gate_homologacao.py](../scripts/preparar_gate_homologacao.py) | Simula ou executa a cópia inicial não destrutiva da tabela Gate para `nfe_scanner_dev`. Valida os nomes dos bancos, lê a origem em modo somente leitura e nunca importa `app.main`. |
| [configurar_integracao_pru_local.ps1](../scripts/configurar_integracao_pru_local.ps1) | Auxiliar manual de entrada oculta para configurar variáveis do usuário no Windows. Não contém credenciais, não cria `.env`, não conecta a bancos e não configura o Render. |

### 4.5 Documentação — `docs/`

| Arquivo criado | Finalidade |
| --- | --- |
| [expedicao_homologacao.md](expedicao_homologacao.md) | Histórico da montagem inicial, menus, permissões, telas e coluna Select. As seções antigas estão identificadas como histórico. |
| [expedicao_integracao_gate.md](expedicao_integracao_gate.md) | Guia técnico da integração, configuração, cópia de testes, regras de dados, validação e publicação. |
| [permissoes_modulos.md](permissoes_modulos.md) | Personalização dos módulos por usuário, inclusive Admin, compatibilidade e proteção da conta `adm`. |
| [doc_expedição.md](doc_expedição.md) | Este documento: consolidação completa dos arquivos, regras, ambientes, histórico e operação do módulo. |

## 5. Arquivos existentes que foram alterados

| Arquivo | Alterações relacionadas ao desenvolvimento |
| --- | --- |
| [backend/app/main.py](../backend/app/main.py) | Importação e inclusão de `create_expedicao_router(get_current_user)` na aplicação FastAPI. Reaproveitamento da autenticação existente. |
| [backend/app/access_control.py](../backend/app/access_control.py) | Inclusão inicial de `expedicao`, evolução para `exp_pru` e `relatorio_pru`, definição das permissões padrão, compatibilidade com listas antigas, escopo das rotas e personalização de módulos para Admin comum. |
| [backend/app/schemas.py](../backend/app/schemas.py) | Inclusão dos códigos de módulo no contrato de cadastro/edição de usuários. O código antigo `expedicao` continua aceito para compatibilidade. |
| [backend/app/crud.py](../backend/app/crud.py) | Persistência da seleção explícita de módulos de Admin no cadastro e na edição de usuários. |
| [backend/panel/index.html](../backend/panel/index.html) | Menu, submenus, opções em Módulos permitidos, modal, filtros, tabela Select, tabela do relatório, mensagens, paginação, botões e carregamento de `exp_pru.js`. Atualização das versões de cache dos arquivos alterados. |
| [backend/panel/app.js](../backend/panel/app.js) | Navegação, abertura das telas, maximização, exibição por permissão, opções de módulos e chamada de `window.Pru.open`. Desbloqueio das opções de módulos para Admin comum. |
| [backend/panel/styles.css](../backend/panel/styles.css) | Aparência do modal PRU, barra de filtros, tabelas, checkboxes, linhas selecionadas, mensagens, paginação e adaptação a celular. Aumento de 15% do texto do resumo do rodapé. |

As documentações e os testes criados na seção anterior também receberam
atualizações conforme as etapas foram implementadas.

### 5.1 Componentes reutilizados

| Componente existente | Utilização |
| --- | --- |
| [backend/app/database.py](../backend/app/database.py) | `Base`, sessões e dependência `get_db` do Scanner. Não foi acrescentada uma migração Gate nesse arquivo. |
| [backend/app/models.py](../backend/app/models.py) | Modelo existente `AuditLog` para registrar operações. Não foram alteradas as tabelas de notas ou usuários para armazenar movimentos Gate. |
| [backend/app/time_utils.py](../backend/app/time_utils.py) | `local_now` e `SAO_PAULO_TZ`, garantindo a referência de Brasília. |
| [backend/tests/metas_fixture.py](../backend/tests/metas_fixture.py) | Infraestrutura isolada de testes em memória, sem carregar `main`, `config` ou `.env`. |
| Autenticação e utilitários do painel | Sessão existente, permissões, `api`, mensagens, escape de texto e formatação de datas. |

Não foram necessárias novas dependências em `backend/requirements.txt`.
O diretório `mobile/` e a configuração do APK não foram alterados.

## 6. Projeto de origem `minasfalto-kmm-gate`

Foi examinada a pasta copiada para a raiz do projeto. Ela representa outro
projeto, já conectado ao GitHub e ao Render, e serviu como referência técnica.
Seus arquivos não foram incorporados ao commit da integração do Scanner.

| Caminho dentro da pasta copiada | O que foi identificado |
| --- | --- |
| `Gate Flow.hpl` | Pipeline completo: consulta KMM, normalização, janela temporal, remoção por documento e gravação da tabela. |
| `metadata/rest-connection/KMM.json` | Conexão HTTP Basic e referências a `KMM_BASE_URL`, `KMM_USERNAME` e `KMM_PASSWORD`. |
| `metadata/rdbms/Render.json` | Conexão PostgreSQL por variáveis `POSTGRES_*`, porta 5432. |
| `metadata/pipeline-run-configuration/local.json` | Configuração de execução local do mecanismo HOP no contêiner. |
| `project-config.json` | Diretório de metadados do projeto HOP. |
| `Dockerfile` | Imagem Apache HOP 2.20.0 e execução direta do pipeline. |
| `render.yaml` | Cron Job `minasfalto-kmm-gate`, agenda `0 4 * * *` em UTC: 01:00 em Brasília. |
| `README.md` | Arquitetura, tabela, banco, campos, janela de carga e consumo pelo Power BI. |
| `.gitignore` e `.dockerignore` | Arquivos previstos para versionamento e construção do contêiner original. |

Fluxo identificado no HOP:

```text
Data grid → DataAtual → JSON.data → JSON input → Hora da chamada
→ API KMM → Normaliza Json → Janela da portaria → Filtra Colunas
→ Delete por document → Grava Gate Report
```

A consulta usa o relatório `ENTRANCE_GATE_REPORT`. A saída é
`minasfalto_kmm_gate.public.kmm_gate_report`.
O HOP original permanece independente; não foi alterado, substituído ou
reconfigurado pelo desenvolvimento do Scanner. O Power BI continua utilizando
sua origem existente.

## 7. Arquitetura de dados

```mermaid
flowchart LR
    KMM[API KMM] --> HOP[HOP / Cron Job existente]
    HOP --> ORIGEM[minasfalto_kmm_gate / kmm_gate_report]
    ORIGEM --> BI[Power BI existente]
    ORIGEM -. cópia inicial somente leitura .-> COPIA[nfe_scanner_dev / kmm_gate_report]
    PAINEL[Painel Exp-PRU] --> API[Backend Scanner de homologação]
    KMM -->|Refresh| API
    API -->|consulta e atualização| COPIA
    API -->|Salvar flags| FLAGS[nfe_scanner_dev / exp_pru_selecoes]
    COPIA --> REL[Consulta Relatório-PRU]
    FLAGS --> REL
```

Em homologação, tanto a cópia dos movimentos quanto as seleções estão no banco
`nfe_scanner_dev`, em tabelas separadas. O código mantém uma conexão Gate
independente para permitir a separação prevista em produção.

Na futura produção, `DATABASE_URL` continuará apontando para `nfe_scanner`.
`KMM_GATE_DATABASE_URL` apontará para `minasfalto_kmm_gate`. Não se deve trocar
a conexão principal do Scanner pela conexão do Gate.

## 8. Tabela de movimentos e campos exibidos

A tabela de origem é **`public.kmm_gate_report`**. O campo **`id`** identifica
o movimento; **`entrancegatedate`** é a data/hora usada nos filtros; **`weight`**
é a coluna **Peso** usada no somatório. O ID Gate não é o ID da nota fiscal.

Foram mapeados os 35 campos do pipeline e a coluna adicional `key`:

| Grupo | Colunas no PostgreSQL |
| --- | --- |
| Identificação | `id`, `rfid`, `document`, `relateddocumentcodes` |
| Entrada na portaria | `entrancegatedate`, `entrancegateuser`, `sequencydaygate` |
| Produto, lote e local | `product`, `productlot`, `address`, `owner` |
| Transporte | `truck`, `carrier`, `receiver` |
| Pesos | `weight`, `weighttruck`, `stockchangeweight`, `documentweight`, `weightdifference`, `ticketsweight` |
| Processo e autorização | `processtype`, `operationauthorizeduser`, `operationauthorizeddate` |
| Entrada da balança | `entrancebalancedate`, `entranceequipment`, `entrancewasautomatic` |
| Saída da balança | `exitbalancedate`, `exitequipment`, `exitwasautomatic` |
| Integração e documentos | `integrationerpdocs`, `importorigin`, `dockey`, `shipment` |
| Agendamento | `hasschedule`, `schedule` |
| Referência diária adicional | `key` |

Na interface, as colunas de maior uso aparecem primeiro: Documento, Entrada na
portaria, Placa, Produto, Peso, Transportador e Destinatário. Em Exp-PRU,
**Select** antecede essas colunas. As demais informações permanecem disponíveis
pela rolagem horizontal. IDs e documentos são preservados como texto quando
necessário, incluindo zeros à esquerda.

## 9. Filtro diário, períodos e pesquisa

### 9.1 Referência temporal

O fuso é **`America/Sao_Paulo`**. Sem período informado, o backend consulta
o dia atual, desde 00:00 até a referência da requisição.
O filtro usa `entrancegatedate`, e não a data do refresh, da flag ou da nota fiscal.

Quando o último dia é hoje, inclui o instante de corte. Para dias já encerrados,
usa o limite exclusivo da meia-noite do dia seguinte, evitando incluir registros
do próximo dia. Datas futuras e ordem invertida são recusadas.

**Regra adicionada em 29/12/2026, para Exp-PRU:** diferença máxima de um dia
entre as datas. São válidos o mesmo dia e dois dias consecutivos, como 20/12
até 21/12. A validação funciona ao alterar qualquer uma das datas e também
no servidor, que retorna 422 para intervalos maiores. O navegador indica o
erro e não consulta dados enquanto o intervalo estiver inválido. As datas não
são ajustadas automaticamente: o usuário mantém o controle dos dois campos.
Relatório-PRU mantém o limite anterior de até 367 dias. Essa regra de exibição
não modifica a janela de atualização do Refresh, que continua desde ontem.

### 9.2 Pesquisa em Exp-PRU

- Pesquisa no servidor em todas as colunas da tabela de origem.
- Respeita o período selecionado e considera todas as páginas.
- Dispara após aproximadamente 500 ms de pausa na digitação.
- Usa parâmetros SQL; `%` e `_` são tratados como texto literal.
- A comparação utiliza os valores armazenados no banco. Os campos próprios de
  data são a forma indicada para consultar períodos.
- Contagem, peso total e paginação acompanham a pesquisa.

Em Relatório-PRU, o botão **Pesquisar** aplica as datas selecionadas aos
movimentos que já estão marcados e salvos.

### 9.3 Paginação

A interface solicita 100 registros por página. A API aceita de 1 a 500 por página,
com validação dos parâmetros. A ordenação é por entrada mais recente, seguida
do ID para desempate. A paginação não restringe o cálculo do peso total.
Falha de consulta limpa os resultados visíveis, evitando mostrar uma tabela
antiga como se pertencesse ao novo filtro.

## 10. Flags, Salvar e persistência

### 10.1 Funcionamento operacional

1. O usuário marca ou desmarca as caixas da coluna Select.
2. As alterações ficam pendentes na interface, inclusive ao paginar ou pesquisar.
3. **Salvar** envia apenas as alterações explícitas ao backend.
4. O backend confere se os IDs existem na origem e grava as flags.
5. Relatório-PRU passa a incluir ou excluir os registros após esse salvamento.

As seleções são **compartilhadas entre os usuários autorizados**, e não uma
lista particular de cada navegador. Depois de salvas, sobrevivem ao fechamento
da janela, logout e reinício da aplicação.

Relatório-PRU é uma consulta dos movimentos cujos IDs estão selecionados.
Os movimentos não são transferidos ou removidos de `kmm_gate_report`, e não
foi criada uma segunda tabela contendo cópias das linhas do relatório.

### 10.2 Estrutura de `exp_pru_selecoes`

Tabela no banco do Scanner, definida em `expedicao_models.py`:

| Coluna | Tipo ORM | Finalidade |
| --- | --- | --- |
| `gate_id` | `String(160)`, chave primária | Identificação estável do movimento Gate. |
| `selecionado` | `Boolean` | Indica inclusão ou exclusão do relatório. |
| `versao` | `Integer` | Controle de concorrência, iniciando em 1 na primeira gravação. |
| `atualizado_em` | `DateTime` | Instante da alteração, em Brasília. |
| `atualizado_por` | `String(100)` | Usuário responsável pela alteração. |

Não há chave estrangeira entre bancos diferentes. A associação é conferida
pelo ID nos serviços. Desmarcar atualiza a flag para falso, preservando o
registro de controle de versão.

A tabela é registrada na `Base` já usada pela aplicação. Na inicialização,
a rotina existente `Base.metadata.create_all` cria essa tabela se estiver ausente.
Essa integração não acrescentou uma migração de tabelas de notas, metas ou usuários.

### 10.3 Concorrência e alterações pendentes

Cada alteração contém o ID, a flag e a versão conhecida. Se outro usuário já
alterou o registro, o servidor retorna **409** e desfaz o lote inteiro.
O limite é de 500 alterações por salvamento.

**Descartar alterações** elimina as mudanças não salvas e recarrega o estado
persistido. Enquanto existem flags pendentes, Refresh fica desabilitado.
Ao tentar sair da página com alterações pendentes, o navegador pode solicitar
confirmação. Durante uma gravação em andamento, o modal bloqueia seu fechamento.

## 11. Refresh: consulta e atualização dos movimentos

### 11.1 Janela da consulta

O servidor captura uma referência de Brasília antes de consultar a KMM.
O período começa às 00:00 do dia anterior e termina nessa referência.
Não depende das datas atualmente escolhidas para exibição na tela.

Exemplo: uma requisição iniciada em 28/12/2026 às 15:43:43 usa
27/12/2026 às 00:00:00 até 28/12/2026 às 15:43:43.
A referência é do processamento no servidor; pode haver a latência normal
entre o clique no navegador e a chegada da requisição.

A chamada KMM envia, por HTTPS com autenticação Basic:

```json
{
  "code": "ENTRANCE_GATE_REPORT",
  "startDate": "27/12/2026",
  "endDate": "28/12/2026"
}
```

As datas são ilustrativas. A API recebe os dias; o backend aplica o corte
de data e hora em cada `entranceGateDate` retornado.

### 11.2 Gravação

- Movimento existente, identificado por `id`: **UPDATE**.
- Movimento novo: **INSERT**.
- Não faz DELETE, TRUNCATE nem substituição integral do histórico.
- A resposta é validada antes da gravação.
- Usa uma transação para a atualização do lote.
- No PostgreSQL, utiliza bloqueio de tabela e atualizações em lotes de até
  200 linhas por `UPDATE FROM VALUES`.
- Resposta vazia não apaga registros.
- Não altera `exp_pru_selecoes`.

Foi validada a repetição da mesma carga: a segunda execução atualizou os mesmos
IDs sem criar duplicatas. Essa estratégia difere do HOP original, que remove
por `document` e insere novamente.

### 11.3 Validações e erros

A integração exige IDs preenchidos, únicos e com até 160 caracteres. Dados sem
data de entrada, datas inválidas, pesos não finitos e IDs duplicados interrompem
a atualização. Linhas fora da janela são ignoradas.

A consulta HTTP tem timeout de 40 segundos, limite de 20 MB de resposta e
limite de 50.000 movimentos por execução. Redirecionamentos HTTP são recusados.
Não há repetição automática de escritas após falha.

Falha na transação Gate provoca rollback. Como Gate e Scanner podem ser bancos
diferentes, falha posterior na auditoria local não desfaz o Gate já atualizado:
a resposta informa essa situação explicitamente.

## 12. Peso total e resumo do rodapé

As duas telas apresentam **quantidade de registros** e **Peso total**.
O total é `SUM(weight)` de todos os resultados do filtro, antes de aplicar
LIMIT/OFFSET. Não é a soma apenas das linhas carregadas no navegador.

| Tela | Linhas consideradas no total |
| --- | --- |
| Exp-PRU | Todos os movimentos que atendem ao período e à pesquisa, marcados ou não. |
| Relatório-PRU | Somente movimentos selecionados e salvos, dentro do período consultado. |

A soma usa `NUMERIC` no PostgreSQL. O valor é enviado como texto decimal para
não perder precisão no JavaScript. A interface agrupa milhares com ponto,
usa vírgula decimal e remove apenas zeros finais desnecessários, sem arredondar
as casas recebidas. Valores nulos não somam peso; resultado vazio tem peso zero.

Não há conversão automática entre kg e toneladas neste módulo. A unidade é
mantida conforme a coluna Peso da origem KMM. Não são somadas as outras colunas
de peso, como peso do veículo ou peso do documento.

Contagem, soma e linhas são consultadas no mesmo snapshot de leitura do Gate.
O total se mantém ao trocar de página, desde que os dados/filtros não mudem.
Marcar sem salvar não altera o total do Relatório-PRU.

O texto de registros e peso total foi aumentado de **12 px para 13,8 px**,
ou **15%**, pelo seletor `#pruPageSummary` no CSS. O ajuste vale para ambas as telas.

## 13. Perfis e permissões

| Opção em Gestão de usuários | Código | Liberação |
| --- | --- | --- |
| Expedição/Exp-PRU | `exp_pru` | Acessar a tela de movimentos; operações dependem também do perfil. |
| Expedição/Relatório-PRU | `relatorio_pru` | Consultar o relatório dos selecionados. |

O menu pai aparece se houver pelo menos um acesso. Apenas os submenus
autorizados ficam visíveis. O servidor verifica as permissões em cada requisição;
ocultar botões não é a única proteção.

| Perfil | Consulta | Salvar / Refresh |
| --- | --- | --- |
| Admin | Módulos autorizados; ambos por padrão. | Permitidos se `exp_pru` estiver autorizado. |
| Standard (`user`) | Somente módulos autorizados; PRU não é liberado por padrão. | Permitidos se `exp_pru` estiver autorizado. |
| Viewer | Somente módulos autorizados. | Bloqueados, mesmo com acesso à tela. |

Também foi corrigida a edição de módulos de Admin comum. O perfil define as
ações possíveis; os módulos definem onde o usuário pode executá-las. A senha
pode permanecer em branco durante uma edição para conservar a senha existente.

Compatibilidade:

- Listas antigas contendo `expedicao` são interpretadas como os dois submódulos.
- Novos salvamentos usam os códigos individuais.
- Admins legados preservam seus acessos até uma seleção explícita ser salva.
- O marcador interno `!admin_modules_custom` registra essa seleção sem migração
  ou atualização em massa dos usuários.
- As proteções das contas `adm`, `BIPE` e `viewer_user` foram preservadas.
- Não houve alteração automática nas permissões de usuários reais durante o deploy.

## 14. Rotas implementadas

Todas as rotas abaixo usam a autenticação de sessão já existente do Scanner.
Não fazem parte da API pública `/api/v1/*` com `X-API-Key`.

| Método | Rota | Finalidade e permissão |
| --- | --- | --- |
| GET | `/expedicao/` | Entrada compatível do grupo; exige pelo menos um submódulo. |
| GET | `/expedicao/exp-pru/` | Entrada de Exp-PRU; `exp_pru`, ação de visualização. |
| GET | `/expedicao/relatorio-pru/` | Entrada de Relatório-PRU; `relatorio_pru`, ação de visualização. |
| GET | `/expedicao/exp-pru/movimentos/` | Movimentos, busca, paginação e peso total; `exp_pru`. |
| GET | `/expedicao/relatorio-pru/movimentos/` | Selecionados salvos, paginação e peso total; `relatorio_pru`. |
| PUT | `/expedicao/exp-pru/selecoes/` | Salvar marcação/desmarcação; `exp_pru` e operação de escrita. |
| POST | `/expedicao/exp-pru/refresh/` | Consultar KMM e atualizar Gate; `exp_pru` e operação de escrita. |

Parâmetros das consultas: `data_inicial`, `data_final`, `pagina` e `por_pagina`.
Exp-PRU também aceita `busca`, com até 200 caracteres.
As respostas de consulta usam `Cache-Control: no-store`.

Campos principais da resposta de listagem:

| Campo | Conteúdo |
| --- | --- |
| `itens` | Linhas da página: `id`, `selecionado`, `versao` e `dados`. |
| `total` | Contagem de todo o filtro. |
| `peso_total` | Soma decimal de todo o filtro, enviada como texto. |
| `pagina`, `por_pagina`, `paginas` | Estado da paginação. |
| `inicio`, `fim`, `referencia` | Período e referência calculados pelo servidor. |
| `colunas` | Campos disponíveis para construir a tabela. |

Exemplo ilustrativo de salvamento:

```json
{
  "alteracoes": [
    {"id": "movimento-exemplo", "selecionado": true, "versao": 0}
  ]
}
```

Os dados do movimento são consultados no servidor. O cliente não envia um
documento ou peso para substituir o conteúdo da origem no salvamento da flag.
IDs inexistentes e versões desatualizadas são recusados.

## 15. Configuração no Render e variáveis locais

### 15.1 Homologação já configurada e validada

O proprietário configurou manualmente estas cinco variáveis no serviço
**`nfe-scanner-dev`**, seguido de deploy validado:

| Variável | Origem/finalidade do valor |
| --- | --- |
| `KMM_GATE_DATABASE_URL` | Conexão da cópia no `nfe_scanner_dev`; foi orientado copiar o valor completo da `DATABASE_URL` do próprio serviço de testes. |
| `KMM_GATE_ALLOW_REFRESH` | `true`, permitindo escrita somente na cópia de homologação. |
| `KMM_BASE_URL` | Endpoint HTTPS da KMM, conforme configuração do projeto HOP. |
| `KMM_USERNAME` | Credencial KMM, mantida no ambiente. |
| `KMM_PASSWORD` | Credencial KMM, mantida no ambiente. |

A `DATABASE_URL` original do serviço foi mantida. Copiar o valor significa usar
a conexão completa na nova variável, e não escrever `${DATABASE_URL}` como texto.

O código adiciona exigência de TLS (`sslmode=require`) à conexão Gate e valida
o nome do banco antes de conectar:

| Banco principal do Scanner | Bancos Gate aceitos |
| --- | --- |
| `nfe_scanner_dev` | `nfe_scanner_dev` ou `minasfalto_kmm_gate_dev` |
| `nfe_scanner` | `minasfalto_kmm_gate` |

Homologação permite também a origem Gate original desde a autorização de
29/12/2026 (ver complemento abaixo). Refresh fica bloqueado por padrão se
`KMM_GATE_ALLOW_REFRESH` não for `true`.

### 15.2 Variáveis dos auxiliares locais

| Variável | Uso |
| --- | --- |
| `KMM_GATE_SOURCE_DATABASE_URL` | Leitura da origem `minasfalto_kmm_gate` para preparar a cópia. |
| `NFE_SCANNER_TEST_DATABASE_URL` | Destino exclusivo `nfe_scanner_dev`. |
| `KMM_BASE_URL`, `KMM_USERNAME`, `KMM_PASSWORD` | Validação local da consulta real KMM. |
| `RENDER_API_KEY` | Opcional no auxiliar; não foi necessária, pois a configuração Render foi feita manualmente pelo proprietário. |

Variáveis de usuário do Windows não são transferidas automaticamente ao Render.
Nenhum valor real deve ser incluído em arquivo versionado ou exibido em logs.

## 16. Preparação da cópia isolada

A preparação foi autorizada para proteger o banco original que alimenta Power BI.
O script `scripts/preparar_gate_homologacao.py` foi executado primeiro em simulação
e depois com gravação em homologação.

```powershell
venv\Scripts\python.exe -B scripts\preparar_gate_homologacao.py
venv\Scripts\python.exe -B scripts\preparar_gate_homologacao.py --executar
```

Características:

- Exige origem `minasfalto_kmm_gate` e destino `nfe_scanner_dev`.
- Origem acessada com transação de leitura.
- Por padrão copia desde a meia-noite de sete dias atrás até a referência atual.
- Aceita `--dias` de 1 a 31 e no máximo 50.000 linhas por cópia inicial.
- Confere IDs ausentes ou duplicados.
- Cria a tabela de destino se ausente e realiza inclusão/atualização.
- Não executa DROP, TRUNCATE ou DELETE.
- Não inicia a aplicação principal nem executa `ensure_schema` para preparar a cópia.

A primeira cópia validada trouxe **1.040 linhas**. Posteriormente o Refresh
incluiu os movimentos novos retornados pela KMM na cópia de testes.

## 17. Auditoria e rastreabilidade

As operações usam a tabela existente `audit_logs` do Scanner:

| Evento | Informações registradas |
| --- | --- |
| Salvou seleções PRU | Usuário, quantidade de alterações, marcados e desmarcados. |
| Atualizou movimentos PRU | Usuário, quantidade de incluídos/atualizados e janela de Brasília. |
| Cadastro/edição de usuários | A auditoria existente registra os módulos efetivos após a alteração. |

O salvamento das flags e sua auditoria local fazem parte da mesma transação.
A atualização Gate e a auditoria Scanner podem ocorrer em bancos diferentes;
nessa situação a API comunica eventual falha de auditoria após uma atualização
Gate já concluída.

## 18. Testes e evidências de validação

### 18.1 Automatizados

Na última validação de código documentada, passaram **160 testes Python** da
suíte do backend. Também foram executadas as suítes JavaScript existentes
de decimais, metas e visibilidade do recebimento, e verificações de sintaxe JS.

```powershell
Push-Location backend
..\venv\Scripts\python.exe -B -m unittest discover -s tests -p "test_*.py"
Pop-Location
node --check backend/panel/app.js
node --check backend/panel/exp_pru.js
```

Cobertura PRU: perfis e submódulos, cadastro/edição de permissões, persistência,
meia-noite, corte temporal, virada de ano, períodos inválidos, busca literal,
paginação, decimais, pesos nulos, seleção/desmarcação, versões conflitantes,
rollback, IDs duplicados, resposta KMM inválida, resposta vazia e bloqueio da
origem produtiva em homologação.

Os testes usam fixtures em memória e não importam `app.main`, `config` ou `.env`.
As validações reais foram feitas separadamente, com conexão explicitamente
conferida para o banco de testes.

### 18.2 Banco/API reais e interface publicada

Foram validados:

1. Leitura do esquema real e cópia inicial de 1.040 registros.
2. Consulta autenticada KMM e validação dos dados.
3. Refresh real em homologação: uma execução incluiu 246 movimentos; a repetição
   da mesma resposta incluiu zero e atualizou os mesmos 246 IDs.
4. Filtro diário e páginas de 100 registros.
5. Salvar uma flag, consultar o relatório, desmarcar e salvar novamente.
6. Preservação de flags após Refresh.
7. Contagens de usuários e notas preservadas durante a validação de integração.
8. Interface com Admin/Standard, restrições de Viewer e layout desktop/celular.
9. Após a configuração manual, conexão e fluxo completos na URL do Render de testes.
10. Peso total independente da página: em uma amostra de 248 registros,
    resultado de 4.231.020, igual à soma independente de todas as linhas.
11. Fonte do resumo medida no navegador: 13,8 px nas duas telas.

As quantidades acima são evidências de instantes de teste, não valores fixos
esperados na operação. O número de movimentos muda conforme a KMM é atualizada.
As seleções usadas na validação foram desmarcadas ao final. Não foi feita
atualização de movimentos no banco produtivo por esses testes.

## 19. Histórico dos commits relacionados

| Commit | Entrega |
| --- | --- |
| `5fc7932` | Menu/módulo Expedição, acesso inicial Admin e proteção no backend. |
| `ef74e5b` | Submenus Exp-PRU e Relatório-PRU. |
| `df50147` | Abertura maximizada, opção de restaurar e reabertura maximizada. |
| `9862dae` | Campos iniciais de período em Exp-PRU. |
| `0131f8e` | Estrutura visual de pesquisa, Salvar e Refresh. |
| `042027e` | Período e Pesquisar em Relatório-PRU. |
| `1ec1e1c` | Personalização de módulos de Admin comum. |
| `f0189b9` | Promoção das telas iniciais e personalização de módulos para produção. |
| `d7543a1` | Permissões independentes `exp_pru` e `relatorio_pru`. |
| `60418ac` | Promoção dos acessos individuais para produção. |
| `390ad7f` | Estrutura inicial da coluna Select, somente em homologação. |
| `148ce29` | Integração Gate/KMM, persistência das flags, Refresh, relatório e auxiliares. |
| `c31153d` | Peso total de todo o filtro em ambas as telas. |
| `0aa1ebe` | Aumento de 15% do resumo do rodapé. |

O documento é um retrato do estado acima. Ao promover ou mudar regras, atualizar
as seções de situação dos ambientes e histórico.

## 20. Próxima promoção para produção

A integração de dados continua em homologação e depende de aprovação do
proprietário. Antes da promoção:

1. Concluir a validação funcional na homologação.
2. Confirmar backups recuperáveis do banco Scanner `nfe_scanner` e do Gate
   `minasfalto_kmm_gate`.
3. Revisar diff, testes, esquema e permissões da conta de conexão Gate:
   leitura, inclusão, atualização e bloqueio necessário à transação.
4. Configurar no serviço `nfe-scanner-api` as cinco variáveis de integração.
   `KMM_GATE_DATABASE_URL` deve apontar para `minasfalto_kmm_gate`;
   manter a `DATABASE_URL` principal apontando para `nfe_scanner`.
5. Fazer o merge homologado `dev_testes → main` e acompanhar o deploy.
6. Conferir a criação de `exp_pru_selecoes` em produção e testar inicialmente
   com leituras. A execução de Refresh produtivo deve estar autorizada.
7. Sincronizar as branches após validar a publicação.

As flags de homologação não serão copiadas automaticamente. O banco original
Gate já tem seu histórico; a promoção do código não deve recarregá-lo com a
cópia de testes. A configuração do Cron Job HOP permanece separada.

### Reversão

Para interromper atualizações, configurar `KMM_GATE_ALLOW_REFRESH=false` e
reiniciar o serviço. Se necessário, reverter o código pelo fluxo do projeto.
Preservar a tabela de seleções. Reverter código não desfaz movimentos já
atualizados nem restaura automaticamente configurações e dados.

### Atualização visual de 29/12/2026

Os cabeçalhos e o conteúdo de todas as colunas de Exp-PRU e Relatório-PRU,
incluindo as caixas Select, passaram a ficar centralizados nas células.
A regra compartilhada `.expedicao-table th, .expedicao-table td`, em
`backend/panel/styles.css`, usa `text-align: center` e `vertical-align: middle`.
`backend/panel/index.html` recebeu a versão de cache `20261229-01` do CSS.
Este ajuste foi preparado para homologação, sem alterar regras, dados ou backend.

## 21. Referências complementares

- [AGENTS.md](../AGENTS.md): regras operacionais, bancos e publicação.
- [FLUXO_BRANCHES.md](../FLUXO_BRANCHES.md): fluxo das branches.
- [README.md](../README.md): visão geral do Scanner.
- [expedicao_homologacao.md](expedicao_homologacao.md): histórico das primeiras etapas.
- [expedicao_integracao_gate.md](expedicao_integracao_gate.md): guia da integração e preparação.
- [permissoes_modulos.md](permissoes_modulos.md): comportamento da gestão de módulos.
# Complemento: Excel do Relatório-PRU (29/12/2026)

O botão **Baixar Excel** fica ao lado de Pesquisar em Relatório-PRU e baixa
todas as páginas do filtro aplicado, considerando somente seleções salvas.
Se as datas forem alteradas, é necessário Pesquisar novamente para habilitar
a exportação. O arquivo mantém o instante de corte da consulta, as colunas da
tabela e os pesos na unidade original, sem conversão. Inclui uma aba Resumo
com período, referência, quantidade e peso total.

Arquivos envolvidos: `backend/app/expedicao_excel.py` (novo gerador XLSX),
`backend/app/expedicao_api.py` (GET `/expedicao/relatorio-pru/exportar/excel/`),
`backend/app/access_control.py` (download pelo módulo Relatório-PRU),
`backend/panel/index.html` (botão), `backend/panel/exp_pru.js` (filtro aplicado
e download) e `backend/tests/test_expedicao_excel.py` (testes isolados).

Não há alteração de esquema, gravação no banco ou nova variável do Render.
Viewer autorizado ao módulo também pode baixar. Identificadores são mantidos
como texto para preservar zeros e números longos; textos não viram fórmulas.
Limite de 50.000 registros por arquivo, com erro explícito acima desse limite.
Detalhes em [expedicao_integracao_gate.md](expedicao_integracao_gate.md).

## Complemento: Gate original compartilhado (29/12/2026)

O proprietário autorizou conectar homologação e produção ao banco original
`minasfalto_kmm_gate`, permitindo Refresh em ambos. Esta regra substitui a
restrição histórica descrita nas seções de implantação da cópia. A cópia no
`nfe_scanner_dev` continua disponível para testar alterações de gravação.

Alterados `backend/app/expedicao_gate.py` (origem original permitida também
para Scanner de testes) e `backend/tests/test_expedicao_integration.py`
(conexão compartilhada com Refresh ligado/desligado, SSL e rejeição de bancos
não permitidos). Não há mudança de tabelas, migração, janela de Refresh ou HOP.

A ativação exige trocar **somente** `KMM_GATE_DATABASE_URL` no Render para a
conexão do banco original e manter `KMM_GATE_ALLOW_REFRESH=true` e as variáveis
KMM. `DATABASE_URL` de cada Scanner permanece independente. Flags e auditoria
continuam separadas por ambiente; os movimentos Gate passam a ser compartilhados.
Um Refresh em testes tem efeito real na origem usada pelo Power BI.

Passo a passo, concorrência com o HOP e retorno à cópia estão documentados em
[expedicao_integracao_gate.md](expedicao_integracao_gate.md). O push de código
não altera variáveis do Render nem conecta automaticamente ao original.

## Complemento: colunas das telas PRU (29/12/2026)

Exp-PRU exibe apenas Select, Documento, Entrada na portaria, Placa, Produto,
Peso, Transportador e Entrada balança. Relatório-PRU e sua exportação Excel
usam as mesmas colunas de dados, sem Select, que permanece uma ação do Exp-PRU.
As demais colunas foram ocultadas na apresentação; banco, integração KMM,
pesquisa, totais e seleções não foram alterados.

Arquivos: `backend/panel/exp_pru.js` (lista `visibleColumns`),
`backend/panel/index.html` (cache JS `20261229-04`),
`backend/app/expedicao_excel.py` (lista `VISIBLE_COLUMNS`) e
`backend/tests/test_expedicao_excel.py` (colunas e exportação de todas as páginas).
