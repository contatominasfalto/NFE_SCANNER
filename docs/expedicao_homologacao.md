# Expedição - etapa inicial, 28/12/2026

## Integração atual

A estrutura visual descrita no histórico abaixo foi substituída pela integração
real. Consulte [expedicao_integracao_gate.md](expedicao_integracao_gate.md) para
as regras atuais de listagem, seleção, Salvar, Refresh, bancos e configuração.
As linhas agora são geradas com os dados da origem, sem template de demonstração.

## Histórico: estrutura da coluna Select

Exp-PRU apresenta uma tabela com a primeira coluna **Select**. O template
`expPruRowTemplate` contém a caixa de seleção individual para cada futura linha,
com identificação acessível, foco por teclado e destaque da linha marcada.
A tabela inicia vazia: não são criados registros de demonstração.

Esta etapa monta somente a estrutura visual. A origem dos registros, sua chave
única e a persistência da seleção serão definidas com a tabela de origem.
O envio/remoção no Relatório-PRU e a integração de Refresh com API/UPDATE serão
implementados nessa etapa posterior. Salvar, Refresh e Pesquisar do relatório
continuam desabilitados. Não há SQL, alteração de banco ou armazenamento local.

## Atualização: permissões independentes por submenu

A Gestão de usuários oferece **Expedição/Exp-PRU** (`exp_pru`) e
**Expedição/Relatório-PRU** (`relatorio_pru`) no lugar da seleção única.
Cada seleção controla seu submenu e sua rota autenticada:
`/expedicao/exp-pru/` e `/expedicao/relatorio-pru/`.
O menu pai aparece se pelo menos um estiver autorizado. Sem nenhum, fica oculto.

Listas antigas contendo `expedicao` são interpretadas como acesso aos dois,
sem alterar os registros existentes. Ao salvar a edição, são gravadas somente
as permissões individuais escolhidas. Admin continua com ambos por padrão,
respeitando a seleção personalizada e a proteção de `adm`.

Sem migração de banco ou alteração nas regras e campos das telas PRU.
Esta atualização será homologada antes da promoção para produção.

## Histórico da montagem inicial

- Novo menu Expedição abaixo de Meta e antes de Swagger API.
- Módulo independente `expedicao`, separado das metas de expedição.
- Perfil Admin (incluindo adm) recebe acesso por padrão, mantendo os privilégios administrativos existentes. Standard, Viewer e BIPE não recebem o novo acesso automaticamente.
- Gestão de Usuários permite selecionar Expedição ao cadastrar ou editar outros usuários; a permissão fica persistida no campo de módulos já existente.
- A entrada `GET /expedicao/` exige sessão e autorização no servidor. A tela inicial apresenta o módulo, sem novas operações de negócio nesta etapa.
- Sem alterações de esquema, migrações, notas, metas ou contas protegidas.

Validações: perfis padrão e listas antigas de módulos, concessão/revogação independente de Metas, bloqueio no backend e no frontend, persistência no cadastro/edição, ordem do menu e layout desktop/celular. Testes usam banco isolado em memória, sem importar app.main ou carregar .env. Publicação inicial somente em dev_testes.

## Submenus

Expedição passa a ser um grupo expansível, seguindo o padrão de Meta e Relatórios.
Contém Exp-PRU e Relatório-PRU, nessa ordem. Ambos compartilham a permissão
expedicao e abrem suas telas iniciais identificadas pelo nome da área. Esta
etapa organiza a navegação, sem adicionar operações ou relatórios de negócio.

As duas telas sempre abrem maximizadas ao clicar nos submenus, mesmo após
restaurar e fechar anteriormente. O botão do cabeçalho alterna entre a tela
maximizada e a janela restaurada, seguindo o padrão dos demais módulos.

Exp-PRU inclui Data inicial e Data final logo abaixo do cabeçalho, com campos
de calendário no padrão visual do painel. Nesta etapa são apenas campos
visuais: sem valores padrão, filtros, consultas, validação de intervalo ou
gravação. Não aparecem em Relatório-PRU.

A barra de Exp-PRU também contém Pesquisar, Salvar e Refresh, conforme a
montagem visual solicitada. A pesquisa permanece apenas como campo de entrada
enquanto não há tabela/colunas/fonte de dados definidas. Salvar e Refresh
ficam desabilitados, com indicação de ausência de alterações/dados; nenhuma
gravação ou consulta fictícia é executada. A ligação desses controles às
operações da tabela depende da definição das próximas etapas.

Relatório-PRU também possui Data inicial, Data final e botão Pesquisar,
com valores de datas independentes de Exp-PRU. Conforme confirmação do
proprietário, esta etapa é somente montagem visual: Pesquisar permanece
desabilitado, sem consulta, validação de período ou regras de negócio.
