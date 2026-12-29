-- Correcao executada em 29/12/2026, apos autorizacao explicita do proprietario.
-- Banco: minasfalto_kmm_gate. Executar como proprietario da tabela.
-- Diagnostico: kmm_gate_loader possui SELECT, INSERT e DELETE, mas nao UPDATE.
-- Escopo: somente UPDATE na tabela usada pelo Refresh; sem ALTER ou DML.
-- Simulacao do GRANT revertida primeiro; concessao confirmada depois.
-- Validacao: Refresh real com 432 movimentos KMM em transacao revertida:
-- 224 inclusoes e 208 atualizacoes simuladas; 1.251 linhas antes e depois.
-- Nenhuma alteracao de movimentos foi confirmada nessa validacao.

BEGIN;
GRANT UPDATE ON TABLE public.kmm_gate_report TO kmm_gate_loader;
SELECT has_table_privilege(
    'kmm_gate_loader', 'public.kmm_gate_report', 'UPDATE'
) AS update_permitido;
COMMIT;

-- Rollback da permissao, se necessario e autorizado:
-- REVOKE UPDATE ON TABLE public.kmm_gate_report FROM kmm_gate_loader;
-- O rollback nao desfaz atualizacoes de dados feitas por Refresh posteriores.
