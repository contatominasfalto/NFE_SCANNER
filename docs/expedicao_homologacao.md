# Expedição - etapa inicial, 28/12/2026

- Novo menu Expedição abaixo de Meta e antes de Swagger API.
- Módulo independente `expedicao`, separado das metas de expedição.
- Perfil Admin (incluindo adm) recebe acesso por padrão, mantendo os privilégios administrativos existentes. Standard, Viewer e BIPE não recebem o novo acesso automaticamente.
- Gestão de Usuários permite selecionar Expedição ao cadastrar ou editar outros usuários; a permissão fica persistida no campo de módulos já existente.
- A entrada `GET /expedicao/` exige sessão e autorização no servidor. A tela inicial apresenta o módulo, sem novas operações de negócio nesta etapa.
- Sem alterações de esquema, migrações, notas, metas ou contas protegidas.

Validações: perfis padrão e listas antigas de módulos, concessão/revogação independente de Metas, bloqueio no backend e no frontend, persistência no cadastro/edição, ordem do menu e layout desktop/celular. Testes usam banco isolado em memória, sem importar app.main ou carregar .env. Publicação inicial somente em dev_testes.
