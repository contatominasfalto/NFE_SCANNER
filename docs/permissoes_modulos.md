# Personalização de módulos por usuário

Em Gestão de usuários, clique em Editar, marque ou desmarque os módulos e salve.
A senha pode ficar em branco para ser mantida. A seleção também funciona para
Admin: o perfil define as operações e os módulos definem onde elas são permitidas.
Standard e Viewer mantêm seus limites de escrita.

As permissões são conferidas a cada requisição no servidor. Recarregar o painel
atualiza os menus. Marcar Usuários para Standard ou Viewer não concede gestão.

## Compatibilidade e proteção

- Admins existentes conservam seus acessos até uma seleção ser salva.
- A seleção explícita usa o marcador interno `!admin_modules_custom` no campo
  `users.module_access`, já existente. Ele não aparece na interface ou no contrato
  de módulos da API. Não há mudança de esquema ou atualização em massa.
- `adm` continua protegido para recuperação administrativa. As proteções de
  `BIPE` e `viewer_user` permanecem.
- Nenhuma seleção de usuários reais é alterada durante a publicação.

## Validação e reversão

Testes em SQLite isolado verificam persistência, concessão, revogação, Admin legado,
conta protegida, limites de perfil e resposta 403 da API. A conferência no navegador
inclui editar, salvar, reabrir e verificar menus e rotas permitidos.

Reverter o código restaura o acesso amplo de Admin, exceto WhatsApp. A versão
anterior ignora o marcador; uma reversão exige revisar acessos administrativos.
Nenhuma nota ou meta é alterada.
