/* Acompanhamento somente de leitura; calculos e consultas ficam no backend. */
(() => {
    const inputFields = [
        ["recebimentoBipStart", "bip_inicio"], ["recebimentoBipEnd", "bip_fim"],
        ["recebimentoIssueStart", "emissao_inicio"], ["recebimentoIssueEnd", "emissao_fim"],
    ];
    const groupNames = { a1br: "A1BR", a2br: "A2BR" };
    const number = new Intl.NumberFormat("pt-BR", { minimumFractionDigits: 3, maximumFractionDigits: 3 });
    const integer = new Intl.NumberFormat("pt-BR");
    const percent = new Intl.NumberFormat("pt-BR", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
    let controller = null, requestId = 0, delayTimer = null, refreshTimer = null;
    const dialog = $("recebimentoReportDialog");
    const allowed = () => !!currentUser?.permissions?.modules?.metas;
    const displayDate = value => value.split("-").reverse().join("/");
    const tonsValue = value => value == null ? "Não informada" : `${number.format(Number(value))} TON`;
    const marker = group => `<span class="receiving-marker ${group}" aria-hidden="true"></span>`;

    function readFilters() {
        const values = Object.fromEntries(inputFields.map(([id, key]) => [key, $(id).value]));
        for (const [prefix, label] of [["bip", "Bip"], ["emissao", "Emissão"]]) {
            const start = values[prefix + "_inicio"], end = values[prefix + "_fim"];
            if (Boolean(start) !== Boolean(end)) return { error: `Preencha as datas inicial e final de ${label}.` };
            if (start && start > end) return { error: `A data inicial de ${label} deve ser anterior ou igual à final.` };
        }
        if (inputFields.some(([id]) => !$(id).validity.valid)) return { error: "Use datas entre 2000 e 2100." };
        if (!values.bip_inicio && !values.emissao_inicio) return { error: "Preencha as datas inicial e final de Bip e/ou Emissão para consultar os dados." };
        return { values };
    }

    function setStatus(text, error = false) {
        $("recebimentoReportStatus").textContent = text;
        $("recebimentoReportStatus").classList.toggle("error", error);
    }

    function showEmpty(text) {
        $("recebimentoReportResults").hidden = true;
        $("recebimentoReportEmpty").hidden = false;
        $("recebimentoReportEmpty").textContent = text;
        $("recebimentoLastUpdate").textContent = "";
    }

    function cancelRequest() {
        controller?.abort();
        controller = null;
        requestId++;
        $("recebimentoReportSection").setAttribute("aria-busy", "false");
        $("recebimentoReportRefresh").disabled = false;
    }

    function periodLabel(start, end) {
        return start === end ? `Data: ${displayDate(start)}` : `Período: ${displayDate(start)} a ${displayDate(end)}`;
    }

    function targetDetails(target) {
        const details = [];
        if (target.dias_com_ajuste) details.push(`${target.dias_com_ajuste} dia(s) com ajuste`);
        if (target.dias_sem_meta) details.push(`${target.dias_sem_meta} dia(s) sem meta`);
        if (target.dias_meta_negativa) details.push("Meta negativa: revisar planejamento");
        return details.length ? `<small>${esc(details.join(" · "))}</small>` : "";
    }

    function monthlyUnit(item) {
        const group = item.unidade.toLowerCase(), target = item.meta;
        let balance;
        if (target.toneladas == null) balance = "Sem meta informada";
        else if (target.dias_meta_negativa) balance = "Meta negativa: revisar planejamento";
        else if (Number(item.excedente_ton) > 0) balance = `Superou em ${tonsValue(item.excedente_ton)}`;
        else if (Number(item.faltam_ton) === 0) balance = `Meta atingida · Faltam ${tonsValue(item.faltam_ton)}`;
        else balance = `Faltam ${tonsValue(item.faltam_ton)}`;
        const percentage = item.percentual == null ? "Sem percentual" : `${percent.format(Number(item.percentual))}%`;
        const progress = item.percentual == null ? "" : `<div class="receiving-progress" role="progressbar" aria-label="Cumprimento da meta ${item.unidade}" aria-valuemin="0" aria-valuemax="100" aria-valuenow="${Math.min(100, Math.max(0, Number(item.percentual)))}" aria-valuetext="${esc(percentage)}"><span style="width:${Math.min(100, Math.max(0, Number(item.percentual)))}%"></span></div>`;
        return `<div class="receiving-month-unit"><div class="receiving-line"><strong>${marker(group)}${item.unidade}</strong><span>${tonsValue(item.realizado_ton)} <span class="receiving-separator">/</span> ${tonsValue(target.toneladas)}</span></div><div class="receiving-month-balance"><span>${esc(balance)}</span><strong>${esc(percentage)}</strong></div>${progress}${targetDetails(target)}</div>`;
    }

    function render(result) {
        const filters = result.filtros;
        const start = result.referencia === "bip" ? filters.bip_inicio : filters.emissao_inicio;
        const end = result.referencia === "bip" ? filters.bip_fim : filters.emissao_fim;
        const basis = result.referencia === "bip" ? "Bip" : "Emissão";
        const updated = new Date(result.gerado_em);
        $("recebimentoPreviewPeriod").textContent = `${periodLabel(start, end)} · ${basis}`;
        $("recebimentoTargetTitle").textContent = start === end ? "Meta dia" : "Meta do período";
        $("recebimentoTargetPeriod").textContent = periodLabel(start, end);
        $("recebimentoPreviewRows").innerHTML = result.previa.map(item => `<div class="receiving-line"><strong>${marker(item.grupo)}${groupNames[item.grupo]}</strong><span>${integer.format(item.notas)} nota(s) <span class="receiving-separator">/</span> ${tonsValue(item.toneladas)}</span></div>`).join("");
        $("recebimentoTargetRows").innerHTML = result.metas_periodo.map(item => `<div class="receiving-target-row"><div class="receiving-line"><strong>${marker(item.unidade.toLowerCase())}${item.unidade}</strong><span>${tonsValue(item.toneladas)}</span></div>${targetDetails(item)}</div>`).join("");
        $("recebimentoMonthlyRows").innerHTML = result.meses.map(month => {
            const label = new Date(month.ano, month.mes - 1, 1).toLocaleDateString("pt-BR", { month: "long", year: "numeric" });
            return `<section class="receiving-month"><h4>${esc(label)}</h4><p class="receiving-period">Realizado por ${basis} de ${displayDate(month.realizado_inicio)} a ${displayDate(month.realizado_fim)} · meta do mesmo período</p>${month.unidades.map(monthlyUnit).join("")}</section>`;
        }).join("");
        const warnings = [];
        if (!result.previa.some(item => item.notas > 0)) warnings.push("Nenhuma nota dos grupos A1BR/A2BR foi encontrada no período da prévia.");
        if (result.notas_nao_classificadas) warnings.push(`${integer.format(result.notas_nao_classificadas)} nota(s) do período não entram nos dois grupos de produto deste relatório.`);
        if (result.notas_sem_peso_valido) warnings.push(`${integer.format(result.notas_sem_peso_valido)} nota(s) classificadas têm peso ausente ou inválido: entram na contagem, sem somar toneladas.`);
        const monthlyUnknown = result.meses.reduce((sum, month) => sum + month.notas_nao_classificadas, 0);
        const monthlyWeight = result.meses.reduce((sum, month) => sum + month.notas_sem_peso_valido, 0);
        if (monthlyUnknown > result.notas_nao_classificadas) warnings.push(`No acumulado mensal, ${integer.format(monthlyUnknown)} nota(s) não correspondem aos grupos do relatório.`);
        if (monthlyWeight > result.notas_sem_peso_valido) warnings.push(`No acumulado mensal, ${integer.format(monthlyWeight)} nota(s) classificadas não têm peso válido.`);
        $("recebimentoWarnings").textContent = warnings.join(" ");
        $("recebimentoWarnings").hidden = !warnings.length;
        $("recebimentoLastUpdate").textContent = `Atualizado no computador em ${updated.toLocaleString("pt-BR")} · atualização automática a cada 30 s`;
        $("recebimentoReportEmpty").hidden = true;
        $("recebimentoReportResults").hidden = false;
        setStatus(`Consulta concluída. Referência: ${basis}. ${filters.bip_inicio && filters.emissao_inicio ? "Bip e Emissão aplicados em conjunto." : ""}`);
    }

    async function refresh(automatic = false) {
        if (!dialog.open || !allowed() || (automatic && controller)) return;
        const { values, error } = readFilters();
        if (error) { cancelRequest(); setStatus(error); showEmpty("Complete os filtros para preencher os quadros automaticamente."); return; }
        cancelRequest();
        const id = requestId;
        controller = new AbortController();
        const signal = controller.signal;
        $("recebimentoReportSection").setAttribute("aria-busy", "true");
        $("recebimentoReportRefresh").disabled = true;
        setStatus("Consultando notas e metas no banco de dados…");
        try {
            const params = new URLSearchParams(Object.entries(values).filter(([, value]) => value));
            params.set("gerado_em_cliente", new Date().toISOString());
            const response = await fetch(`/metas/recebimento/acompanhamento/?${params}`, { credentials: "include", cache: "no-store", signal });
            const data = await response.json();
            if (!response.ok) {
                const detail = Array.isArray(data.detail) ? data.detail.map(item => item.msg).join("; ") : data.detail;
                throw new Error(detail || `Erro ${response.status}`);
            }
            if (id === requestId && dialog.open) render(data);
        } catch (error) {
            if (error.name !== "AbortError" && id === requestId) {
                setStatus(error.message || "Não foi possível consultar o acompanhamento.", true);
                showEmpty("Não foi possível atualizar. Confira os filtros e tente novamente.");
            }
        } finally {
            if (id === requestId) {
                controller = null;
                $("recebimentoReportSection").setAttribute("aria-busy", "false");
                $("recebimentoReportRefresh").disabled = false;
            }
        }
    }

    function openReport() {
        if (!allowed()) { toast("Acesso não autorizado ao módulo Metas.", true); return; }
        if (!dialog.open) dialog.showModal();
        setModalMaximized("recebimentoReportSection", true);
        refresh();
        clearInterval(refreshTimer);
        refreshTimer = setInterval(() => { if (!document.hidden) refresh(true); }, 30000);
    }

    function closeReport() {
        clearTimeout(delayTimer);
        clearInterval(refreshTimer);
        cancelRequest();
        dialog.close();
        setModalMaximized("recebimentoReportSection", false);
    }

    $("openRecebimentoAcompanhamento").addEventListener("click", openReport);
    $("recebimentoReportRefresh").addEventListener("click", () => refresh());
    $("recebimentoReportClear").addEventListener("click", () => {
        inputFields.forEach(([id]) => { $(id).value = ""; });
        refresh();
    });
    inputFields.forEach(([id]) => $(id).addEventListener("change", () => {
        cancelRequest();
        clearTimeout(delayTimer);
        showEmpty("Aplicando o período selecionado…");
        delayTimer = setTimeout(() => refresh(), 250);
    }));
    $("recebimentoReportClose").addEventListener("click", closeReport);
    $("recebimentoReportFooterClose").addEventListener("click", closeReport);
    dialog.addEventListener("cancel", event => { event.preventDefault(); closeReport(); });
})();
