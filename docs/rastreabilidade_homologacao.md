# Rastreabilidade - homologação 23/12/2026

- A janela abre maximizada e o botão do cabeçalho alterna entre maximizada e restaurada.
- Todo o histórico pode ser consultado, sem o antigo corte dos 300 últimos eventos.
- Paginação no servidor, com 50, 100, 200 ou 500 eventos por página e navegação primeira/anterior/próxima/última.
- Pesquisa por usuário, ação, área, entidade, ID do registro/evento, descrição, detalhes e data. Aceita data DD/MM/AAAA e texto parcial; `%`, `_` e barra invertida são caracteres literais.
- Excel inclui todos os eventos da pesquisa, inclusive os de outras páginas.
- Cada consulta fixa o maior ID disponível para evitar deslocamentos causados por novos eventos. Pesquisar, limpar, atualizar ou reabrir renova essa referência.

Nova rota de leitura: `GET /auditoria/pagina/`, com `pagina`, `por_pagina`, `busca` e `ate_id`. Retorna itens, total, página, tamanho, número de páginas e referência. Exige sessão e módulo audit; não usa cache. A rota legada `/auditoria/` continua compatível.

Sem migrações, novas tabelas, índices ou alterações nos registros. Testes locais usam SQLite em memória, sem importar app.main ou carregar .env. Testados histórico além de 300 eventos, pesquisa antiga, ordenação estável, permissões, limites, referência fixa, navegação e exportação completa/filtrada, erros, conteúdo HTML escapado e layout desktop/celular.

Publicação autorizada somente em dev_testes. Produção depende da validação do proprietário.
