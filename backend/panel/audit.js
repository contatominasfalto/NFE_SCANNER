/* Rastreabilidade paginada: pesquisa e exportacao em todo o historico. */
(() => {
    const dialog = $("auditDialog"), number = new Intl.NumberFormat("pt-BR");
    let page = 1, pages = 1, total = 0, upperId = null, busy = false;
    let controller = null, requestId = 0, timer = null, exporting = false;
    const date = value => value ? new Date(value).toLocaleString("pt-BR") : "—";
    const search = () => $("auditSearch").value.trim();
    const size = () => Number($("auditPageSize").value);

    function controls() {
        $("auditFirst").disabled = busy || page <= 1;
        $("auditPrevious").disabled = busy || page <= 1;
        $("auditNext").disabled = busy || page >= pages;
        $("auditLast").disabled = busy || page >= pages;
        $("reloadAudit").disabled = busy;
        $("exportAuditExcel").disabled = busy || exporting || !total;
        $("auditPageLabel").textContent = `Página ${number.format(page)} de ${number.format(pages)}`;
        $("auditModalSection").setAttribute("aria-busy", String(busy));
    }

    function params(requestedPage, pageSize, query, anchor) {
        const result = new URLSearchParams({pagina:requestedPage, por_pagina:pageSize});
        if (query) result.set("busca", query);
        if (anchor != null) result.set("ate_id", anchor);
        return result;
    }

    async function load(reset = false) {
        clearTimeout(timer);
        if (reset) {page = 1; upperId = null;}
        controller?.abort();
        controller = new AbortController();
        const id = ++requestId;
        busy = true; controls();
        $("auditSummary").textContent = "Carregando eventos...";
        // Nunca deixar linhas de outra pesquisa aparentarem pertencer ao resultado atual.
        $("auditTableBody").replaceChildren();
        $("auditEmpty").hidden = true;
        try {
            const result = await api(`/auditoria/pagina/?${params(page, size(), search(), upperId)}`, {signal:controller.signal, cache:"no-store"});
            if (id !== requestId || !dialog.open) return;
            page = result.pagina; pages = result.paginas; total = result.total; upperId = result.ate_id;
            const first = total ? (page - 1) * size() + 1 : 0, last = first ? first + result.itens.length - 1 : 0;
            $("auditSummary").innerHTML = `<strong>Exibindo ${number.format(first)}–${number.format(last)} de ${number.format(total)} evento(s)</strong><span>Do mais recente para o mais antigo</span>`;
            $("auditTableBody").innerHTML = result.itens.map(log => `<tr><td><strong>${date(log.created_at)}</strong></td><td><span class="audit-user">${esc(log.usuario)}</span></td><td><span class="audit-action">${esc(log.acao)}</span></td><td>${esc(log.area)}</td><td>${esc(log.entidade || "—")}${log.entidade_id ? ` #${esc(log.entidade_id)}` : ""}</td><td>${esc(log.descricao)}</td><td><div class="audit-details">${esc(log.detalhes || "—")}</div></td></tr>`).join("");
            $("auditEmpty").textContent = search() ? "Nenhuma modificação encontrada para esta pesquisa." : "Nenhuma modificação registrada até o momento.";
            $("auditEmpty").hidden = total > 0;
            $("auditTableWrap").scrollTop = 0;
        } catch (error) {
            if (id !== requestId || error.name === "AbortError") return;
            total = 0;
            $("auditSummary").textContent = "Não foi possível carregar a rastreabilidade.";
            $("auditEmpty").textContent = error.message;
            $("auditEmpty").hidden = false;
        } finally {
            if (id === requestId) {busy = false; controls();}
        }
    }

    async function exportExcel() {
        if (busy || exporting || !total) return;
        exporting = true; controls();
        const button = $("exportAuditExcel"), label = button.textContent;
        const query = search(), anchor = upperId, expected = total;
        button.textContent = "Preparando Excel...";
        try {
            const logs = [];
            for (let p = 1; ; p++) {
                const result = await api(`/auditoria/pagina/?${params(p, 500, query, anchor)}`, {cache:"no-store"});
                if (!dialog.open || !getPermissions().audit) return;
                if (result.total !== expected || result.pagina !== p) throw new Error("O histórico mudou. Atualize e tente exportar novamente.");
                logs.push(...result.itens);
                if (p >= result.paginas) break;
                button.textContent = `Preparando ${number.format(logs.length)} de ${number.format(expected)}...`;
            }
            if (logs.length !== expected) throw new Error("Exportação incompleta. Tente novamente.");
            const columns = ["Data e hora","Usuário","Ação","Onde fez","Registro","O que fez","Detalhes"];
            const row = cells => `<Row>${cells.map(value => excelCell(value)).join("")}</Row>`;
            const rows = logs.map(log => row([date(log.created_at), log.usuario, log.acao, log.area,
                `${log.entidade || "—"}${log.entidade_id ? ` #${log.entidade_id}` : ""}`, log.descricao, log.detalhes || "—"])).join("");
            const workbook = `<?xml version="1.0" encoding="UTF-8"?><?mso-application progid="Excel.Sheet"?><Workbook xmlns="urn:schemas-microsoft-com:office:spreadsheet" xmlns:ss="urn:schemas-microsoft-com:office:spreadsheet"><Worksheet ss:Name="Rastreabilidade"><Table>${row(["Rastreabilidade", `${logs.length} evento(s)`, query])}${row(columns)}${rows}</Table></Worksheet></Workbook>`;
            const url = URL.createObjectURL(new Blob([workbook], {type:"application/vnd.ms-excel;charset=utf-8"}));
            const link = document.createElement("a");
            link.href = url; link.download = `rastreabilidade_${new Date().toISOString().slice(0,10)}.xls`;
            document.body.appendChild(link); link.click(); link.remove(); URL.revokeObjectURL(url);
            toast("Excel de rastreabilidade baixado");
        } catch (error) {toast(error.message, true);}
        finally {exporting = false; button.textContent = label; controls();}
    }

    $("openAudit").onclick = () => {
        if (!getPermissions().audit) return;
        setModalMaximized("auditModalSection", true);
        if (!dialog.open) dialog.showModal();
        load(true);
    };
    $("auditSearchForm").onsubmit = event => {event.preventDefault(); load(true);};
    $("auditSearch").oninput = () => {
        controller?.abort(); ++requestId;
        busy = true; controls();
        timer && clearTimeout(timer);
        timer = setTimeout(() => load(true), 450);
    };
    $("auditClearSearch").onclick = () => {$("auditSearch").value = ""; load(true);};
    $("auditPageSize").onchange = () => load(true);
    $("reloadAudit").onclick = () => load(true);
    $("auditFirst").onclick = () => {page = 1; load();};
    $("auditPrevious").onclick = () => {page--; load();};
    $("auditNext").onclick = () => {page++; load();};
    $("auditLast").onclick = () => {page = pages; load();};
    $("exportAuditExcel").onclick = exportExcel;
    dialog.addEventListener("close", () => {clearTimeout(timer); controller?.abort(); ++requestId; busy = false;});
})();
