# Módulo Meta — homologação

Implementação baseada em **Planejamento Aba Metas Painel Scanner Agera.docx**.
Escopo exclusivo do painel/backend, na branch `dev_testes`. O APK não muda.
A publicação em produção depende de nova aprovação após a homologação.

## Funcionalidades e critérios de aceitação

- O menu **Meta** fica abaixo de **Rastreabilidade**, com **Expedição** e
  **Recebimento** independentes.
- Selecionar mês e ano em **Mês de referência** e clicar em **Criar mês** gera
  todos os dias do período. Fevereiro considera os anos bissextos.
- Expedição tem as metas **A1BR** e **A2BR**.
- Recebimento tem metas **A1BR/A2BR** e ajustes **A1BR/A2BR**.
- Os valores são em **toneladas**, com até três casas decimais. A entrada aceita
  `1234,567`, `1.234,567` ou `1234.567`; a tela mostra `1.234,567`.
- Campos vazios permanecem vazios no banco; zero é um valor informado.
- Metas não podem ser negativas. Ajustes podem ser positivos ou negativos,
  permitindo correções. Ajustes e metas têm totais gerais separados, como no
  modelo do documento; ajustes não alteram implicitamente a meta.
- **Salvar metas** grava o mês completo. **Editar mês** permite alterações;
  **Cancelar edição** recupera o último salvamento. **Limpar dia** esvazia os
  campos daquele dia na edição; é necessário salvar para confirmar.
- **Meses cadastrados** lista somente os meses salvos daquela operação, do
  mais recente para o mais antigo. Selecionar um mês carrega o último estado
  salvo. Criar um período já existente abre o planejamento cadastrado.
- **Excluir mês** exige confirmação e exclui somente o mês e a operação
  selecionados. A auditoria é preservada.
- Toda criação, edição e exclusão grava **Rastreabilidade**, com usuário,
  período e valores anteriores/novos. A gravação das metas e da auditoria
  pertence à mesma transação; se a auditoria falhar, as metas não mudam.
- Dois usuários não podem sobrescrever silenciosamente a edição um do outro:
  cada gravação verifica a versão e a identidade do planejamento.
- Acesso padrão somente para Admin. Admin pode conceder **Metas** em
  **Usuários → Módulos permitidos** a Standard e Viewer. Standard autorizado
  pode operar; Viewer autorizado pode consultar, mantendo a regra geral de
  somente leitura do projeto. A restrição é verificada também nas rotas HTTP.
- Não são concedidos módulos automaticamente aos usuários existentes.

## Banco, deploy e rollback

São adicionadas duas tabelas relacionadas no banco do serviço:

| Tabela | Conteúdo |
| --- | --- |
| `metas_meses` | Operação, ano/mês único, versão, usuário e data do último salvamento |
| `metas_dias` | Data, metas A1BR/A2BR e ajustes A1BR/A2BR em `NUMERIC(15,3)` |

Separar o cabeçalho mensal dos valores diários permite períodos vazios,
unicidade, controle de versão e exclusão consistente. Não há novas colunas,
conversões, exclusões ou migração dos dados de notas, usuários ou auditoria.
As tabelas são registradas antes do `Base.metadata.create_all()` já existente
na inicialização. Repetir a inicialização preserva tabelas e registros.
`ensure_schema()` não foi alterado.

Primeira publicação exclusivamente em `nfe-scanner-dev`, cujo banco deve ser
`nfe_scanner_dev`. O `.env` local não deve ser usado para iniciar a aplicação:
ele pode apontar para produção. Os testes usam uma aplicação separada com
SQLite em memória, sem importar `app.main`, `config` ou `.env`; o bloqueio de
SQLite do backend operacional permanece intacto.

Antes de promover a produção: validar os critérios acima em homologação,
confirmar o banco de cada serviço, fazer backup de `nfe-scanner-db` e registrar
o commit aprovado. A autorização de homologação não autoriza promoção.

Rollback de código: reverter a promoção/publicação com um commit de reversão
ou voltar ao deploy anterior no Render. **Preservar as tabelas novas e seus
dados**. Voltar o código remove o acesso ao módulo, mas não apaga o planejamento.
Não executar `DROP`, apagar tabelas ou remover auditoria durante rollback.

## Verificações locais

Dependências adicionais de teste em `backend/requirements-dev.txt` (`httpx`).

```powershell
Push-Location backend
..\venv\Scripts\python.exe -B -m unittest discover -s tests -p "test_*.py"
Pop-Location
node --check backend/panel/metas.js
node --check backend/panel/app.js
```

Os testes HTTP cobrem CRUD, auditoria atômica, restauração após falha,
concorrência, duplicidade, permissões, calendários, limites e precisão decimal.
O DDL também é compilado para PostgreSQL. A validação real em PostgreSQL é
feita no serviço de homologação após o deploy, nunca usando o banco produtivo.

## Relatório Acompanhamento Recebimento — 30/11/2026

Referência: `Orientação de implementação melhoria para Codex.docx` e regras
operacionais confirmadas pelo proprietário durante o desenvolvimento.

- Acesso em **Meta → Relatório Acompanhamento Recebimento**, abaixo de Recebimento.
- Usa a mesma permissão `metas`; Admin, Standard e Viewer com esse módulo podem
  consultar. Não concede acesso a operações de escrita ou a outros módulos.
- Pelo menos um par completo de datas é obrigatório. Os pares incompletos ou
  invertidos não geram dados. Datas são inclusivas do começo ao fim do dia.
- Bip e Emissão, quando ambos preenchidos, funcionam como interseção. A referência
  das metas e dos meses é Bip; na ausência desse par, Emissão.
- A1BR = **AREIA 1 DE BRUCUTU**; A2BR = **AREIA 2 DE BRUCUTU**.
  A prévia e o mensal agrupam pelo produto em todos os locais, inclusive PRU,
  CDMA e local vazio. Não existe grupo separado A2BR PRU. Marcadores verde e
  amarelo. As consultas agregam todas as notas, sem limite de paginação.
- Meta efetiva de cada dia/unidade: `ajuste_a1br`/`ajuste_a2br` quando preenchido;
  se nulo, `meta_a1br`/`meta_a2br`. Ajuste igual a zero substitui a meta original.
  É substituição, não soma. Se ambos estiverem vazios, a meta é não informada.
- A meta diária corresponde ao dia selecionado. Para vários dias, o quadro muda
  para **Meta do período** e soma as metas efetivas dos dias selecionados.
- O acompanhamento mensal compara a meta efetiva ao realizado nas mesmas datas
  selecionadas, dividindo o intervalo por mês quando necessário. Um filtro
  secundário de datas também restringe as notas. Ambos os produtos somam todos os locais.
- Períodos atravessando meses apresentam um acompanhamento separado para cada
  mês, sem somar metas ou percentuais incompatíveis.
- Faltante é limitado a zero; acima da meta é exibido o excedente e o percentual
  real, inclusive acima de 100%. Meta zero/ausente não produz divisão por zero.
  Percentual = realizado em TON ÷ meta em TON × 100; faltante = máximo(meta −
  realizado, 0). Meta igual ao realizado resulta em 100% e faltante 0 TON,
  tanto por Bip quanto por Emissão. Metas cadastradas em TON não devem receber
  o peso em kg da tabela de notas sem conversão (1 TON = 1.000 kg).
  Metas negativas são exibidas para revisão, sem comparação percentual enganosa.
- Notas com erro são excluídas. Notas classificadas sem peso válido contam como
  notas, sem somar peso; o relatório avisa. Outros produtos não são
  classificados por aproximação e são sinalizados como fora dos dois produtos.
- Peso das notas é convertido de kg para toneladas uma única vez. Metas já
  armazenadas em toneladas não sofrem conversão. As somas usam precisão decimal.
- O horário exibido acompanha o computador do usuário na atualização. A consulta
  é automática após preencher datas válidas e a cada 30 segundos enquanto o
  relatório estiver aberto e a página visível. Pode atualizar manualmente.
- Consultas antigas são canceladas ao trocar datas/fechar a janela. Resultados
  anteriores não permanecem apresentados como se fossem dos filtros novos.
- Endpoint GET `/metas/recebimento/acompanhamento/`, sem cache, exclusivamente de
  leitura. Executa três consultas agregadas/de planejamento, independentemente
  do número de meses. Não consulta MeuDanfe, não cria tabelas, não altera notas,
  metas, permissões, auditoria ou views do Power BI.

O rollback desta melhoria pode voltar o código ao commit anterior. Não há
migração ou transformação de dados a desfazer. A promoção permanece condicionada
à validação do proprietário em homologação; o APK não é alterado.

### Conferência de junho/2026 (emissão, homologação)

A regra anterior excluía 103 notas de AREIA 1 DE BRUCUTU em PRU e separava
275 notas de AREIA 2 em PRU. A classificação por produto reconcilia os quatro
agrupamentos existentes: A1BR 1.175 notas / 40.639,160 TON; A2BR 3.574 notas /
130.125,330 TON. Total 4.749 notas / 170.764,490 TON, igual ao painel.

As metas de junho usadas no teste haviam recebido os números em kg como TON.
Após a confirmação de que a referência é sempre toneladas, o cadastro desse
mês foi corrigido pela API auditada da homologação, preservando uma cópia anterior.
Totais: A1BR 40.639,160 TON e A2BR 130.125,330 TON. Para Emissão de 01/06 a
30/06, ambos atingem 100,00% e faltante 0,000 TON. Não há conversão automática
ou alteração de escala nas metas de outros meses; cadastro, API e BI seguem em TON.
