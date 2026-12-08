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
- Todos os campos de metas e ajustes recebem **kg inteiros**, no formato da
  coluna Quantidade do painel, sem separador de milhar. Ex.: `37130` salva
  `37.130` TON e reabre como `37130` kg. Totais da tabela também são em kg.
  Banco, API, relatorio e Power BI continuam em TON. Nenhum dado antigo é
  convertido no banco. Quantidades fracionárias em kg são rejeitadas sem
  arredondamento, respeitando a precisão atual de 0,001 TON (= 1 kg).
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

## Relatório WhatsApp / Acompanhamento Recebimento

- Botão **Relatório WhatsApp** no topo, imediatamente antes de **Gerar XML**.
  Abre o modal, consulta o dia e copia somente o relatório como PNG. Depois,
  usar **Ctrl+V** no WhatsApp. Não envia mensagens automaticamente.
- **Copiar imagem** no modal repete a cópia sem mudar a referência ou consultar
  os dados novamente. Se o navegador bloquear, permitir a área de transferência
  e clicar nesse botão. Usar navegador com Clipboard API e HTTPS (Edge/Chrome).
- Acesso ao acompanhamento somente pelo botão **Relatório WhatsApp** do painel.
  O submenu Meta possui apenas Expedição e Recebimento. O botão exige permissão
  `whatsapp_report`, independente de `metas`; Admin, Standard e Viewer com o
  módulo podem consultar/copiar, sem escrita.
- Referência fixa: instante do clique convertido para **America/Sao_Paulo**.
  Notas consideradas por **data/hora do Bip**, de 00:00 até esse instante,
  inclusive. A prévia e a imagem copiada mostram "Bip de 00:00 a HH:mm", usando
  o instante do clique. A linha "Hora que gerou relatório" foi removida.
  Emissão e filtros da tabela principal não interferem no relatório.
- Removidos os quatro campos de datas, Atualizar, Limpar filtros, interseção
  com Emissão, intervalos de vários dias/meses e atualização a cada 30 s
  deste relatório. Os filtros e a atualização da tabela principal permanecem.
- Prévia e acompanhamento usam o realizado do **dia**, comparado à meta desse
  mesmo dia. O nome do mês apenas identifica o planejamento ao qual o dia pertence.
- A1BR = **AREIA 1 DE BRUCUTU**; A2BR = **AREIA 2 DE BRUCUTU**, separado por setor conforme abaixo.
  A prévia separa A2BR (somente CDMA) e A2BR PRU (somente PRU).
  A1BR mantém todos os locais. A2BR em local vazio ou desconhecido gera aviso.
  Sem aproximação com materiais diferentes. A comparação com a meta A2BR
  soma CDMA + PRU uma vez, sem duplicar a meta existente.
- Valores em **toneladas**. Peso das notas convertido de kg uma única vez.
  Na API/banco, metas já são TON: o relatório não as converte novamente.
  A tabela recebe kg e converte para TON somente ao salvar.
- Ajuste preenchido substitui a meta original; nulo usa a original; zero é
  respeitado. Meta ausente/zero não gera divisão por zero. Meta negativa é
  sinalizada, sem percentual enganoso.
- Percentual = realizado / meta * 100; faltante = máximo(meta - realizado, 0).
  Acima de 100% mostra excedente; valores iguais mostram 100% e faltante zero.
- Notas com erro são excluídas. Peso inválido não soma TON, mantendo contagem
  de notas classificadas e aviso. Outros produtos geram aviso.
- GET `/metas/recebimento/acompanhamento/?referencia_em=<ISO com fuso>`.
  Sem parâmetro, utiliza o instante atual do servidor. Datas manuais antigas
  são rejeitadas; resposta sem cache. Duas consultas agregadas, somente leitura.
- Imagem gerada localmente com **html2canvas 1.4.1**, pacote npm oficial,
  MIT, em `backend/panel/vendor/`, com licença preservada. Sem serviço externo
  para captura. Captura completa mesmo com rolagem/celular, excluindo painel
  de fundo, controles e mensagens de cópia. Não pede captura de tela do usuário.

Não há migração nem modificação de dados/metas/BI. Rollback por código.
Publicação somente na dev_testes; produção aguarda validação do proprietário.

## Módulo independente Relatório WhatsApp

A opção aparece ao lado de Metas na Gestão de Usuários e começa marcada para
Admin, Standard e Viewer. Contas existentes também recebem acesso inicial, sem
alterar os outros módulos ou gravar atualizações em massa no banco. O novo módulo
pode ser desmarcado inclusive para administradores editáveis; contas protegidas
e demais poderes de Admin continuam com as proteções existentes.

O codigo `whatsapp_report` controla o botao, o JavaScript e a rota GET
`/metas/recebimento/acompanhamento/`. Metas continua controlando seu proprio CRUD.
Sem WhatsApp, a API responde 403 mesmo que Metas esteja habilitado. Sem Metas,
WhatsApp habilitado permite apenas o relatorio, sem acesso ao planejamento.

Compatibilidade: listas antigas em `users.module_access` recebem WhatsApp por
padrao. Ao salvar uma selecao sem esse modulo, `serialize_modules` registra o
marcador interno `!whatsapp_report`; ao reabilitar, remove o marcador. Assim,
reiniciar o servico nao restaura um acesso desmarcado. O marcador nao integra
as opcoes publicas nem a resposta de permissoes. Sem nova coluna, migracao,
SQL direto ou mudanca em `ensure_schema()`. JSON invalido falha sem permissoes.

### Ajustes de 01/12/2026 em homologa??o

Logo oficial existente em `backend/panel/logo.jpg` no cabe?alho responsivo do
relat?rio, inclu?da tamb?m no PNG. A captura aguarda o carregamento da imagem.
Pr?via com A1BR, A2BR (CDMA) e A2BR PRU, com marcadores verde, amarelo e azul.
Sem altera??es de esquema, dados, metas cadastradas, permiss?o ou APK.

### Total do dia na prévia

Linha abaixo dos três grupos com contagem de notas e toneladas. A API calcula
`total_dia` usando os COUNT/SUM da consulta agregada no banco, de 00:00 até o
instante do clique, sem paginação nem soma de valores arredondados na tela.
Inclui notas sem erro de todos os produtos/locais; fora dos grupos há aviso de
que também participam do total. Notas com peso inválido contam, sem somar peso.
Sem notas, retorna 0 notas / 0,000 TON. O total também faz parte do PNG copiado.
Sem nova consulta SQL, migração, escrita ou mudança de permissão.

### Meta dia: realizado, saldo e total

O backend retorna `realizado_ton` e `saldo_ton` para A1BR/A2BR no quadro Meta dia.
A1BR considera todos os locais; A2BR soma CDMA + PRU. Saldo = realizado do
dia − meta efetiva: positivo acima da meta, zero na meta e negativo abaixo. Sem meta,
saldo nulo. Ajuste preenchido substitui a meta original, inclusive zero.
Total de metas soma as duas metas efetivas informadas, sem somar meta e ajuste
duas vezes. Se nenhuma existir, total não informado; se faltar uma, mostra total
parcial. A informação aparece junto aos detalhes de cada material e no PNG.
Sem nova consulta SQL, migração ou escrita de dados.

### Total do acompanhamento e unidades (02/12/2026)

O acompanhamento inclui total de realizado / meta, saldo (realizado menos meta)
e percentual ponderado: soma do realizado / soma das metas vezes 100. Considera
A1BR + A2BR (CDMA + PRU), sem duplicar a meta A2BR. Sem as duas metas, a soma
informada fica identificada como parcial e não calcula saldo nem percentual
global. Meta zero não permite divisão; ajustes negativos também não geram
comparação global. A referência continua sendo o dia do Bip até o clique.

Cadastro das metas permanece em kg inteiros, convertido uma única vez para TON
na API/armazenamento existente. Notas são agregadas no banco em kg com seis
casas decimais e convertidas uma vez por 1000 para TON com até nove casas.
Todos os quadros usam essa mesma precisão, preservando frações de kg; a tela
mostra pelo menos três casas e conserva casas adicionais quando necessárias.
O formatador decimal evita converter pesos para Number no navegador. Percentuais
usam Decimal no servidor e arredondamento a duas casas após a divisão.

O total da prévia inclui todos os produtos válidos do dia; o acompanhamento
compara apenas os materiais das metas, conforme identificação junto ao total.
Sem alteração de banco, migração ou recálculo de metas existentes.


### Correcao do acumulado mensal (02/12/2026)

Substitui a regra diaria do quadro Acompanhamento mes descrita anteriormente.
Previa e Meta dia permanecem diarios. O Acompanhamento mes consulta o realizado
por Bip desde o primeiro dia do mes (00:00) ate o instante do clique, em Brasilia.
Compara com a soma das metas efetivas de todos os dias do mes completo, incluindo
planejamento futuro; ajuste preenchido substitui a meta original, inclusive zero.
Dias sem meta permanecem identificados. Nao mistura meses, data de emissao ou
notas posteriores ao clique. A2BR mensal soma CDMA + PRU sem duplicar metas.
Total, saldo, faltante e percentual mensal usam exclusivamente esses valores
mensais. O total diario e os saldos de Meta dia nao recebem notas de outros dias.
Tres SELECTs agregados/de metas, nenhuma escrita, migracao ou alteracao de unidade.

### Imagem compacta do WhatsApp (02/12/2026)

A copia automatica e o botao Copiar imagem usam o modal compacto com largura
de 1200 px e altura ajustada ao conteudo, renderizado em escala 2 para nitidez.
Captura somente o modal, sem sombra ou margens externas. Mantem logo, tres
quadros completos, totais, avisos e referencia. Botoes, status da copia e criterios
continuam fora do PNG. O clone recebe o formato compacto mesmo quando a tela
esta maximizada ou em celular; a visualizacao aberta nao muda durante a copia.
Sem alteracao de calculos, consultas, dados ou permissoes.

### Cadastro em toneladas (02/12/2026)

Substitui a entrada em kg descrita anteriormente: Expedição e Recebimento,
incluindo ajustes, edição e totais, passam a trabalhar diretamente em TON.
Digitar 80 envia 80.000 TON; 37,130 ou 37.130 envia 37.130 TON. A vírgula é
decimal; pontos de milhar só são aceitos junto da vírgula (1.234,567 TON).
Valores com mais de três casas são rejeitados, sem arredondamento silencioso.
Somas usam inteiros de milésimos de TON (BigInt), inclusive ajustes negativos.

API, banco, auditoria e views Power BI já usam TON e não recebem mudança de
escala. Metas antigas de 80 TON continuam sendo 80 TON ao abrir e salvar.
Notas permanecem em kg e são divididas por 1000 uma única vez no relatório;
metas em TON não são divididas novamente. Nenhuma migração ou atualização de
dados existentes. O rótulo Volume Pendente continua mostrando a soma das metas
diárias, conforme mudança apenas de nomenclatura solicitada anteriormente.

### Duas casas decimais na apresentação (02/12/2026)

Substitui a formatação anterior de três casas: cadastro e totais de Recebimento
e Expedição usam xx.xxx,xx TON. Digitar 80000 mostra 80.000,00 TON após Tab.
Entradas novas aceitam até duas casas; mais casas exigem correção explícita.
No relatório WhatsApp, pesos usam até duas casas sem zeros finais: 80.000 TON,
70,18 TON e 35,9 TON. Arredondamento decimal HALF_UP somente na apresentação;
somas, saldos, percentuais e respostas da API mantêm a precisão anterior.
Por isso, somar valores visuais arredondados pode diferir em 0,01 do total,
que é arredondado apenas após a soma exata. Percentuais mantêm duas casas.
Metas antigas com terceira casa mantêm o valor original quando o campo não
é alterado, inclusive ao salvar outros campos. Nenhuma migração ou reescala.


### Meta dia como volume pendente e visibilidade (02/12/2026)

Substitui a regra anterior da linha Volume Pendente: cada material no quadro
Meta dia mostra pendente_ton = meta efetiva do dia menos realizado do dia.
Total_pendente_dia soma esses saldos dos materiais com meta conhecida; se nao
houver metas, retorna null. Ajuste preenchido substitui a meta original, zero
continua informado. A2BR soma CDMA + PRU; kg das notas sao divididos uma unica
vez por 1000. Negativo indica realizacao acima da meta, sem truncar a zero.
Campos antigos total_meta_dia e saldo_ton continuam disponiveis na API para
compatibilidade; nao mudam o sinal nem a escala. Mensal continua acumulado do
mes versus metas do mes completo. Sem alteracao de banco ou dados existentes.

O painel oculta valores nulos ou exibidos como zero nos tres quadros, incluindo
linhas de totais vazias. Na previa, uma nota com peso zero/invalido ainda exibe
a contagem positiva, sem imprimir 0 TON. No mensal, realizado sem meta aparece
sozinho, e meta sem realizado tambem, identificados pelo rotulo. Percentual
nulo/zero e faltante zero nao aparecem. Todos os filtros de visibilidade sao
apenas apresentacao; calculos da API preservam precisao integral e dados.

### Referência mensal: somente Meta Recebimento (02/12/2026)

No Acompanhamento mês, somar exclusivamente meta_a1br e meta_a2br do mês
completo, separadamente por material. Não usar ajuste_a1br/ajuste_a2br, mesmo
quando a meta original estiver vazia ou zero. Total mensal, faltante, excedente
e percentual usam essa referência original. Ajuste negativo não invalida a
meta mensal original; metadados mensais não contabilizam ajustes aplicados.
Meta dia mantém ajuste preenchido como referência, ou meta original quando
vazio, menos realizado diário. Prévia, conversão kg/TON, período por Bip,
visibilidade e dados cadastrados permanecem preservados. Sem migração.

### Meta dia: meta e pendente em duas linhas (02/12/2026)

Meta diária efetiva aparece ao lado do material, em destaque e com duas casas
decimais (TON). Abaixo, Pendente em vermelho mostra meta menos realizado em TON,
mantendo a regra de até duas casas sem zeros finais. Volume Pendente mantém a
soma dos pendentes. Valores zero/nulos ficam ocultos individualmente: uma meta
positiva já atingida continua visível, sem imprimir pendente zero. Mesmo formato
no modal compacto e no PNG. Sem alteração de consultas ou cálculos.

### Imagem vertical para WhatsApp (03/12/2026)

Somente a imagem copiada usa um clone com 560 px de largura, altura automática
e escala 2 (PNG com 1120 px de largura). Prévia, Meta dia e Acompanhamento mês
ficam empilhados nessa ordem. Valores usam fonte de 24 px, cabeçalho compacto,
totais destacados e espaçamentos reduzidos. Mantém dados, logo, referência,
avisos e cálculos; controles e critérios continuam fora da captura.
O painel não recebe a classe receiving-whatsapp, aplicada apenas ao clone do
html2canvas. Tanto a cópia automática quanto Copiar imagem usam esse formato,
independentemente da largura da tela ou maximização. Sem margens externas,
cortes por altura ou mudança de banco. A legibilidade final na conversa deve
ser validada pelo usuário no WhatsApp, cuja prévia depende do aplicativo.

### Prévia na região central da imagem (03/12/2026)

Somente no clone copiado, a ordem passa a ser Meta dia, Prévia do Recebimento
e Acompanhamento mês. Isso leva a Prévia à região central ocupada anteriormente
pela Meta dia, para favorecer o recorte observado pelo usuário na miniatura.
Não define uma miniatura personalizada no WhatsApp: o recorte final depende
do cliente e deve ser validado no aplicativo. O painel mantém sua ordem original,
e os dados e cálculos não mudam. Nenhuma margem artificial foi acrescentada.

### Ordem vertical padronizada (03/12/2026)

Substitui a ordem anterior: a imagem vertical mantém Prévia do Recebimento,
Meta dia e Acompanhamento mês, nessa sequência, igual ao painel. Removida
somente a troca dos quadros no clone; fontes, captura, dados e cálculos
permanecem preservados. O WhatsApp continua definindo o recorte da miniatura.

### Saldo realizado menos meta e Meta Batida (07/12/2026)

Substitui o sinal anterior: pendente_ton = realizado diário menos meta efetiva
diária, igual a saldo_ton. Abaixo da meta é negativo; acima é positivo.
meta_batida é calculado com Decimal antes da formatação: meta conhecida e não
negativa, realizado maior ou igual à meta. O material mostra Pendente com o
saldo enquanto estiver abaixo; ao atingir, mostra Meta Batida com o realizado
total (igual à meta na igualdade, crescente depois), em verde.

O total soma os saldos dos materiais com meta informada. Quando essa soma
atinge zero, meta_dia_batida ativa Saldo além da Meta, mostrando explicitamente
0 TON; acima, mostra o excedente positivo. Antes, mantém Volume Pendente com
saldo negativo. A comparação do total é agregada: um material pode compensar
o outro. Materiais sem meta não são tratados como meta zero; metas negativas
não recebem status de atingidas. Metas zero preenchidas são respeitadas.
Demais valores zerados/nulos continuam ocultos. Referência mensal, conversão
kg/TON, precisão, permissões e dados existentes permanecem preservados.
Sem alterações de esquema, migrações ou escrita nas consultas do relatório.


## 07/12/2026 - pendente e excedente diario

As linhas individuais de Pendente/Meta Batida ficam ocultas, com codigo preservado. O total usa meta efetiva menos realizado dos materiais com meta: Volume Pendente positivo abaixo da meta; Saldo além da Meta com excedente positivo acima, e zero na igualdade. Os calculos continuam em Decimal e TON; saldo_ton permanece realizado menos meta para compatibilidade. Comparacao mensal inalterada. Sem migracao de banco.

## 08/12/2026 - Volume Pendente fixo no quadro Meta dia

O total mantém sempre o título Volume Pendente. Usa total_pendente_dia,
calculado no backend como meta menos realizado, limitado a zero: ao atingir
ou ultrapassar a meta, exibe 0 TON. O excedente continua disponível na API
por compatibilidade, mas não é apresentado nesse quadro. Sem mudança de
banco, unidades, comparação mensal ou dados cadastrados.
