const $=id=>document.getElementById(id);let notes=[],faturistas=[],filtered=[],auditLogs=[],refreshing=false,filterProcessing=false,searchTimer=null,confirmCallback=null,pendingDeleteId=null,currentUser=null,tablePage=1,tablePageSize=100,tmeChart=null,tmacChart=null,tmacDetailChart=null;const throughputCharts={};
const SHOW_USER_FILTER=false;
const PROFILE_DEFAULT_MODULES={admin:["notes","reports","tme","tmac","tphb","tphe","users","audit","swagger","metas","whatsapp_report"],user:["notes","reports","tphb","tphe","whatsapp_report"],viewer:["notes","reports","tme","tmac","tphb","tphe","whatsapp_report"]};
const PROFILE_NAMES={admin:"Admin",user:"Standard",viewer:"Viewer"};
const fields=["numero_nf","serie","data_emissao","cnpj_fornecedor","nome_fornecedor","valor_total","chave_acesso","local","produto","quantidade","transportador","faturista","lider_operacional","observacao"];
const money=v=>new Intl.NumberFormat("pt-BR",{style:"currency",currency:"BRL"}).format(v||0);
const issueDate=v=>{if(!v)return"—";const m=String(v).match(/^(\d{4})-(\d{2})-(\d{2})(?:[T\s](\d{2}):(\d{2})(?::(\d{2}))?)?/);if(!m)return date(v);const time=m[4]?`, ${m[4]}:${m[5]}:${m[6]||"00"}`:"";return`${m[3]}/${m[2]}/${m[1]}${time}`};
const date=v=>v?new Date(v).toLocaleString("pt-BR"):"—";const dateKey=v=>{if(!v)return"";const d=new Date(v);if(Number.isNaN(d.getTime()))return"";return`${d.getFullYear()}-${String(d.getMonth()+1).padStart(2,"0")}-${String(d.getDate()).padStart(2,"0")}`};const localDateKey=d=>`${d.getFullYear()}-${String(d.getMonth()+1).padStart(2,"0")}-${String(d.getDate()).padStart(2,"0")}`;const esc=v=>String(v??"").replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#039;"}[c]));
async function api(path,options={}){options.credentials="include";const r=await fetch(path,options);if(!r.ok){let m=`Erro ${r.status}`;try{m=(await r.json()).detail||m}catch{}throw new Error(m)}return r.headers.get("content-type")?.includes("json")?r.json():r}
function toast(message,error=false){const el=$("toast");el.textContent=message;el.className=error?"show error":"show";setTimeout(()=>el.className="",3200)}
const delay=milliseconds=>new Promise(resolve=>setTimeout(resolve,milliseconds));
function setFilterProcessing(active,message="Aguarde enquanto os dados do período selecionado são preparados."){const overlay=$("filterProcessingOverlay");if(!overlay)return;filterProcessing=active;overlay.hidden=!active;overlay.setAttribute("aria-hidden",String(!active));$("filterProcessingMessage").textContent=message;document.body.classList.toggle("filter-processing",active);document.querySelector("main")?.toggleAttribute("inert",active);document.querySelector(".sidebar")?.toggleAttribute("inert",active)}
async function processDateFilters(reloadFromServer){if(filterProcessing)return;const bipRange=getDateRange("bipStartDateFilter","bipEndDateFilter","Bip"),issueRange=getDateRange("issueStartDateFilter","issueEndDateFilter","Emissao");if(bipRange===false||issueRange===false)return;const started=Date.now(),message=reloadFromServer?"Consultando as notas e aplicando o período de Bip selecionado.":"Aplicando o período de Emissão sobre as notas carregadas.";setFilterProcessing(true,message);try{while(refreshing)await delay(80);await delay(40);if(reloadFromServer)await loadAll(true);else applyFilters();const remaining=450-(Date.now()-started);if(remaining>0)await delay(remaining)}catch(error){toast(error.message||"Não foi possível aplicar o filtro.",true)}finally{setFilterProcessing(false)}}
function scheduleGlobalSearch(wait=700){clearTimeout(searchTimer);searchTimer=setTimeout(()=>processGlobalSearch(),wait)}
async function processGlobalSearch(){if(filterProcessing){scheduleGlobalSearch(200);return}if(refreshing){scheduleGlobalSearch(150);return}const requestedQuery=$("searchInput").value.trim();await loadAll(true);if($("searchInput").value.trim()!==requestedQuery)scheduleGlobalSearch(0)}
function showLogin(message){$("loginError").textContent=message||"";document.body.classList.remove("authenticated");const dialog=$("loginDialog");if(!dialog.open){dialog.showModal();}}
function hideLogin(){document.body.classList.add("authenticated");const dialog=$("loginDialog");if(dialog.open){dialog.close();}$("loginError").textContent="";}
function getPermissions(){const modules=currentUser?.permissions?.modules||{},actions=currentUser?.permissions?.actions||{};return{...modules,batch:!!modules.notes&&!!actions.operate,download:!!modules.notes&&!!actions.download,canDownload:!!actions.report_download,refreshErrors:!!modules.notes&&!!actions.operate,notesManage:!!modules.notes&&!!actions.manage,users:!!modules.users,usersManage:!!modules.users&&!!actions.manage,audit:!!modules.audit,swagger:!!modules.swagger}}
function setVisible(id,visible){const el=$(id);if(!el)return;el.hidden=!visible;el.style.display=visible?"":"none"}
function setReportsMenuOpen(open){const menu=$("reportsMenu"),submenu=$("reportsSubmenu"),toggle=$("reportsMenuToggle");if(!menu||!submenu||!toggle)return;const expanded=Boolean(open&&!menu.hidden);submenu.hidden=!expanded;toggle.setAttribute("aria-expanded",String(expanded));menu.classList.toggle("open",expanded)}
function initReportsMenu(){const toggle=$("reportsMenuToggle");toggle?.addEventListener("click",()=>{if(document.body.classList.contains("sidebar-collapsed"))setSidebarCollapsed(false);setReportsMenuOpen(toggle.getAttribute("aria-expanded")!=="true")})}
function setSidebarCollapsed(collapsed){document.body.classList.toggle("sidebar-collapsed",collapsed);localStorage.setItem("sidebarCollapsed",collapsed?"1":"0");const button=$("sidebarToggle"),icon=$("sidebarToggleIcon");if(button){button.setAttribute("aria-expanded",collapsed?"false":"true");button.title=collapsed?"Expandir menu":"Recolher menu";button.setAttribute("aria-label",collapsed?"Expandir menu":"Recolher menu")}if(icon)icon.textContent=collapsed?">":"<"}
function initSidebarToggle(){const saved=localStorage.getItem("sidebarCollapsed")==="1";setSidebarCollapsed(saved);$("sidebarToggle")?.addEventListener("click",()=>setSidebarCollapsed(!document.body.classList.contains("sidebar-collapsed")))}
function applyAccessRules(){
	const p=getPermissions(),isAdmin=currentUser?.role==="admin",isViewer=currentUser?.role==="viewer";
	$("userBadge").textContent=currentUser?`${currentUser.username}${isAdmin?" (admin)":isViewer?" (viewer)":""}`:"";
	$("logoutButton").hidden=!currentUser;
	$("mainPanel").hidden=false;
	setVisible("openNotes",p.notes);
	setVisible("openFaturistas",p.users);
	const hasGroupedReport=p.reports||p.tme||p.tmac||p.tphb||p.tphe;
	setVisible("reportsMenu",hasGroupedReport);
	setVisible("openReports",p.reports);
	setVisible("openTmeReport",p.tme);
	setVisible("openTmacReport",p.tmac);
	setVisible("openTphbReport",p.tphb);
	setVisible("openTpheReport",p.tphe);
	if(!hasGroupedReport)setReportsMenuOpen(false);
	setVisible("openAudit",p.audit);
	setVisible("metasMenu",p.metas);
	setVisible("recebimentoWhatsApp",p.whatsapp_report);
	if(!p.metas){$("metasSubmenu").hidden=true;$("metasMenuToggle").setAttribute("aria-expanded","false");}
	setVisible("openSwagger",p.swagger);
	setVisible("openBatchScan",p.batch);
	setVisible("downloadAll",p.download);
	setVisible("downloadTableExcel",p.download);
	setVisible("refreshErrorsButton",p.refreshErrors);
	setVisible("exportReportPdf",p.reports&&p.canDownload);
	setVisible("exportReportExcel",p.reports&&p.canDownload);
	setVisible("exportTmePdf",p.tme&&p.canDownload);
	setVisible("exportTmacPdf",p.tmac&&p.canDownload);
	setVisible("exportTphbPdf",p.tphb&&p.canDownload);
	setVisible("exportTphePdf",p.tphe&&p.canDownload);
	setVisible("exportAuditExcel",p.audit&&p.canDownload);
}
async function ensureAuthenticated(){try{currentUser=await api("/auth/me/");applyAccessRules();setDefaultBipRange();hideLogin();return true;}catch(err){currentUser=null;applyAccessRules();showLogin("");return false;}}
async function loginUser(){try{await api("/auth/login/",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({username:$("loginUsername").value,password:$("loginPassword").value})});await ensureAuthenticated();setDefaultBipRange(true);await loadAll(true);}catch(err){$("loginError").textContent=err.message;}}
function configureOptionalFilters(){const billingFilter=$("billingFilter");if(billingFilter)billingFilter.hidden=!SHOW_USER_FILTER}
const NOTES_PAGE_SIZE=500;
function setDefaultBipRange(force=false){const start=$("bipStartDateFilter"),end=$("bipEndDateFilter");if(!start||!end||(!force&&(start.value||end.value)))return;const today=new Date();start.value=localDateKey(new Date(today.getFullYear(),today.getMonth(),1));end.value=localDateKey(today)}
function getDateRange(startId,endId,label,showMessage=true){const start=$(startId).value,end=$(endId).value;if(Boolean(start)!==Boolean(end)){if(showMessage)toast(`Informe data inicial e final para filtrar por ${label}.`,true);return false}if(start&&end&&start>end){if(showMessage)toast(`A data inicial de ${label} nao pode ser maior que a final.`,true);return false}return start&&end?{start,end}:null}
function inDateRange(value,range){const key=dateKey(value);return !range||Boolean(key&&key>=range.start&&key<=range.end)}
function buildBipQuery(skip,limit,showMessage=true){const range=getDateRange("bipStartDateFilter","bipEndDateFilter","Bip",showMessage);if(range===false)return null;const params=new URLSearchParams({skip:String(skip),limit:String(limit)});if(range){params.set("data_cadastro_inicio",`${range.start}T00:00:00`);params.set("data_cadastro_fim",`${range.end}T23:59:59`)}return params}
function buildActiveNotesQuery(skip,limit,showMessage=true){const query=$("searchInput").value.trim();if(query)return new URLSearchParams({skip:String(skip),limit:String(limit),busca:query});return buildBipQuery(skip,limit,showMessage)}
function buildAllNotesQuery(skip,limit){return new URLSearchParams({skip:String(skip),limit:String(limit)})}
async function fetchAllNotes(showMessage=true,buildQuery=buildBipQuery){const all=[];let skip=0;while(true){const params=buildQuery(skip,NOTES_PAGE_SIZE,showMessage);if(!params)return null;const page=await api(`/notas/?${params.toString()}`);all.push(...page);if(page.length<NOTES_PAGE_SIZE)break;skip+=NOTES_PAGE_SIZE;}return all}
async function loadAll(silent=false){if(refreshing)return;refreshing=true;try{const loadedNotes=getPermissions().notes?await fetchAllNotes(!silent,buildActiveNotesQuery):[];if(loadedNotes===null)return;notes=loadedNotes;if(getPermissions().users){faturistas=await api("/faturistas/?incluir_inativos=true")}else{faturistas=[];}renderProductOptions();renderBillingOptions();applyFilters({resetPage:false,showMessage:!silent});if(getPermissions().users)renderFaturistas();$("lastUpdate").textContent=`Atualizado ${new Date().toLocaleTimeString("pt-BR")}`;if(!silent)toast("Dados atualizados")}catch(e){toast(e.message,true)}finally{refreshing=false}}
function isErrorNote(n){return Boolean(n.erro_salvamento)||fields.some(k=>String(n[k]??"").trim().toUpperCase()==="ERRO")}
function displayFaturista(n){const value=String(n.faturista??"").trim();return isErrorNote(n)&&(!value||value.toUpperCase()==="ERRO")?(currentUser?.username||"—"):(value||"BIPE")}
function reportBoolean(value){return value===true||value===1||String(value??"").trim().toLowerCase()==="true"}
function isReportExcludedNote(n){return reportBoolean(n.erro_salvamento)||String(n.produto??"").trim().toUpperCase()==="ERRO"}
function noteSortValue(n){const time=new Date(n.data_cadastro||0).getTime();return Number.isNaN(time)?0:time}
function sortNotesForTable(items){return items.sort((a,b)=>Number(isErrorNote(b))-Number(isErrorNote(a))||noteSortValue(b)-noteSortValue(a)||(b.id||0)-(a.id||0))}
function subtotalQuantidade(items){return items.reduce((sum,n)=>sum+Number(n.quantidade||0),0)}
function updateSubtotalMetrics(){$("metricTotal").textContent=filtered.length;$("metricWeight").textContent=new Intl.NumberFormat("pt-BR").format(subtotalQuantidade(filtered))}
function renderProductOptions(){const select=$("productFilter"),current=select.value,products=[...new Set(notes.map(n=>String(n.produto||"").trim()).filter(Boolean))];if(current&&!products.includes(current))products.push(current);products.sort((a,b)=>a.localeCompare(b,"pt-BR"));select.innerHTML='<option value="">Todos os produtos</option>'+products.map(product=>`<option value="${esc(product)}">${esc(product)}</option>`).join("");select.value=current}
function matchesProduct(note){const product=$("productFilter").value;return !product||String(note.produto||"").trim()===product}
function applyFilters(options={resetPage:true,showMessage:true}){const q=$("searchInput").value.trim();if(q){filtered=sortNotesForTable([...notes]);filtered=filtered.filter(matchesProduct);if(options.resetPage)tablePage=1;render();return}const bipRange=getDateRange("bipStartDateFilter","bipEndDateFilter","Bip",options.showMessage),issueRange=getDateRange("issueStartDateFilter","issueEndDateFilter","Emissao",options.showMessage),local=$("localFilter").value,bill=$("billingFilter").value;if(bipRange===false||issueRange===false)return;filtered=sortNotesForTable(notes.filter(n=>matchesProduct(n)&&inDateRange(n.data_cadastro,bipRange)&&inDateRange(n.data_emissao,issueRange)&&(!local||n.local===local)&&(!bill||n.faturista===bill)));if(options.resetPage)tablePage=1;render()}
function getTablePage(){const totalPages=Math.max(1,Math.ceil(filtered.length/tablePageSize));tablePage=Math.min(Math.max(1,tablePage),totalPages);const start=(tablePage-1)*tablePageSize,end=Math.min(start+tablePageSize,filtered.length);return{rows:filtered.slice(start,end),start,end,totalPages}}
function renderPagination(page){const hasRows=filtered.length>0;$("resultCount").textContent=hasRows?`Exibindo ${page.start+1}-${page.end} de ${filtered.length} registro(s)`:"0 registros";$("tablePageInfo").textContent=`Página ${tablePage} de ${page.totalPages}`;$("prevTablePage").disabled=tablePage<=1;$("nextTablePage").disabled=tablePage>=page.totalPages;$("tablePageSize").value=String(tablePageSize)}
function renderMobileNotes(rows){const container=$("mobileNotes");if(!container)return;if(!filtered.length){container.innerHTML='<div class="mobile-empty">Nenhuma nota encontrada com os filtros atuais.</div>';return}const canManageNotes=currentUser?.role==="admin",canDownloadXml=getPermissions().download;container.innerHTML=rows.map(n=>{const error=isErrorNote(n),editAction=canManageNotes?`<button type="button" title="Editar" onclick="editNote(${n.id})">Editar</button>`:"",xmlAction=canDownloadXml&&!error?`<button type="button" title="Gerar XML" onclick="downloadXML(${n.id})">XML</button>`:"",refreshAction=canManageNotes&&!error?`<button type="button" title="Reprocessar NF-e" onclick="refreshNote(${n.id})">Reprocessar</button>`:"",deleteAction=canManageNotes?`<button type="button" class="danger-link" title="Excluir" onclick="askDelete(${n.id})">Excluir</button>`:"";if(error){return `<article class="mobile-note-card save-error"><div class="mobile-note-head"><div><span>Nota com erro</span><strong>${esc(n.numero_nf||"ERRO")}</strong></div><span class="badge">${esc(n.local||"-")}</span></div><div class="mobile-note-key">${esc(n.chave_acesso)}</div><dl><div><dt>Bip</dt><dd>${date(n.data_cadastro)}</dd></div><div><dt>Usuario</dt><dd>${esc(displayFaturista(n))}</dd></div><div><dt>Motivo</dt><dd>${esc(n.erro_detalhe||"Falha ao salvar nota")}</dd></div></dl><div class="mobile-note-actions">${editAction}${deleteAction}</div></article>`}return `<article class="mobile-note-card"><div class="mobile-note-head"><div><span>NF</span><strong>${esc(n.numero_nf||"-")}</strong></div><span class="badge">${esc(n.local||"-")}</span></div><div class="mobile-note-product">${esc(n.produto||"-")}</div><dl><div><dt>Bip</dt><dd>${date(n.data_cadastro)}</dd></div><div><dt>Emissao</dt><dd>${issueDate(n.data_emissao)}</dd></div><div><dt>Fornecedor</dt><dd>${esc(n.nome_fornecedor||"-")}</dd></div><div><dt>Quantidade</dt><dd>${esc(n.quantidade||"-")}</dd></div><div><dt>Valor</dt><dd>${money(n.valor_total)}</dd></div><div><dt>Usuario</dt><dd>${esc(displayFaturista(n))}</dd></div></dl><div class="mobile-note-key">${esc(n.chave_acesso)}</div><div class="mobile-note-actions">${editAction}${xmlAction}${refreshAction}${deleteAction}</div></article>`}).join("")}
function render(){const body=$("notesTable"),page=getTablePage();body.innerHTML=page.rows.map(n=>{
	const canManageNotes = getPermissions().notesManage;
	const canDownloadXml = getPermissions().download;
	const editAction = canManageNotes?`<button title="Editar" onclick="editNote(${n.id})">✎</button>`:"";
	const xmlAction = canDownloadXml?`<button title="Gerar XML" onclick="downloadXML(${n.id})">↓</button>`:"";
	const refreshAction = canManageNotes?`<button title="Reprocessar NF-e" onclick="refreshNote(${n.id})">↻</button>`:"";
	const deleteAction = canManageNotes?`<button title="Excluir" onclick="askDelete(${n.id})">×</button>`:"";
	if(isErrorNote(n)){
		const errorCell = `<td class="error-value" title="${esc(n.erro_detalhe||"Falha ao salvar nota")}">ERRO</td>`;
		return `<tr class="save-error">
<td class="sticky"><div class="row-actions">${editAction}${deleteAction}</div></td>
<td title="${esc(n.chave_acesso)}">${esc(n.chave_acesso)}</td><td>${date(n.data_cadastro)}</td>${errorCell.repeat(3)}
<td><span class="badge">${esc(n.local||"—")}</span></td>${errorCell.repeat(4)}<td>${esc(displayFaturista(n))}</td>${errorCell.repeat(2)}</tr>`;
	}
	return `<tr>
<td class="sticky"><div class="row-actions">${editAction}${xmlAction}${refreshAction}${deleteAction}</div></td>
<td title="${esc(n.chave_acesso)}">${esc(n.chave_acesso)}</td><td>${date(n.data_cadastro)}</td><td>${issueDate(n.data_emissao)}</td><td>${esc(n.nome_fornecedor)}</td><td><strong>${esc(n.numero_nf)}</strong></td>
<td><span class="badge">${esc(n.local||"—")}</span></td><td title="${esc(n.produto)}">${esc(n.produto||"—")}</td><td>${esc(n.quantidade||"—")}</td><td>${money(n.valor_total)}</td>
<td>${esc(n.transportador||"—")}</td><td>${esc(displayFaturista(n))}</td><td>${esc(n.cnpj_fornecedor)}</td>
<td title="${esc(n.observacao)}">${esc(n.observacao||"—")}</td></tr>`}).join("");
$("emptyState").hidden=filtered.length>0;renderMobileNotes(page.rows);renderPagination(page);updateSubtotalMetrics()}
function renderBillingOptions(){const active=faturistas.length?faturistas.filter(f=>f.ativo&&f.role!=="admin"):[...new Set(notes.map(n=>n.faturista).filter(Boolean))].sort((a,b)=>a.localeCompare(b)).map(nome=>({nome,ativo:true})),current=$("billingFilter").value;$("billingFilter").innerHTML='<option value="">Usuários</option>'+active.map(f=>`<option>${esc(f.nome)}</option>`).join("");$("billingFilter").value=current;$("faturista").innerHTML=active.map(f=>`<option>${esc(f.nome)}</option>`).join("")}
function billingModules(){return[...document.querySelectorAll('[name="billingModule"]:checked')].map(input=>input.value)}
function setBillingModules(modules){const admin=$("billingRole").value==="admin";document.querySelectorAll('[name="billingModule"]').forEach(input=>{const fixedAdmin=admin&&input.value!=="whatsapp_report";input.checked=fixedAdmin||(modules||[]).includes(input.value);input.disabled=fixedAdmin})}
function renderFaturistas(){const labels={notes:"Notas Fiscais",reports:"Relatórios",tme:"TME",tmac:"TMAC",tphb:"TPHB",tphe:"TPHE",users:"Usuários",audit:"Rastreabilidade",swagger:"Swagger API",metas:"Metas",whatsapp_report:"Relatório WhatsApp"},canManage=getPermissions().usersManage;$("billingList").innerHTML=faturistas.map(f=>{const system=f.nome.toLowerCase()==="adm"||f.nome==="BIPE",actions=!canManage?'<span class="user-action-note">Somente visualização</span>':system?'<span class="user-action-note protected">Conta protegida</span>':`<button class="secondary" onclick="editBilling(${f.id})">Editar</button><button class="secondary" onclick="toggleBilling(${f.id},${!f.ativo})">${f.ativo?"Desativar":"Reativar"}</button><button class="danger" onclick="deleteBilling(${f.id})">Excluir</button>`,modules=(f.modulos||[]).map(module=>`<span class="user-module-chip">${esc(labels[module]||module)}</span>`).join("")||'<span class="user-module-empty">Nenhum módulo</span>';return`<article class="user-row ${f.ativo?"":"inactive"}"><div class="user-identity"><strong>${esc(f.nome)}</strong><small>${system?"Conta do sistema":"Conta de acesso"}</small></div><div><span class="billing-profile profile-${esc(f.role)}">${esc(PROFILE_NAMES[f.role]||f.role)}</span></div><div><span class="user-status ${f.ativo?"active":"disabled"}"><i></i>${f.ativo?"Ativo":"Desativado"}</span></div><div class="user-modules">${modules}</div><div class="user-actions">${actions}</div></article>`}).join("")}
function setBillingFormMode(mode,faturista=null){$("billingForm").hidden=!getPermissions().usersManage;if(!getPermissions().usersManage)return;const editing=mode==="edit",role=editing?faturista?.role:"user";$("billingId").value=editing?faturista?.id:"";$("billingName").value=editing?faturista?.nome:"";$("billingName").readOnly=editing;$("billingName").required=!editing;$("billingPassword").value="";$("billingPassword").required=!editing;$("billingRole").value=role;$("billingRole").disabled=editing&&faturista?.nome==="viewer_user";setBillingModules(editing?faturista?.modulos:PROFILE_DEFAULT_MODULES[role]);$("billingFormTitle").textContent=editing?`Editar ${faturista?.nome}`:"Novo usuário";$("billingFormHint").textContent=editing?"Ajuste o perfil, a senha ou os módulos permitidos para esta conta.":"Informe as credenciais, escolha um perfil e confirme os módulos permitidos.";$("billingSubmit").textContent=editing?"Salvar alterações":"＋ Cadastrar usuário"}
function setModalMaximized(targetId,maximized){const target=$(targetId);if(!target)return;target.classList.toggle("maximized",maximized);document.querySelectorAll(`[data-maximize="${targetId}"]`).forEach(btn=>{btn.setAttribute("aria-pressed",String(maximized));btn.setAttribute("aria-label",maximized?"Restaurar relatório":"Maximizar relatório");btn.title=maximized?"Restaurar relatório":"Maximizar relatório";btn.textContent=maximized?"❐":"□"})}
function closeDialog(id){const dialog=$(id);if(dialog?.open){dialog.close()}if(id==="reportsDialog")setModalMaximized("reportsModalSection",false);if(id==="tmeDialog")setModalMaximized("tmeModalSection",false);if(id==="tmacDialog")setModalMaximized("tmacModalSection",false);if(id==="tphbDialog")setModalMaximized("tphbModalSection",false);if(id==="tpheDialog")setModalMaximized("tpheModalSection",false);if(id==="faturistasDialog")setModalMaximized("usersModalSection",false)}
document.querySelectorAll("[data-close]").forEach(btn=>btn.addEventListener("click",e=>{e.preventDefault();const target=btn.dataset.close;if(target){closeDialog(target)}}));
document.querySelectorAll("[data-maximize]").forEach(btn=>btn.addEventListener("click",e=>{e.preventDefault();const target=$(btn.dataset.maximize);if(target)setModalMaximized(btn.dataset.maximize,!target.classList.contains("maximized"))}));
function fillNote(n,mode="edit"){fields.forEach(k=>{const el=$(k);let v=n[k]??"";if(k==="data_emissao"&&v)v=v.slice(0,16);el.value=v});const faturistaSelect=$("faturista"),faturistaValue=mode==="edit"?(n.faturista||"BIPE"):(currentUser?.username||n.faturista||"BIPE");if(faturistaValue&&![...faturistaSelect.options].some(o=>o.value===faturistaValue)){faturistaSelect.insertAdjacentHTML("beforeend",`<option>${esc(faturistaValue)}</option>`)}faturistaSelect.value=faturistaValue;$("noteId").value=mode==="edit"?n.id:"";$("noteMode").textContent=mode==="edit"?"EDIÇÃO DE NOTA":"CONFERÊNCIA DA LEITURA";$("noteTitle").textContent=mode==="edit"?`Editar NF ${n.numero_nf}`:"Conferir nota fiscal";$("noteDialog").showModal()}
window.editNote=id=>fillNote(notes.find(n=>n.id===id));
async function downloadReport(params,name){try{const r=await fetch(`/relatorio/?${params}` ,{method:"POST"});if(!r.ok){const data=await r.json();throw new Error(data.detail||`Erro ${r.status}`)}const blob=await r.blob(),url=URL.createObjectURL(blob),a=document.createElement("a");a.href=url;a.download=name;document.body.appendChild(a);a.click();a.remove();URL.revokeObjectURL(url)}catch(e){toast(e.message,true)}}
function excelText(value){return String(value??"").replace(/[<>&"]/g,c=>({"<":"&lt;",">":"&gt;","&":"&amp;",'"':"&quot;"}[c]))}
function excelCell(value,type="String"){return `<Cell><Data ss:Type="${type}">${excelText(value)}</Data></Cell>`}
function exportTableExcel(){if(!getPermissions().download){toast("Acesso nao autorizado.",true);return}if(!filtered.length){toast("Nenhum registro para exportar.",true);return}const columns=[["id","ID"],["chave_acesso","Chave NF"],["data_cadastro","Data/hora do bip"],["data_emissao","Data emissão"],["nome_fornecedor","Fornecedor"],["numero_nf","NF"],["local","Local"],["produto","Produto"],["quantidade","Quantidade"],["valor_total","Valor total"],["transportador","Transportador"],["faturista","Usuário"],["cnpj_fornecedor","CNPJ"],["observacao","Observação"],["erro_salvamento","Com erro"],["erro_detalhe","Detalhe do erro"]];const summary=`<Row>${excelCell("Total cadastrado")}${excelCell(filtered.length,"Number")}</Row><Row>${excelCell("Peso líquido")}${excelCell(subtotalQuantidade(filtered),"Number")}</Row><Row></Row>`;const rows=filtered.map(n=>`<Row>${columns.map(([key])=>{let value=key==="faturista"?displayFaturista(n):n[key];if(key==="data_cadastro")value=date(value);if(key==="data_emissao")value=issueDate(value);if(key==="erro_salvamento")value=isErrorNote(n)?"Sim":"Não";const numeric=typeof value==="number"&&Number.isFinite(value);return excelCell(value,numeric?"Number":"String")}).join("")}</Row>`).join("");const header=`<Row>${columns.map(([,label])=>excelCell(label)).join("")}</Row>`;const workbook=`<?xml version="1.0" encoding="UTF-8"?><?mso-application progid="Excel.Sheet"?><Workbook xmlns="urn:schemas-microsoft-com:office:spreadsheet" xmlns:o="urn:schemas-microsoft-com:office:office" xmlns:x="urn:schemas-microsoft-com:office:excel" xmlns:ss="urn:schemas-microsoft-com:office:spreadsheet"><Worksheet ss:Name="Notas fiscais"><Table>${summary}${header}${rows}</Table></Worksheet></Workbook>`;const blob=new Blob([workbook],{type:"application/vnd.ms-excel;charset=utf-8"}),url=URL.createObjectURL(blob),a=document.createElement("a");a.href=url;a.download=`notas_painel_${new Date().toISOString().slice(0,10)}.xls`;document.body.appendChild(a);a.click();a.remove();URL.revokeObjectURL(url);toast("Excel filtrado baixado")}
window.downloadXML=id=>downloadReport(`nota_id=${id}&formato=xml`,`nota_fiscal_${id}.xml`);
window.refreshNote=async id=>{try{await api(`/notas/${id}/refresh/`,{method:"POST"});toast("Nota reprocessada");await loadAll(true)}catch(e){toast(e.message,true)}};
window.askDelete=id=>{const nota=notes.find(n=>n.id===id);pendingDeleteId=id;$("deleteTitle").textContent=nota?.numero_nf?`Excluir NF ${nota.numero_nf}`:"Excluir nota fiscal";$("deleteReason").value="";$("deleteDialog").showModal();$("deleteReason").focus()}
window.toggleBilling=async(id,ativo)=>{const f=faturistas.find(x=>x.id===id);try{await api(`/faturistas/${id}/`,{method:"PUT",headers:{"Content-Type":"application/json"},body:JSON.stringify({nome:f.nome,ativo,role:f.role,modulos:f.modulos})});toast(ativo?"Usuário reativado":"Usuário desativado");loadAll(true)}catch(e){toast(e.message,true)}}
function confirm(title,message,callback){$("confirmTitle").textContent=title;$("confirmMessage").textContent=message;confirmCallback=callback;$("confirmDialog").showModal()}
$("confirmCancel").onclick=()=>$("confirmDialog").close();$("confirmAction").onclick=()=>{ $("confirmDialog").close();confirmCallback?.()};
function showRefreshErrorsLog(result){$("refreshErrorsSummary").innerHTML=`<strong>${result.atualizadas} chave(s) atualizada(s)</strong><span>${result.encontradas} encontrada(s) | ${result.falhas} ainda com erro</span>`;$("refreshErrorsLog").innerHTML=result.itens.length?result.itens.map(item=>`<div class="${item.atualizado?"success":"failure"}"><strong>${esc(item.chave_acesso)}</strong><span>${esc(item.detalhe)}</span></div>`).join(""):'<div class="empty-log">Nenhuma NF-e sinalizada com ERRO.</div>';$("refreshErrorsDialog").showModal()}
function auditDate(v){return v?new Date(v).toLocaleString("pt-BR",{day:"2-digit",month:"2-digit",year:"numeric",hour:"2-digit",minute:"2-digit",second:"2-digit"}):"—"}
function renderAuditLogs(logs){$("auditSummary").innerHTML=`<strong>${logs.length} evento(s) listado(s)</strong><span>Ordenado do mais recente para o mais antigo</span>`;$("auditEmpty").hidden=logs.length>0;$("auditTableBody").innerHTML=logs.map(log=>`<tr><td><strong>${auditDate(log.created_at)}</strong></td><td><span class="audit-user">${esc(log.usuario)}</span></td><td><span class="audit-action">${esc(log.acao)}</span></td><td>${esc(log.area)}</td><td>${esc(log.entidade||"—")}${log.entidade_id?` #${esc(log.entidade_id)}`:""}</td><td>${esc(log.descricao)}</td><td title="${esc(log.detalhes||"")}">${esc(log.detalhes||"—")}</td></tr>`).join("")}
function renderAuditError(message){$("auditSummary").innerHTML=`<strong>Não foi possível carregar a rastreabilidade</strong><span>${esc(message)}</span>`;$("auditTableBody").innerHTML="";$("auditEmpty").hidden=false;$("auditEmpty").textContent="Verifique se o backend foi reiniciado após a atualização."}
async function loadAuditLogs(){const button=$("reloadAudit"),original=button?.textContent;if(button){button.disabled=true;button.textContent="Atualizando..."}try{auditLogs=await api("/auditoria/?limit=300");$("auditEmpty").textContent="Nenhuma modificação registrada até o momento.";renderAuditLogs(auditLogs)}catch(error){auditLogs=[];renderAuditError(error.message);toast(error.message,true)}finally{if(button){button.disabled=false;button.textContent=original}}}
function exportAuditExcel(){if(!auditLogs.length){toast("Nenhum evento para exportar.",true);return}const columns=[["created_at","Data e hora"],["usuario","Usuario"],["acao","Acao"],["area","Onde fez"],["registro","Registro"],["descricao","O que fez"],["detalhes","Detalhes"]];const rows=auditLogs.map(log=>({created_at:auditDate(log.created_at),usuario:log.usuario,acao:log.acao,area:log.area,registro:`${log.entidade||"—"}${log.entidade_id?` #${log.entidade_id}`:""}`,descricao:log.descricao,detalhes:log.detalhes||"—"})).map(row=>`<Row>${columns.map(([key])=>excelCell(row[key])).join("")}</Row>`).join("");const header=`<Row>${columns.map(([,label])=>excelCell(label)).join("")}</Row>`;const summary=`<Row>${excelCell("Rastreabilidade")}${excelCell(`${auditLogs.length} evento(s) listado(s)`)}</Row><Row></Row>`;const workbook=`<?xml version="1.0" encoding="UTF-8"?><?mso-application progid="Excel.Sheet"?><Workbook xmlns="urn:schemas-microsoft-com:office:spreadsheet" xmlns:o="urn:schemas-microsoft-com:office:office" xmlns:x="urn:schemas-microsoft-com:office:excel" xmlns:ss="urn:schemas-microsoft-com:office:spreadsheet"><Worksheet ss:Name="Rastreabilidade"><Table>${summary}${header}${rows}</Table></Worksheet></Workbook>`;const blob=new Blob([workbook],{type:"application/vnd.ms-excel;charset=utf-8"}),url=URL.createObjectURL(blob),a=document.createElement("a");a.href=url;a.download=`rastreabilidade_${new Date().toISOString().slice(0,10)}.xls`;document.body.appendChild(a);a.click();a.remove();URL.revokeObjectURL(url);toast("Excel de rastreabilidade baixado")}
async function openAuditLog(){if(!getPermissions().audit)return;$("auditDialog").showModal();$("auditSummary").innerHTML="<strong>Carregando eventos...</strong><span>Histórico administrativo de alterações</span>";$("auditTableBody").innerHTML="";$("auditEmpty").hidden=true;await loadAuditLogs()}
async function refreshErrorNotes(){const button=$("refreshErrorsButton"),original=button.textContent;button.disabled=true;button.textContent="Atualizando...";try{const result=await api("/notas/erro/refresh/",{method:"POST"});await loadAll(true);showRefreshErrorsLog(result)}catch(error){toast(error.message,true)}finally{button.disabled=false;button.textContent=original}}
function parseBatchKeys(text){let chunks=String(text||"").split(/[\n,;]+/).map(item=>item.trim()).filter(Boolean);chunks=chunks.flatMap(item=>{const matches=item.match(/\d{44}/g);return matches&&matches.length>1?matches:[item]});return [...new Set(chunks)]}
function showBatchResult(result){$("batchResultSummary").innerHTML=`<strong>${result.cadastradas} cadastrada(s)</strong><span>${result.erros} não cadastrada(s) | ${result.duplicadas} duplicada(s) | ${result.invalidas} inválida(s)</span>`;$("batchResultList").innerHTML=result.itens.length?result.itens.map(item=>`<div class="${esc(item.status)}"><strong>${esc(item.chave_acesso)}</strong><span>${esc(item.status)} - ${esc(item.detalhe)}${item.numero_nf?` | NF ${esc(item.numero_nf)}`:""}</span></div>`).join(""):'<div class="empty-log">Nenhuma chave processada.</div>';$("batchResultDialog").showModal()}
async function submitBatch(){const local=$("batchLocal").value,chaves=parseBatchKeys($("batchKeys").value);if(!local){toast("Selecione o local da remessa.",true);return}if(!chaves.length){toast("Informe ao menos uma chave para a remessa.",true);return}const button=$("batchSubmit"),original=button.textContent;button.disabled=true;button.textContent="Processando...";try{const result=await api("/notas/importar-remessa/",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({local,chaves})});$("batchDialog").close();$("batchForm").reset();await loadAll(true);showBatchResult(result);toast("Remessa processada")}catch(error){toast(error.message,true)}finally{button.disabled=false;button.textContent=original}}
$("deleteForm").addEventListener("submit",async e=>{e.preventDefault();const id=pendingDeleteId,motivo=$("deleteReason").value.trim();if(!id)return;if(motivo.length<5){toast("Informe o motivo da exclusao com pelo menos 5 caracteres.",true);$("deleteReason").focus();return}const button=$("deleteSubmit"),original=button.textContent;button.disabled=true;button.textContent="Excluindo...";try{await api(`/notas/${id}/excluir/`,{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({observacao_exclusao:motivo})});$("deleteDialog").close();toast("Nota excluida");await loadAll(true)}catch(err){toast(err.message,true)}finally{button.disabled=false;button.textContent=original}});$("deleteDialog").addEventListener("close",()=>{pendingDeleteId=null});$("noteForm").addEventListener("submit",async e=>{e.preventDefault();const payload={};fields.forEach(k=>payload[k]=$(k).value||null);payload.valor_total=Number(payload.valor_total||0);payload.quantidade=payload.quantidade?Number(payload.quantidade):null;payload.caminho_arquivo_imagem=null;const id=$("noteId").value;try{await api(id?`/notas/${id}/`:"/notas/",{method:id?"PUT":"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(payload)});$("noteDialog").close();toast(id?"Nota atualizada":"Nota cadastrada");loadAll(true)}catch(err){toast(err.message,true)}});
$("batchForm").addEventListener("submit",async e=>{e.preventDefault();await submitBatch()});
$("billingForm").addEventListener("submit",async e=>{e.preventDefault();const nome=$("billingName").value.trim(),senha=$("billingPassword").value.trim(),id=$("billingId").value,role=$("billingRole").value,modulos=billingModules();try{if(id){const faturista=faturistas.find(f=>f.id===Number(id)),payload={nome:faturista.nome,ativo:faturista?.ativo??true,role,modulos};if(senha)payload.senha=senha;await api(`/faturistas/${id}/`,{method:"PUT",headers:{"Content-Type":"application/json"},body:JSON.stringify(payload)});toast("Usuário atualizado")}else{await api("/faturistas/",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({nome,senha,role,modulos})});toast("Usuário cadastrado")}$("billingName").value="";$("billingPassword").value="";$("billingId").value="";setBillingFormMode("create");$("faturistasDialog").close();loadAll(true)}catch(err){toast(err.message,true)}});
$("billingRole").addEventListener("change",()=>setBillingModules(PROFILE_DEFAULT_MODULES[$("billingRole").value]||[]));
function editBilling(id){const faturista=faturistas.find(f=>f.id===id);if(!faturista)return;setBillingFormMode("edit",faturista);setModalMaximized("usersModalSection",true);$("faturistasDialog").showModal();$("billingPassword").focus();}
async function deleteBilling(id){const faturista=faturistas.find(f=>f.id===id);if(!faturista)return;confirm("Excluir usuário","Deseja realmente excluir este usuário?",async()=>{try{await api(`/faturistas/${id}/`,{method:"DELETE"});toast("Usuário excluído");loadAll(true)}catch(err){toast(err.message,true)}})}
$("loginForm").addEventListener("submit",async e=>{e.preventDefault();await loginUser();});
$("loginDialog").addEventListener("cancel",e=>{e.preventDefault();});
$("logoutButton").onclick=async()=>{try{await api("/auth/logout/",{method:"POST"});currentUser=null;applyAccessRules();showLogin("");}catch(err){toast(err.message,true)}};
$("openBatchScan").onclick=()=>{if(!getPermissions().batch){toast("Acesso nao autorizado.",true);return}$("batchForm").reset();$("batchDialog").showModal()};$("openFaturistas").addEventListener("click",async e=>{e.preventDefault();if(!getPermissions().users){toast("Acesso nao autorizado.",true);return}await loadAll(true);setBillingFormMode("create");setModalMaximized("usersModalSection",true);const faturistasDialog=$("faturistasDialog"); faturistasDialog.showModal ? faturistasDialog.showModal() : faturistasDialog.show();});$("openAudit").onclick=openAuditLog;$("reloadAudit").onclick=loadAuditLogs;$("exportAuditExcel").onclick=exportAuditExcel;$("refreshErrorsButton").onclick=refreshErrorNotes;$("refreshButton").onclick=()=>loadAll();$("searchInput").oninput=scheduleGlobalSearch;$("productFilter").onchange=()=>applyFilters();$("bipStartDateFilter").onchange=()=>processDateFilters(true);$("bipEndDateFilter").onchange=()=>processDateFilters(true);$("issueStartDateFilter").onchange=()=>processDateFilters(false);$("issueEndDateFilter").onchange=()=>processDateFilters(false);$("localFilter").onchange=applyFilters;$("billingFilter").onchange=applyFilters;
$("tablePageSize").onchange=()=>{tablePageSize=Number($("tablePageSize").value)||100;tablePage=1;render()};$("prevTablePage").onclick=()=>{tablePage-=1;render()};$("nextTablePage").onclick=()=>{tablePage+=1;render()};
$("downloadAll").onclick=()=>{if(!getPermissions().download){toast("Acesso nao autorizado.",true);return}downloadReport("formato=xml","notas_fiscais.xml")};
$("downloadTableExcel").onclick=exportTableExcel;
configureOptionalFilters();initSidebarToggle();initReportsMenu();showLogin("");
(async()=>{if(await ensureAuthenticated()){await loadAll(true);setInterval(()=>{if(!filterProcessing&&!$("searchInput").value.trim())loadAll(true)},4000);}})();

// Reports functionality
const reportColors=["#f29129","#ffc46b","#f7a94c","#ffd994","#e68a22","#ffe7b8","#cc741c","#fff0cf","#b86212","#f6d08a"];
const tons=v=>`${new Intl.NumberFormat("pt-BR",{minimumFractionDigits:3,maximumFractionDigits:3}).format(v||0)} TON`;
const reportDate=v=>new Date(v).toLocaleString("pt-BR",{day:"2-digit",month:"2-digit",year:"numeric",hour:"2-digit",minute:"2-digit"});
const localInputDate=d=>`${d.getFullYear()}-${String(d.getMonth()+1).padStart(2,"0")}-${String(d.getDate()).padStart(2,"0")}T${String(d.getHours()).padStart(2,"0")}:${String(d.getMinutes()).padStart(2,"0")}`;
function defaultReportRange(){
	const now=new Date(),start=new Date(now.getFullYear(),now.getMonth(),1,0,0,0,0),end=new Date(now.getFullYear(),now.getMonth()+1,0,23,59,0,0);
	return{start:localInputDate(start),end:localInputDate(end)}
}
function getGlobalReportRange(){
	if(!$("reportGlobalStart")||!$("reportGlobalEnd")){toast("Atualize o painel com Ctrl+F5 para carregar a nova tela de relatórios.",true);return null}
	const start=$("reportGlobalStart").value,end=$("reportGlobalEnd").value;
	if(!start||!end){toast("Preencha o período do relatório.",true);return null}
	if(start>end){toast("A data inicial deve ser anterior ou igual à data final.",true);return null}
	return{start,end}
}
function setReportLoading(loading){
	const button=$("applyGlobalReportFilter");
	if(!button)return;
	button.disabled=loading;
	button.textContent=loading?"Aplicando...":"Aplicar filtro";
}
const chartGradientBackground={
	id:"chartGradientBackground",
	beforeDraw(chart,args,options){
		const {ctx,width,height}=chart,colors=options?.colors||["#eef6ff","#fbfdff","#d8e5f0"];
		const gradient=ctx.createLinearGradient(0,0,width,height);
		colors.forEach((color,index)=>gradient.addColorStop(colors.length===1?0:index/(colors.length-1),color));
		const glow=ctx.createRadialGradient(width*.18,height*.12,0,width*.18,height*.12,Math.max(width,height)*.75);
		glow.addColorStop(0,"rgba(255,255,255,.58)");
		glow.addColorStop(.46,"rgba(233,242,250,.20)");
		glow.addColorStop(1,"rgba(92,122,153,.20)");
		ctx.save();
		ctx.fillStyle=gradient;
		ctx.fillRect(0,0,width,height);
		ctx.fillStyle=glow;
		ctx.fillRect(0,0,width,height);
		ctx.restore();
	}
};
const pieValueLabels={
	id:"pieValueLabels",
	afterDatasetsDraw(chart){
		const {ctx,chartArea}=chart,meta=chart.getDatasetMeta(0),values=chart.data.datasets[0].data,isDoughnut=chart.config.type==="doughnut";
		ctx.save();
		meta.data.forEach((arc,index)=>{
			const value=Number(values[index]||0);
			if(value<=0)return;
			ctx.font="700 12px Inter, Segoe UI, Arial, sans-serif";
			ctx.textAlign="center";
			ctx.textBaseline="middle";
			ctx.lineWidth=3;
			ctx.strokeStyle="rgba(0,0,0,.55)";
			ctx.fillStyle="#fff";
			const label=tons(value);
			let position=arc.tooltipPosition();
			if(isDoughnut){
				const angle=(arc.startAngle+arc.endAngle)/2;
				const radius=arc.innerRadius+(arc.outerRadius-arc.innerRadius)*0.48;
				position={x:arc.x+Math.cos(angle)*radius,y:arc.y+Math.sin(angle)*radius};
			}
			const halfWidth=ctx.measureText(label).width/2;
			const x=Math.max(chartArea.left+halfWidth+5,Math.min(position.x,chartArea.right-halfWidth-5));
			const y=Math.max(chartArea.top+10,Math.min(position.y,chartArea.bottom-10));
			ctx.strokeText(label,x,y);
			ctx.fillText(label,x,y);
		});
		ctx.restore();
	}
};
const barValueLabels={
	id:"barValueLabels",
	afterDatasetsDraw(chart){
		const {ctx,chartArea}=chart;
		ctx.save();
		chart.data.datasets.forEach((dataset,datasetIndex)=>{
			chart.getDatasetMeta(datasetIndex).data.forEach((bar,index)=>{
				const value=Number(dataset.data[index]||0);
				if(value<=0)return;
				ctx.font="700 11px Inter, Segoe UI, Arial, sans-serif";
				ctx.textAlign="center";
				ctx.textBaseline="bottom";
				ctx.lineWidth=3;
				ctx.strokeStyle="rgba(255,255,255,.9)";
				ctx.fillStyle="#29292e";
				const label=tons(value);
				const halfWidth=ctx.measureText(label).width/2;
				const x=Math.max(chartArea.left+halfWidth+2,Math.min(bar.x,chartArea.right-halfWidth-2));
				const stacked=chart.options.scales?.x?.stacked&&chart.options.scales?.y?.stacked;
				const segmentHeight=Math.abs((bar.base??bar.y)-bar.y);
				if(stacked&&segmentHeight<18)return;
				const offset=datasetIndex%2===0?6:22;
				const y=stacked?(bar.y+(bar.base-bar.y)/2):Math.max(chartArea.top+14,bar.y-offset);
				ctx.fillStyle=stacked?"#fff":"#29292e";
				ctx.strokeStyle=stacked?"rgba(0,0,0,.55)":"rgba(255,255,255,.9)";
				ctx.strokeText(label,x,y);
				ctx.fillText(label,x,y);
			});
		});
		ctx.restore();
	}
};
let reportCharts={};
function destroyReports(){Object.values(reportCharts).forEach(chart=>chart.destroy());reportCharts={};}
function renderPeriodReport(period,prefix,canvasId){
	$(`report${prefix}Range`).textContent=`${reportDate(period.inicio)} até ${reportDate(period.fim)}`;
	$(`report${prefix}Tons`).textContent=tons(period.total_ton);
	$(`report${prefix}Notes`).textContent=new Intl.NumberFormat("pt-BR").format(period.total_notas);
	const empty=$(`chart${prefix}Empty`),canvas=$(canvasId),hasData=period.produtos.some(item=>item.quantidade_ton>0);
	empty.hidden=hasData;canvas.hidden=!hasData;if(!hasData)return;
	reportCharts[prefix.toLowerCase()]=new Chart(canvas.getContext("2d"),{
		type:"pie",
		data:{labels:period.produtos.map(item=>item.produto),datasets:[{data:period.produtos.map(item=>item.quantidade_ton),backgroundColor:period.produtos.map((_,index)=>reportColors[index%reportColors.length]),borderColor:"#fff",borderWidth:2,radius:"74%"}]},
		options:{responsive:true,maintainAspectRatio:false,radius:"74%",layout:{padding:{left:90,right:90,top:28,bottom:28}},plugins:{chartGradientBackground:{colors:["#eef6ff","#fbfdff","#d8e5f0"]},title:{display:true,text:"Quantidade por produto (data de emissão)",color:"#29292e",font:{size:17,weight:"bold"}},legend:{position:"bottom",labels:{boxWidth:14,padding:14,color:"#29292e",font:{size:12}}},tooltip:{callbacks:{label:context=>`${context.label}: ${tons(context.raw)}`}}}},
		plugins:[chartGradientBackground,pieValueLabels]
	});
}
function renderMaterialPie(result){
	renderPeriodReport({
		inicio:result.inicio,
		fim:result.fim,
		total_ton:result.total_ton,
		total_notas:result.total_nfes,
		produtos:result.materiais.map(item=>({produto:item.material,quantidade_ton:item.quantidade_ton})),
	},"Month","chartMonthProducts");
}
function materialResultFromOperational(period){
	return {
		inicio:period.inicio,
		fim:period.fim,
		total_ton:period.total_ton,
		total_nfes:period.total_notas,
		materiais:period.produtos.map(item=>({
			material:item.produto,
			quantidade_ton:item.quantidade_ton,
			quantidade_nfes:0,
		})),
	};
}
function notesInReportRange(start,end){
	const startTime=new Date(start).getTime(),endTime=new Date(end).getTime();
	if(Number.isNaN(startTime)||Number.isNaN(endTime))return[];
	return notes.filter(note=>{
		if(isReportExcludedNote(note))return false;
		const issueTime=new Date(note.data_emissao||0).getTime();
		const registerTime=new Date(note.data_cadastro||0).getTime();
		const inIssue=!Number.isNaN(issueTime)&&issueTime>=startTime&&issueTime<=endTime;
		const inRegister=!Number.isNaN(registerTime)&&registerTime>=startTime&&registerTime<=endTime;
		return inIssue||inRegister;
	});
}
function reportDateKey(note,start,end){
	const startTime=new Date(start).getTime(),endTime=new Date(end).getTime();
	const issueTime=new Date(note.data_emissao||0).getTime();
	if(!Number.isNaN(issueTime)&&issueTime>=startTime&&issueTime<=endTime)return dateKey(note.data_emissao);
	return dateKey(note.data_cadastro||note.data_emissao);
}
function selectedReportMaterial(){return $("receiptMaterial")?.value||""}
function materialResultFromNotes(start,end,selectedMaterial=""){
	const material_normalizado=selectedMaterial||"";
	const grouped=new Map(),items=notesInReportRange(start,end).filter(note=>!material_normalizado||(String(note.produto||"Sem produto").trim()||"Sem produto")===material_normalizado);
	items.forEach(note=>{
		const material=String(note.produto||"Sem produto").trim()||"Sem produto";
		const current=grouped.get(material)||{material,quantidade_ton:0,quantidade_nfes:0};
		current.quantidade_ton+=Number(note.quantidade||0)/1000;
		current.quantidade_nfes+=1;
		grouped.set(material,current);
	});
	const materiais=[...grouped.values()].map(item=>({...item,quantidade_ton:Number(item.quantidade_ton.toFixed(3))})).sort((a,b)=>b.quantidade_ton-a.quantidade_ton);
	return{inicio:start,fim:end,total_ton:Number(materiais.reduce((sum,item)=>sum+item.quantidade_ton,0).toFixed(3)),total_nfes:items.length,materiais};
}
function sectorResultFromNotes(start,end,selectedMaterial=""){
	const material_normalizado=selectedMaterial||"";
	const grouped=new Map();
	notesInReportRange(start,end).forEach(note=>{
		const local=note.local==="CDMA"||note.local==="PRU"?note.local:null;
		if(!local)return;
		const material=String(note.produto||"Sem produto").trim()||"Sem produto";
		if(material_normalizado&&material!==material_normalizado)return;
		const current=grouped.get(material)||{material,quantidade_cdma_ton:0,quantidade_nfes_cdma:0,quantidade_pru_ton:0,quantidade_nfes_pru:0};
		const quantity=Number(note.quantidade||0)/1000;
		if(local==="CDMA"){current.quantidade_cdma_ton+=quantity;current.quantidade_nfes_cdma+=1}
		if(local==="PRU"){current.quantidade_pru_ton+=quantity;current.quantidade_nfes_pru+=1}
		grouped.set(material,current);
	});
	const materiais=[...grouped.values()].map(item=>({
		...item,
		quantidade_cdma_ton:Number(item.quantidade_cdma_ton.toFixed(3)),
		quantidade_pru_ton:Number(item.quantidade_pru_ton.toFixed(3)),
	})).sort((a,b)=>(b.quantidade_cdma_ton+b.quantidade_pru_ton)-(a.quantidade_cdma_ton+a.quantidade_pru_ton));
	return{inicio:start,fim:end,materiais};
}
function receiptResultFromNotes(start,end,selectedMaterial=""){
	const periodNotes=notesInReportRange(start,end);
	const materiais_disponiveis=[...new Set(periodNotes.map(note=>String(note.produto||"Sem produto").trim()||"Sem produto"))].sort((a,b)=>a.localeCompare(b));
	const material_normalizado=selectedMaterial||"";
	const filteredNotes=material_normalizado?periodNotes.filter(note=>(String(note.produto||"Sem produto").trim()||"Sem produto")===material_normalizado):periodNotes;
	const totals=new Map(),daily=new Map();
	filteredNotes.forEach(note=>{
		const material=String(note.produto||"Sem produto").trim()||"Sem produto";
		const quantity=Number(note.quantidade||0)/1000;
		const key=reportDateKey(note,start,end);
		totals.set(material,(totals.get(material)||0)+quantity);
		if(!daily.has(key))daily.set(key,new Map());
		daily.get(key).set(material,(daily.get(key).get(material)||0)+quantity);
	});
	const totais_materiais=[...totals.entries()].map(([material,total])=>({material,total_ton:Number(total.toFixed(3))})).sort((a,b)=>b.total_ton-a.total_ton);
	const dias=[];
	let current=new Date(`${start.slice(0,10)}T00:00:00`),last=new Date(`${end.slice(0,10)}T00:00:00`);
	while(current<=last){
		const key=dateKey(current);
		const values=daily.get(key)||new Map();
		dias.push({data:key,materiais_ton:Object.fromEntries([...values.entries()].map(([material,total])=>[material,Number(total.toFixed(3))]))});
		current.setDate(current.getDate()+1);
	}
	return{inicio:start,fim:end,material:material_normalizado||null,materiais_disponiveis,totais_materiais,total_ton:Number(totais_materiais.reduce((sum,item)=>sum+item.total_ton,0).toFixed(3)),dias};
}
async function refreshReportNotes(){
	const loadedNotes=await fetchAllNotes(false,buildAllNotesQuery);
	if(loadedNotes===null)return notes;
	notes=loadedNotes;
	applyFilters({resetPage:false});
	return notes;
}
async function renderReports(){
	try{
		const current=getGlobalReportRange();
		if(!current)return;
		setReportLoading(true);
		destroyReports();
		await refreshReportNotes();
		const materialResult=await renderMaterialReport();
		if(materialResult)renderMaterialPie(materialResult);
		await renderSectorReport();
		await renderReceiptReport();
	}catch(error){toast(error.message,true)}finally{setReportLoading(false)}
}
function renderMaterialTable(result){
	$("materialReportTotal").textContent=tons(result.total_ton);
	$("materialReportNotes").textContent=`${new Intl.NumberFormat("pt-BR").format(result.total_nfes)} NF-es`;
	$("materialReportBody").innerHTML=result.materiais.map(item=>`<tr><td>${esc(item.material)}</td><td>${tons(item.quantidade_ton)}</td><td>${new Intl.NumberFormat("pt-BR").format(item.quantidade_nfes)}</td></tr>`).join("");
	$("materialReportEmpty").hidden=result.materiais.length>0;
}
async function renderMaterialReport(){
	const range=getGlobalReportRange();
	if(!range)return;
	const {start,end}=range;
	const material=selectedReportMaterial();
	const result=materialResultFromNotes(start,end,material);
	renderMaterialTable(result);
	return result;
}
async function renderSectorReport(){
	const range=getGlobalReportRange();
	if(!range)return;
	const {start,end}=range;
	const result=sectorResultFromNotes(start,end,selectedReportMaterial());
	$("sectorReportBody").innerHTML=result.materiais.map(item=>`<tr><td>${esc(item.material)}</td><td>${tons(item.quantidade_cdma_ton)}</td><td>${new Intl.NumberFormat("pt-BR").format(item.quantidade_nfes_cdma)}</td><td>${tons(item.quantidade_pru_ton)}</td><td>${new Intl.NumberFormat("pt-BR").format(item.quantidade_nfes_pru)}</td></tr>`).join("");
	$("sectorReportEmpty").hidden=result.materiais.length>0;
}
async function renderReceiptReport(){
	const range=getGlobalReportRange();
	if(!range)return;
	const {start,end}=range,material=selectedReportMaterial();
	const result=receiptResultFromNotes(start,end,material);
	const materialSelect=$("receiptMaterial"),selected=result.material||"";
	materialSelect.innerHTML='<option value="">Todos os materiais</option>'+result.materiais_disponiveis.map(item=>`<option value="${esc(item)}">${esc(item)}</option>`).join("");
	materialSelect.value=selected;
	$("receiptMaterialTotals").innerHTML=`<span>Total: ${tons(result.total_ton)}</span>`+result.totais_materiais.map(item=>`<span>${esc(item.material)}: ${tons(item.total_ton)}</span>`).join("");
	reportCharts.receiptDaily?.destroy();reportCharts.receiptShare?.destroy();
	const hasData=result.total_ton>0;
	$("receiptDailyEmpty").hidden=hasData;$("receiptShareEmpty").hidden=hasData;$("receiptDailyChart").hidden=!hasData;$("receiptShareChart").hidden=!hasData;
	if(!hasData)return;
	const labels=result.dias.map(item=>new Date(`${item.data}T00:00:00`).toLocaleDateString("pt-BR",{day:"2-digit",month:"2-digit"}));
	const materials=result.totais_materiais.map(item=>item.material);
	const datasets=materials.map((item,index)=>({label:item,data:result.dias.map(day=>day.materiais_ton[item]||0),backgroundColor:reportColors[index%reportColors.length],borderRadius:2}));
	reportCharts.receiptDaily=new Chart($("receiptDailyChart").getContext("2d"),{
		type:"bar",
		data:{labels,datasets},
		options:{responsive:true,maintainAspectRatio:false,layout:{padding:{top:30,right:12}},plugins:{chartGradientBackground:{colors:["#eef6ff","#fbfdff","#d8e5f0"]},title:{display:true,text:selected?`Recebimento diário por data de emissão - ${selected}`:"Composição diária por material (data de emissão)",color:"#29292e",font:{size:17,weight:"bold"}},tooltip:{callbacks:{label:context=>`${context.dataset.label}: ${tons(context.raw)}`}}},scales:{x:{stacked:true,title:{display:true,text:"Data de emissão"}},y:{stacked:true,beginAtZero:true,grace:"15%",title:{display:true,text:"Toneladas"},ticks:{callback:value=>new Intl.NumberFormat("pt-BR").format(value)}}}},
		plugins:[chartGradientBackground]
	});
	reportCharts.receiptShare=new Chart($("receiptShareChart").getContext("2d"),{
		type:"doughnut",
		data:{labels:materials,datasets:[{data:result.totais_materiais.map(item=>item.total_ton),backgroundColor:materials.map((_,index)=>reportColors[index%reportColors.length]),borderColor:"#fff",borderWidth:2}]},
		options:{responsive:true,maintainAspectRatio:false,cutout:"58%",layout:{padding:{left:20,right:20,top:8}},plugins:{chartGradientBackground:{colors:["#eef6ff","#fbfdff","#d8e5f0"]},title:{display:true,text:"Participação total por material (data de emissão)",color:"#29292e",font:{size:17,weight:"bold"}},legend:{position:"bottom"},tooltip:{callbacks:{label:context=>`${context.label}: ${tons(context.raw)}`}}}},
		plugins:[chartGradientBackground,pieValueLabels]
	});
}
$("globalReportFilterForm")?.addEventListener("submit",async event=>{
	event.preventDefault();
	await renderReports();
});
async function exportOperationalReport(format){
	const range=getGlobalReportRange();
	if(!range)return;
	const values={
		data_inicio:range.start,
		data_fim:range.end,
		material_inicio:range.start,
		material_fim:range.end,
		setor_inicio:range.start,
		setor_fim:range.end,
		recebimento_inicio:range.start,
		recebimento_fim:range.end,
	};
	const material=selectedReportMaterial();
	if(material){values.material=material;values.recebimento_material=material}
	const button=format==="pdf"?$("exportReportPdf"):$("exportReportExcel"),original=button.textContent;
	button.disabled=true;button.textContent="Gerando...";
	try{
		const params=new URLSearchParams({formato:format,...values});
		const response=await fetch(`/relatorios/exportar/?${params}`,{credentials:"include"});
		if(!response.ok){let message=`Erro ${response.status}`;try{message=(await response.json()).detail||message}catch{}throw new Error(message)}
		const blob=await response.blob(),url=URL.createObjectURL(blob),link=document.createElement("a");
		link.href=url;link.download=`relatorio_operacional.${format}`;document.body.appendChild(link);link.click();link.remove();URL.revokeObjectURL(url);
		toast(`Relatório ${format.toUpperCase()} baixado`);
	}catch(error){toast(error.message,true)}finally{button.disabled=false;button.textContent=original}
}
$("exportReportPdf").onclick=()=>exportOperationalReport("pdf");
$("exportReportExcel").onclick=()=>exportOperationalReport("xlsx");
async function openReportsModal(){
	if(!$("globalReportFilterForm")){toast("Atualize o painel com Ctrl+F5 para carregar a nova tela de relatórios.",true);return}
	$("reportsModalSection").classList.add("maximized");
	if(!$("reportsDialog").open)$("reportsDialog").showModal();
	const range=defaultReportRange();
	if(!$("reportGlobalStart").value)$("reportGlobalStart").value=range.start;
	if(!$("reportGlobalEnd").value)$("reportGlobalEnd").value=range.end;
	await renderReports();
}
$("openReports").addEventListener("click",async event=>{
	event.preventDefault();
	if(!await ensureAuthenticated())return;
	if(!getPermissions().reports){toast("Acesso nao autorizado.",true);return}
	await openReportsModal();
});

const tmeMinutes=value=>{
	const minutes=Math.max(0,Number(value)||0),hours=Math.floor(minutes/60),remaining=minutes-hours*60;
	const formatted=new Intl.NumberFormat("pt-BR",{minimumFractionDigits:0,maximumFractionDigits:1}).format(remaining);
	if(hours&&remaining)return`${hours}h ${formatted}min`;
	if(hours)return`${hours}h`;
	return`${formatted} min`;
};
const canAccessTme=()=>!!getPermissions().tme;
const tmeDateTime=value=>value?new Date(value).toLocaleString("pt-BR",{day:"2-digit",month:"2-digit",year:"numeric",hour:"2-digit",minute:"2-digit"}):"—";
function defaultTmeRange(){const now=new Date(),start=new Date(now.getFullYear(),now.getMonth(),1);return{start:localDateKey(start),end:localDateKey(now)}}
function renderTmeReport(result){
	$("tmeAverage").textContent=tmeMinutes(result.tme_minutos);
	$("tmeMedian").textContent=tmeMinutes(result.mediana_minutos);
	$("tmeLargest").textContent=tmeMinutes(result.maior_intervalo_minutos);
	$("tmeNotes").textContent=new Intl.NumberFormat("pt-BR").format(result.total_notas);
	$("tmeIntervals").textContent=`${new Intl.NumberFormat("pt-BR").format(result.total_intervalos)} intervalo(s)`;
	$("tmeSpan").textContent=tmeMinutes(result.tempo_total_minutos);
	$("tmeContext").textContent=result.total_notas
		?`Da primeira emissão em ${tmeDateTime(result.primeira_emissao)} até a última em ${tmeDateTime(result.ultima_emissao)}.`
		:"Não há notas válidas com data de emissão no período selecionado.";

	const ranking=result.maiores_intervalos||[];
	$("tmeRankingBody").innerHTML=ranking.map((item,index)=>`<tr><td><span class="tme-rank">${index+1}</span></td><td>${tmeDateTime(item.inicio)}</td><td>${tmeDateTime(item.fim)}</td><td>NF ${esc(item.nota_anterior.numero_nf||"—")}</td><td>NF ${esc(item.nota_atual.numero_nf||"—")}</td><td><strong>${tmeMinutes(item.minutos)}</strong></td></tr>`).join("");
	$("tmeRankingEmpty").hidden=ranking.length>0;

	const intervals=result.intervalos||[],topKeys=new Set(ranking.map(item=>`${item.ordem}`));
	$("tmeChartEmpty").hidden=intervals.length>0;
	$("tmeChart").hidden=intervals.length===0;
	if(tmeChart){tmeChart.destroy();tmeChart=null}
	if(!intervals.length)return;
	const context=$("tmeChart").getContext("2d");
	const gradient=context.createLinearGradient(0,0,0,340);gradient.addColorStop(0,"rgba(242,145,41,.32)");gradient.addColorStop(1,"rgba(242,145,41,.02)");
	tmeChart=new Chart(context,{
		type:"line",
		data:{
			labels:intervals.map(item=>tmeDateTime(item.fim)),
			datasets:[{
				label:"Espera entre emissões (min)",data:intervals.map(item=>item.minutos),borderColor:"#e68a22",backgroundColor:gradient,fill:true,tension:.2,borderWidth:2,
				pointRadius:intervals.map(item=>topKeys.has(`${item.ordem}`)?6:2),pointHoverRadius:7,
				pointBackgroundColor:intervals.map(item=>topKeys.has(`${item.ordem}`)?"#c73b36":"#f29129"),pointBorderColor:"#fff",pointBorderWidth:1,
			}]
		},
		options:{responsive:true,maintainAspectRatio:false,interaction:{mode:"index",intersect:false},plugins:{legend:{display:false},tooltip:{callbacks:{title:items=>items[0]?.label||"",label:item=>` Intervalo: ${tmeMinutes(item.raw)}`}}},scales:{x:{ticks:{maxTicksLimit:12,maxRotation:0},grid:{display:false},title:{display:true,text:"Horário da emissão seguinte"}},y:{beginAtZero:true,title:{display:true,text:"Tempo de espera (minutos)"},ticks:{callback:value=>tmeMinutes(value)}}}}
	});
}
async function loadTmeReport(){
	const start=$("tmeStartDate").value,end=$("tmeEndDate").value;
	if(!start||!end){toast("Informe a data inicial e final.",true);return}
	if(start>end){toast("A data inicial deve ser anterior ou igual à data final.",true);return}
	const button=$("applyTmeFilter"),original=button.textContent;button.disabled=true;button.textContent="Analisando...";
	try{
		const params=new URLSearchParams({data_inicio:`${start}T00:00:00`,data_fim:`${end}T23:59:59`});
		const result=await api(`/relatorios/tme/?${params}`);
		renderTmeReport(result);
	}catch(error){toast(error.message,true)}finally{button.disabled=false;button.textContent=original}
}
async function exportTmePdf(){
	const start=$("tmeStartDate").value,end=$("tmeEndDate").value;
	if(!start||!end){toast("Informe a data inicial e final.",true);return}
	if(start>end){toast("A data inicial deve ser anterior ou igual à data final.",true);return}
	const button=$("exportTmePdf"),original=button.textContent;button.disabled=true;button.textContent="Gerando...";
	try{
		const params=new URLSearchParams({data_inicio:`${start}T00:00:00`,data_fim:`${end}T23:59:59`});
		const response=await fetch(`/relatorios/tme/exportar/?${params}`,{credentials:"include"});
		if(!response.ok){let message=`Erro ${response.status}`;try{message=(await response.json()).detail||message}catch{}throw new Error(message)}
		const blob=await response.blob(),url=URL.createObjectURL(blob),link=document.createElement("a");
		link.href=url;link.download=`relatorio_tme_${start}_${end}.pdf`;document.body.appendChild(link);link.click();link.remove();URL.revokeObjectURL(url);
		toast("Relatório TME em PDF baixado");
	}catch(error){toast(error.message,true)}finally{button.disabled=false;button.textContent=original}
}
async function openTmeModal(){
	if(!canAccessTme()){toast("Acesso não autorizado ao Relatório TME.",true);return}
	const range=defaultTmeRange();
	if(!$("tmeStartDate").value)$("tmeStartDate").value=range.start;
	if(!$("tmeEndDate").value)$("tmeEndDate").value=range.end;
	setModalMaximized("tmeModalSection",true);
	if(!$("tmeDialog").open)$("tmeDialog").showModal();
	await loadTmeReport();
}
$("tmeFilterForm")?.addEventListener("submit",async event=>{event.preventDefault();await loadTmeReport()});
$("exportTmePdf")?.addEventListener("click",exportTmePdf);
$("openTmeReport")?.addEventListener("click",async event=>{event.preventDefault();if(!await ensureAuthenticated())return;await openTmeModal()});

function renderTmacReport(result){
	$("tmacAverage").textContent=tmeMinutes(result.media_minutos);$("tmacMedian").textContent=tmeMinutes(result.mediana_minutos);$("tmacP90").textContent=tmeMinutes(result.p90_minutos);$("tmacLargest").textContent=tmeMinutes(result.maior_tempo_minutos);$("tmacNotes").textContent=new Intl.NumberFormat("pt-BR").format(result.total_notas);$("tmacIssues").textContent=`${result.total_inconsistencias} inconsistência(s) desconsiderada(s)`;
	$("tmacContext").textContent=result.total_notas?`${result.total_notas} nota(s) recebida(s) analisadas pelo intervalo entre emissão e bipe.`:"Não há notas válidas recebidas no período selecionado.";
	const ranking=result.maiores_tempos||[];$("tmacRankingBody").innerHTML=ranking.map((item,index)=>`<tr><td><span class="tme-rank">${index+1}</span></td><td>NF ${esc(item.numero_nf||"—")}</td><td title="${esc(item.chave_acesso||"")}">${esc(item.chave_acesso||"—")}</td><td>${tmeDateTime(item.emissao)}</td><td>${tmeDateTime(item.bipe)}</td><td><strong>${tmeMinutes(item.minutos)}</strong></td></tr>`).join("");$("tmacRankingEmpty").hidden=ranking.length>0;
	const allNotes=result.notas||[];$("tmacAllCount").textContent=`${new Intl.NumberFormat("pt-BR").format(allNotes.length)} notas, ordenadas do maior para o menor tempo.`;$("tmacAllBody").innerHTML=allNotes.map((item,index)=>`<tr><td>${index+1}</td><td>NF ${esc(item.numero_nf||"—")}</td><td title="${esc(item.chave_acesso||"")}">${esc(item.chave_acesso||"—")}</td><td>${tmeDateTime(item.emissao)}</td><td>${tmeDateTime(item.bipe)}</td><td><strong>${tmeMinutes(item.minutos)}</strong></td></tr>`).join("");$("tmacAllEmpty").hidden=allNotes.length>0;
	const days=result.dias||[];$("tmacChartEmpty").hidden=days.length>0;$("tmacChart").hidden=days.length===0;if(tmacChart){tmacChart.destroy();tmacChart=null}if(!days.length){if(tmacDetailChart){tmacDetailChart.destroy();tmacDetailChart=null}$("tmacDetailChart").hidden=true;$("tmacDetailChartEmpty").hidden=false;$("tmacDetailCaption").textContent="0 pontos — nenhuma nota fiscal válida.";return}
	tmacChart=new Chart($("tmacChart").getContext("2d"),{data:{labels:days.map(item=>item.data.split("-").reverse().slice(0,2).join("/")),datasets:[{type:"bar",label:"Notas recebidas",data:days.map(item=>item.quantidade_notas),yAxisID:"volume",backgroundColor:"rgba(104,151,186,.32)",borderColor:"#6897ba",borderWidth:1,borderRadius:4},{type:"line",label:"Média",data:days.map(item=>item.media_minutos),yAxisID:"tempo",borderColor:"#f29129",backgroundColor:"#f29129",borderWidth:2.5,tension:.25,pointRadius:3},{type:"line",label:"Mediana",data:days.map(item=>item.mediana_minutos),yAxisID:"tempo",borderColor:"#29292e",backgroundColor:"#29292e",borderWidth:2,tension:.25,pointRadius:2},{type:"line",label:"P90",data:days.map(item=>item.p90_minutos),yAxisID:"tempo",borderColor:"#c73b36",backgroundColor:"#c73b36",borderWidth:2,tension:.25,pointRadius:3}]},options:{responsive:true,maintainAspectRatio:false,interaction:{mode:"index",intersect:false},plugins:{legend:{position:"bottom"},tooltip:{callbacks:{label:item=>item.dataset.yAxisID==="volume"?` ${item.dataset.label}: ${item.raw}`:` ${item.dataset.label}: ${tmeMinutes(item.raw)}`}}},scales:{x:{grid:{display:false},title:{display:true,text:"Dia do recebimento"}},tempo:{beginAtZero:true,position:"left",title:{display:true,text:"Tempo emissão até bipe"},ticks:{callback:value=>tmeMinutes(value)}},volume:{beginAtZero:true,position:"right",grid:{drawOnChartArea:false},title:{display:true,text:"Quantidade de notas"},ticks:{precision:0}}}}});
	const chronological=[...allNotes].sort((a,b)=>new Date(a.bipe)-new Date(b.bipe)||Number(a.id)-Number(b.id));$("tmacDetailCaption").textContent=`${new Intl.NumberFormat("pt-BR").format(chronological.length)} pontos — um para cada nota fiscal.`;$("tmacDetailChartEmpty").hidden=chronological.length>0;$("tmacDetailChart").hidden=chronological.length===0;if(tmacDetailChart){tmacDetailChart.destroy();tmacDetailChart=null}if(chronological.length){tmacDetailChart=new Chart($("tmacDetailChart").getContext("2d"),{type:"line",data:{labels:chronological.map(item=>item.numero_nf||item.chave_acesso||item.id),datasets:[{label:"Tempo até o recebimento",data:chronological.map(item=>item.minutos),borderColor:"rgba(242,145,41,.35)",backgroundColor:chronological.map(item=>item.minutos>=result.p90_minutos?"#c73b36":"#f29129"),pointRadius:chronological.length>800?1.5:chronological.length>300?2.5:3.5,pointHoverRadius:6,borderWidth:1,showLine:true,tension:0}]},options:{responsive:true,maintainAspectRatio:false,interaction:{mode:"nearest",intersect:true},plugins:{legend:{display:false},tooltip:{callbacks:{title:items=>{const note=chronological[items[0].dataIndex];return`NF ${note.numero_nf||"—"}`},label:item=>{const note=chronological[item.dataIndex];return[`Tempo: ${tmeMinutes(note.minutos)}`,`Emissão: ${tmeDateTime(note.emissao)}`,`Bipe: ${tmeDateTime(note.bipe)}`,`Chave: ${note.chave_acesso||"—"}`]}}}},scales:{x:{ticks:{autoSkip:true,maxTicksLimit:18,maxRotation:0},grid:{display:false},title:{display:true,text:"Notas em ordem cronológica de recebimento"}},y:{beginAtZero:true,title:{display:true,text:"Tempo entre emissão e bipe"},ticks:{callback:value=>tmeMinutes(value)}}}}})}
}
async function loadTmacReport(){const start=$("tmacStartDate").value,end=$("tmacEndDate").value;if(!start||!end){toast("Informe a data inicial e final.",true);return}if(start>end){toast("A data inicial deve ser anterior ou igual à data final.",true);return}const button=$("applyTmacFilter"),original=button.textContent;button.disabled=true;button.textContent="Analisando...";try{const params=new URLSearchParams({data_inicio:`${start}T00:00:00`,data_fim:`${end}T23:59:59`});renderTmacReport(await api(`/relatorios/tmac-recebimento/?${params}`))}catch(error){toast(error.message,true)}finally{button.disabled=false;button.textContent=original}}
async function exportTmacPdf(){const start=$("tmacStartDate").value,end=$("tmacEndDate").value;if(!start||!end){toast("Informe a data inicial e final.",true);return}if(start>end){toast("A data inicial deve ser anterior ou igual à data final.",true);return}const button=$("exportTmacPdf"),original=button.textContent;button.disabled=true;button.textContent="Gerando...";try{const params=new URLSearchParams({data_inicio:`${start}T00:00:00`,data_fim:`${end}T23:59:59`}),response=await fetch(`/relatorios/tmac-recebimento/exportar/?${params}`,{credentials:"include"});if(!response.ok){let message=`Erro ${response.status}`;try{message=(await response.json()).detail||message}catch{}throw new Error(message)}const blob=await response.blob(),url=URL.createObjectURL(blob),link=document.createElement("a");link.href=url;link.download=`relatorio_tmac_recebimento_${start}_${end}.pdf`;document.body.appendChild(link);link.click();link.remove();URL.revokeObjectURL(url);toast("Relatório TMAC em PDF baixado")}catch(error){toast(error.message,true)}finally{button.disabled=false;button.textContent=original}}
async function openTmacModal(){if(!getPermissions().tmac){toast("Acesso não autorizado ao Relatório TMAC.",true);return}const range=defaultTmeRange();if(!$("tmacStartDate").value)$("tmacStartDate").value=range.start;if(!$("tmacEndDate").value)$("tmacEndDate").value=range.end;setModalMaximized("tmacModalSection",true);if(!$("tmacDialog").open)$("tmacDialog").showModal();await loadTmacReport()}
$("tmacFilterForm")?.addEventListener("submit",async event=>{event.preventDefault();await loadTmacReport()});$("exportTmacPdf")?.addEventListener("click",exportTmacPdf);$("openTmacReport")?.addEventListener("click",async event=>{event.preventDefault();if(!await ensureAuthenticated())return;await openTmacModal()});

const throughputTon=value=>`${new Intl.NumberFormat("pt-BR",{minimumFractionDigits:0,maximumFractionDigits:3}).format(Number(value)||0)} TON`;
const throughputMonths=["Jan","Fev","Mar","Abr","Mai","Jun","Jul","Ago","Set","Out","Nov","Dez"];
function replaceThroughputChart(key,canvasId,config){throughputCharts[key]?.destroy();throughputCharts[key]=new Chart($(canvasId).getContext("2d"),config)}
function throughputBarOptions(xTitle,average=0){return{responsive:true,maintainAspectRatio:false,interaction:{mode:"index",intersect:false},plugins:{legend:{position:"bottom"},tooltip:{callbacks:{label:item=>` ${item.dataset.label}: ${throughputTon(item.raw)}`}},throughputAverageLine:{average}},scales:{x:{grid:{display:false},title:{display:true,text:xTitle}},y:{beginAtZero:true,title:{display:true,text:"Toneladas"},ticks:{callback:value=>new Intl.NumberFormat("pt-BR").format(value)}}}}}
const throughputAverageLine={id:"throughputAverageLine",afterDraw(chart,_args,options){const average=Number(options.average||0);if(!average||!chart.scales.y)return;const{ctx,chartArea:{left,right},scales:{y}}=chart,yPos=y.getPixelForValue(average);ctx.save();ctx.strokeStyle="#c73b36";ctx.setLineDash([6,4]);ctx.lineWidth=1.5;ctx.beginPath();ctx.moveTo(left,yPos);ctx.lineTo(right,yPos);ctx.stroke();ctx.fillStyle="#c73b36";ctx.font="bold 11px Arial";ctx.fillText(`Média: ${throughputTon(average)}`,left+6,yPos-6);ctx.restore()}};
function renderThroughputReport(prefix,result){const title=prefix==="tphb"?"bipada":"emitida";$(prefix+"Total").textContent=throughputTon(result.total_toneladas_dia);$(prefix+"Average").textContent=throughputTon(result.media_toneladas_hora);$(prefix+"Peak").textContent=throughputTon(result.pico_toneladas_hora);$(prefix+"PeakHour").textContent=result.hora_pico?`pico às ${result.hora_pico}`:"sem movimento";$(prefix+"Notes").textContent=new Intl.NumberFormat("pt-BR").format(result.total_notas_dia);$(prefix+"Window").textContent=`${result.horas_analisadas}h`;$(prefix+"Events").textContent=result.primeiro_evento?`${tmeDateTime(result.primeiro_evento)} até ${tmeDateTime(result.ultimo_evento)}`:"sem eventos";$(prefix+"Context").textContent=result.total_notas_dia?`${result.total_notas_dia} nota(s), total de ${throughputTon(result.total_toneladas_dia)} ${title} em ${result.data.split("-").reverse().join("/")}.`:`Nenhuma tonelada ${title} encontrada na data escolhida.`;$(prefix+"MonthCaption").textContent=`Média de ${throughputTon(result.media_diaria_mes)} em ${result.dias_com_movimento_mes} dia(s) com movimento.`;
	const hourly=result.horas||[],month=result.dias_mes||[],year=result.meses_ano||[];$(prefix+"HourlyEmpty").hidden=hourly.length>0;$(prefix+"HourlyChart").hidden=!hourly.length;if(throughputCharts[prefix+"Hourly"]){throughputCharts[prefix+"Hourly"].destroy();delete throughputCharts[prefix+"Hourly"]}if(hourly.length)replaceThroughputChart(prefix+"Hourly",prefix+"HourlyChart",{type:"bar",data:{labels:hourly.map(item=>item.rotulo),datasets:[{label:"Toneladas por hora",data:hourly.map(item=>item.toneladas),backgroundColor:"rgba(242,145,41,.72)",borderColor:"#e68a22",borderWidth:1,borderRadius:4}]},options:throughputBarOptions("Hora"),plugins:[throughputAverageLine]});
	const monthHasData=month.some(item=>item.toneladas>0);$(prefix+"MonthEmpty").hidden=monthHasData;$(prefix+"MonthChart").hidden=!monthHasData;if(throughputCharts[prefix+"Month"]){throughputCharts[prefix+"Month"].destroy();delete throughputCharts[prefix+"Month"]}if(monthHasData)replaceThroughputChart(prefix+"Month",prefix+"MonthChart",{type:"bar",data:{labels:month.map(item=>String(item.dia).padStart(2,"0")),datasets:[{label:"Total diário",data:month.map(item=>item.toneladas),backgroundColor:"rgba(104,151,186,.55)",borderColor:"#6897ba",borderWidth:1,borderRadius:3}]},options:throughputBarOptions("Dia do mês",result.media_diaria_mes),plugins:[throughputAverageLine]});
	const yearHasData=year.some(item=>item.media_toneladas_dia>0);$(prefix+"YearEmpty").hidden=yearHasData;$(prefix+"YearChart").hidden=!yearHasData;if(throughputCharts[prefix+"Year"]){throughputCharts[prefix+"Year"].destroy();delete throughputCharts[prefix+"Year"]}if(yearHasData)replaceThroughputChart(prefix+"Year",prefix+"YearChart",{type:"bar",data:{labels:year.map(item=>throughputMonths[item.mes-1]),datasets:[{label:"Média diária do mês",data:year.map(item=>item.media_toneladas_dia),backgroundColor:"rgba(41,41,46,.72)",borderColor:"#29292e",borderWidth:1,borderRadius:4}]},options:throughputBarOptions("Mês"),plugins:[throughputAverageLine]})}
async function loadThroughputReport(prefix){const selected=$(prefix+"Date").value;if(!selected){toast("Escolha a data do relatório.",true);return}const button=$("apply"+prefix[0].toUpperCase()+prefix.slice(1)+"Filter"),original=button.textContent;button.disabled=true;button.textContent="Calculando...";try{renderThroughputReport(prefix,await api(`/relatorios/${prefix}/?data=${encodeURIComponent(selected)}`))}catch(error){toast(error.message,true)}finally{button.disabled=false;button.textContent=original}}
async function exportThroughputPdf(prefix){const selected=$(prefix+"Date").value;if(!selected){toast("Escolha a data do relatório.",true);return}const button=$("export"+prefix[0].toUpperCase()+prefix.slice(1)+"Pdf"),original=button.textContent;button.disabled=true;button.textContent="Gerando...";try{const response=await fetch(`/relatorios/${prefix}/exportar/?data=${encodeURIComponent(selected)}`,{credentials:"include"});if(!response.ok){let message=`Erro ${response.status}`;try{message=(await response.json()).detail||message}catch{}throw new Error(message)}const blob=await response.blob(),url=URL.createObjectURL(blob),link=document.createElement("a");link.href=url;link.download=`relatorio_${prefix}_${selected}.pdf`;document.body.appendChild(link);link.click();link.remove();URL.revokeObjectURL(url);toast(`Relatório ${prefix.toUpperCase()} em PDF baixado`)}catch(error){toast(error.message,true)}finally{button.disabled=false;button.textContent=original}}
async function openThroughputModal(prefix){if(!getPermissions()[prefix]){toast("Acesso não autorizado ao relatório.",true);return}if(!$(prefix+"Date").value)$(prefix+"Date").value=localDateKey(new Date());setModalMaximized(prefix+"ModalSection",true);if(!$(prefix+"Dialog").open)$(prefix+"Dialog").showModal();await loadThroughputReport(prefix)}
for(const prefix of ["tphb","tphe"]){$(prefix+"FilterForm")?.addEventListener("submit",async event=>{event.preventDefault();await loadThroughputReport(prefix)});$("export"+prefix[0].toUpperCase()+prefix.slice(1)+"Pdf")?.addEventListener("click",()=>exportThroughputPdf(prefix));$("open"+prefix[0].toUpperCase()+prefix.slice(1)+"Report")?.addEventListener("click",async event=>{event.preventDefault();if(!await ensureAuthenticated())return;await openThroughputModal(prefix)})}

