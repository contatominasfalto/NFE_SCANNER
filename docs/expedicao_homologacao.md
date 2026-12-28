# Expedição - etapa inicial, 28/12/2026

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
