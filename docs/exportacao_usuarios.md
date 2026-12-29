# Excel de usuários e acessos

Implementado em 29/12/2026. Em Gestão de usuários, o botão **Baixar Excel**
fica ao lado de **Usuários cadastrados**. Exporta todos os usuários, incluindo
inativos, na mesma ordem da listagem. Não há filtro de usuários nessa tela.

A aba **Usuários e acessos** contém Usuário, Perfil, Situação, Módulos permitidos
e uma coluna Sim/Não por módulo. Usa `effective_modules`: respeita permissões
personalizadas, compatibilidade das contas antigas e proteção da conta adm.
O perfil continua definindo as operações; um módulo marcado não concede edição
ao Viewer, e contas inativas continuam sem poder entrar. A aba **Resumo** contém
o instante em Brasília, totais e o critério da exportação.

GET `/faturistas/exportar/excel/` exige sessão e permissão de download do módulo
`users`. Admin, Standard e Viewer podem exportar se tiverem acesso a esse módulo.
O backend consulta somente nome, perfil, situação e módulos; não seleciona hash
de senha ou salt. Não há gravações, migração ou novas variáveis do Render.
Textos que parecem fórmulas são mantidos como texto literal no Excel.

Arquivos:

- `backend/app/users_excel.py`: consulta, geração XLSX e rota autenticada.
- `backend/app/main.py`: registro da rota.
- `backend/app/access_control.py`: permissão de download do módulo Usuários.
- `backend/panel/index.html`: botão e versões de cache.
- `backend/panel/app.js`: visibilidade, download e mensagens.
- `backend/panel/styles.css`: disposição responsiva do botão.
- `backend/tests/test_users_excel.py`: testes isolados sem banco real.

Rollback de código pode voltar ao commit anterior à funcionalidade. Como a
exportação não altera dados nem esquema, não é necessário desfazer migração.
