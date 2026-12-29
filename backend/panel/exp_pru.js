/* Integração PRU. A API decide permissões, período e instante de corte. */
(()=>{
  const pending=new Map(),views={exp:{page:1,pages:1,rows:[],total:0,weight:null},report:{page:1,pages:1,rows:[],total:0,weight:null,applied:null}};
  let active="exp",busy=false,writing=false,generation=0,searchTimer,owner=null;
  const names={id:"ID",document:"Documento",entrancegatedate:"Entrada na portaria",truck:"Placa",product:"Produto",carrier:"Transportador",receiver:"Destinatário",weight:"Peso",weighttruck:"Peso do veículo",documentweight:"Peso do documento",weightdifference:"Diferença de peso",key:"Data",rfid:"RFID",relateddocumentcodes:"Documentos relacionados",entrancegateuser:"Usuário entrada",productlot:"Lote",address:"Endereço",sequencydaygate:"Sequência do dia",owner:"Proprietário",stockchangeweight:"Peso movimento estoque",processtype:"Tipo de processo",operationauthorizeduser:"Usuário autorização",operationauthorizeddate:"Data autorização",entrancebalancedate:"Entrada balança",entranceequipment:"Equipamento entrada",entrancewasautomatic:"Entrada automática",exitbalancedate:"Saída balança",exitequipment:"Equipamento saída",exitwasautomatic:"Saída automática",ticketsweight:"Peso tickets",integrationerpdocs:"Documentos ERP",importorigin:"Origem",dockey:"Chave documento",shipment:"Remessa",hasschedule:"Agendado",schedule:"Agendamento"};
  // Pesos mantêm a unidade da KMM: não se presume kg ou TON sem contrato da origem.
  // Somente apresentacao: os demais campos continuam disponiveis na origem e pesquisa.
  const visibleColumns=["document","entrancegatedate","truck","product","weight","carrier","entrancebalancedate"];
  const writeAllowed=()=>!!getPermissions().exp_pru&&!!currentUser?.permissions?.actions?.operate;
  const prefix=()=>active==="exp"?"expPru":"reportPru";
  function formatWeight(value){
    if(value===null)return "—";
    const match=/^(-?)(\d+)(?:\.(\d+))?$/.exec(String(value));
    if(!match)return "—";
    const integer=new Intl.NumberFormat("pt-BR").format(BigInt(match[2]));
    const fraction=(match[3]||"").replace(/0+$/,"");
    const sign=match[1]&&(BigInt(match[2])!==0n||fraction)?"-":"";
    return sign+integer+(fraction?","+fraction:"");
  }
  function summary(){const view=views[active];$("pruPageSummary").textContent=`${view.total.toLocaleString("pt-BR")} registro(s) · Peso total: ${formatWeight(view.weight)}${pending.size?` · ${pending.size} alteração(ões) não salva(s)`:""}`;}
  function validateExpPeriod(){
    const start=$("expPruStartDate"),end=$("expPruEndDate");let message="";
    if(start.value&&end.value){
      const difference=(Date.parse(end.value+"T00:00:00Z")-Date.parse(start.value+"T00:00:00Z"))/86400000;
      if(difference<0)message="A data final deve ser igual ou posterior à data inicial.";
      else if(difference>1)message="No Expedição-PRU, a diferença entre as datas deve ser de no máximo 1 dia.";
    }
    for(const input of [start,end]){input.setCustomValidity(message);input.setAttribute("aria-invalid",String(!!message));}
    return message;
  }
  function status(text,error=false){$("pruStatus").textContent=text;$("pruStatus").classList.toggle("error",error);}
  function controls(){
    ["expPruStartDate","expPruEndDate","expPruSearch","reportPruStartDate","reportPruEndDate"].forEach(id=>$(id).disabled=busy);
    document.querySelectorAll('#expedicaoDialog [data-close]').forEach(button=>button.disabled=writing);
    $("expPruDiscard").hidden=!pending.size;$("expPruDiscard").disabled=busy;
    $("expPruSave").disabled=busy||!writeAllowed()||!pending.size;
    $("expPruSave").title=pending.size?`Salvar ${pending.size} alteração(ões)`:"Nenhuma alteração para salvar";
    $("expPruRefresh").disabled=busy||!writeAllowed()||!!pending.size;
    $("expPruRefresh").title=pending.size?"Salve as seleções antes de atualizar":"Atualizar movimentos desde ontem às 00:00";
    $("reportPruSearch").disabled=busy||!getPermissions().relatorio_pru;
    const applied=views.report.applied;
    const sameFilter=applied&&$("reportPruStartDate").value===applied.start&&$("reportPruEndDate").value===applied.end;
    $("reportPruExcel").disabled=busy||!getPermissions().relatorio_pru||!getPermissions().canDownload||!views.report.total||!sameFilter;
    $("reportPruExcel").title=sameFilter?"Exportar todas as páginas do filtro aplicado":"Clique em Pesquisar para aplicar as datas antes de exportar";
    $("pruPrevious").disabled=busy||views[active].page<=1;
    $("pruNext").disabled=busy||views[active].page>=views[active].pages;
    document.querySelectorAll('#expPruTableBody input[type="checkbox"]').forEach(input=>input.disabled=busy||!writeAllowed());
  }
  function format(value){
    if(value===null||value===undefined||value==="")return "—";
    const text=String(value);
    if(/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}/.test(text))return issueDate(text);
    if(/^\d{4}-\d{2}-\d{2}$/.test(text))return text.split("-").reverse().join("/");
    return text;
  }
  function render(data){
    const pre=prefix(),view=views[active];
    const cols=visibleColumns.filter(key=>data.colunas.includes(key));
    $(pre+"TableHead").innerHTML=`<tr>${active==="exp"?'<th scope="col" class="expedicao-select">Select</th>':""}${cols.map(key=>`<th scope="col">${esc(names[key]||key)}</th>`).join("")}</tr>`;
    $(pre+"TableBody").innerHTML=view.rows.map(row=>{
      const selected=pending.has(row.id)?pending.get(row.id).selecionado:row.selecionado;
      return `<tr>${active==="exp"?`<td class="expedicao-select"><input type="checkbox" name="expPruSelected" data-gate-id="${esc(row.id)}" aria-label="Selecionar documento ${esc(row.dados.document||row.id)}" ${selected?"checked":""}></td>`:""}${cols.map(key=>`<td title="${esc(format(row.dados[key]))}">${esc(format(row.dados[key]))}</td>`).join("")}</tr>`;
    }).join("");
    $(pre+"TableEmpty").hidden=!!view.rows.length;
    summary();
    $("pruPageNumber").textContent=`Página ${view.page} de ${view.pages}`;
    controls();
  }
  async function load(page=1){
    const ticket=++generation,viewName=active,pre=prefix();
    if(active==="exp"){
      const message=validateExpPeriod();
      if(message){Object.assign(views.exp,{rows:[],total:0,weight:null,page:1,pages:1});busy=false;render({colunas:[]});status(message,true);return;}
    }
    busy=true;controls();status("Consultando movimentos...");
    const params=new URLSearchParams({pagina:String(page),por_pagina:"100"});
    const start=$(pre+"StartDate").value,end=$(pre+"EndDate").value;
    if(start)params.set("data_inicial",start);if(end)params.set("data_final",end);
    if(active==="exp"&&$("expPruSearch").value.trim())params.set("busca",$("expPruSearch").value.trim());
    try{
      const data=await api(`/expedicao/${viewName==="exp"?"exp-pru":"relatorio-pru"}/movimentos/?${params}`,{cache:"no-store"});
      if(ticket!==generation)return;
      if(page>data.paginas){busy=false;return load(data.paginas);}
      Object.assign(views[viewName],{rows:data.itens,total:data.total,weight:data.peso_total??null,page:data.pagina,pages:data.paginas});
      if(!start)$(pre+"StartDate").value=data.inicio.slice(0,10);
      if(!end)$(pre+"EndDate").value=data.fim.slice(0,10);
      if(viewName==="report")views.report.applied={start:$(pre+"StartDate").value,end:$(pre+"EndDate").value,reference:data.referencia};
      render(data);status(`Entrada na portaria: ${format(data.inicio)} até ${format(data.fim)} · horário de Brasília${pending.size?" · Há seleções aguardando Salvar.":""}`);
    }catch(error){
      if(ticket!==generation)return;
      // Não deixar linhas antigas aparentarem pertencer ao novo período.
      Object.assign(views[viewName],{rows:[],total:0,weight:null,page:1,pages:1});
      if(viewName==="report")views.report.applied=null;
      render({colunas:[]});status(error.message,true);
    }finally{if(ticket===generation){busy=false;controls();}}
  }
  $("expPruTableBody").addEventListener("change",event=>{
    const input=event.target.closest('input[data-gate-id]');if(!input||!writeAllowed())return;
    const row=views.exp.rows.find(item=>item.id===input.dataset.gateId);if(!row)return;
    const original=pending.get(row.id);
    if(input.checked===row.selecionado)pending.delete(row.id);
    else pending.set(row.id,{id:row.id,selecionado:input.checked,versao:original?.versao??row.versao});
    controls();summary();
  });
  $("expPruSave").onclick=async()=>{
    if(busy||!writeAllowed()||!pending.size)return;
    writing=true;busy=true;controls();status("Salvando seleções...");
    try{
      const changes=[...pending.values()];
      // A API limita o lote para manter o salvamento atomico, sem partes silenciosas.
      if(changes.length>500)throw new Error("Salve no máximo 500 seleções por vez.");
      await api("/expedicao/exp-pru/selecoes/",{method:"PUT",headers:{"Content-Type":"application/json"},body:JSON.stringify({alteracoes:changes})});
      pending.clear();toast("Seleções salvas para Relatório-PRU.");busy=false;await load(views.exp.page);
    }catch(error){status(error.message,true);}finally{writing=false;busy=false;controls();}
  };
  $("expPruDiscard").onclick=()=>{if(!busy){pending.clear();load(views.exp.page);}};
  $("expPruRefresh").onclick=async()=>{
    if(busy||!writeAllowed()||pending.size)return;
    writing=true;busy=true;controls();status("Consultando a KMM e atualizando os movimentos...");
    try{
      const result=await api("/expedicao/exp-pru/refresh/",{method:"POST"});
      const message=`Refresh: ${result.inseridos} incluído(s), ${result.atualizados} atualizado(s).`;
      busy=false;await load(views.exp.page);status(`${message} Janela: ${format(result.inicio)} até ${format(result.fim)} (Brasília).${result.aviso?" "+result.aviso:""}`,!!result.aviso);
    }catch(error){status(error.message,true);}finally{writing=false;busy=false;controls();}
  };
  $("expPruSearch").addEventListener("input",()=>{clearTimeout(searchTimer);searchTimer=setTimeout(()=>{if(!busy&&active==="exp")load();},500);});
  ["expPruStartDate","expPruEndDate"].forEach(id=>$(id).addEventListener("change",()=>{if(!busy&&active==="exp")load();}));
  $("reportPruSearch").onclick=()=>{if(!busy&&active==="report")load();};
  ["reportPruStartDate","reportPruEndDate"].forEach(id=>$(id).addEventListener("input",controls));
  $("reportPruExcel").onclick=async()=>{
    if($("reportPruExcel").disabled||active!=="report")return;
    const filter={...views.report.applied};busy=true;controls();status("Preparando Excel de todas as páginas...");
    try{
      const params=new URLSearchParams({data_inicial:filter.start,data_final:filter.end,referencia:filter.reference});
      const response=await api(`/expedicao/relatorio-pru/exportar/excel/?${params}`,{cache:"no-store"});
      const url=URL.createObjectURL(await response.blob()),link=document.createElement("a");
      link.href=url;link.download=`relatorio_pru_${filter.start}_${filter.end}.xlsx`;document.body.appendChild(link);link.click();link.remove();setTimeout(()=>URL.revokeObjectURL(url),1000);
      status("Excel gerado com todas as páginas do filtro aplicado e as seleções salvas.");
    }catch(error){status(error.message,true);}finally{busy=false;controls();}
  };
  $("pruPrevious").onclick=()=>{if(!busy)load(views[active].page-1);};
  $("pruNext").onclick=()=>{if(!busy)load(views[active].page+1);};
  $("expedicaoDialog").addEventListener("cancel",event=>{if(writing)event.preventDefault();});
  window.addEventListener("beforeunload",event=>{if(pending.size){event.preventDefault();event.returnValue="";}});
  $("logoutButton").addEventListener("click",()=>{pending.clear();generation++;});
  window.Pru={open(isExp){if(owner!==currentUser?.username){pending.clear();owner=currentUser?.username;}active=isExp?"exp":"report";controls();return load();}};
})();
