/* Acompanhamento somente de leitura; calculos e consultas ficam no backend. */
(() => {
    const groupNames = { a1br: "A1BR", a2br: "A2BR", a2br_pru: "A2BR PRU" };
    // Reativar como true para voltar a exibir os campos auxiliares ocultados a pedido.
    const showSupplementaryFields = false;
    const supplementaryStyle = showSupplementaryFields ? "" : ' style="display:none"';
    const integer = new Intl.NumberFormat("pt-BR");
    let controller = null, requestId = 0, busy = false, ready = false;
    const dialog = $("recebimentoReportDialog");
    const allowed = () => !!currentUser?.permissions?.modules?.whatsapp_report;
    const displayDate = value => value.split("-").reverse().join("/");
    const tonsValue = value => value == null ? "Não informada" : `${formatReportDecimal(value)} TON`;
    const marker = group => `<span class="receiving-marker ${group}" aria-hidden="true"></span>`;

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

    }

    function targetDetails(target) {
        const details = [];
        if (target.dias_com_ajuste && showSupplementaryFields) details.push(`${target.dias_com_ajuste} dia(s) com ajuste`);
        if (target.dias_sem_meta && showSupplementaryFields) details.push(`${target.dias_sem_meta} dia(s) sem meta`);
        if (target.dias_meta_negativa) details.push("Meta negativa: revisar planejamento");
        return details.length ? `<small>${esc(details.join(" · "))}</small>` : "";
    }

    // Filtrar pela apresentacao evita imprimir 0 TON apos arredondar valores pequenos.
    const visibleTon = value => value != null && formatReportDecimal(value) !== "0";
    const visiblePercent = value => value != null && Number(value) !== 0;

    function noteVolume(item) {
        return [item.notas > 0 ? `${integer.format(item.notas)} nota(s)` : "", visibleTon(item.toneladas) ? tonsValue(item.toneladas) : ""].filter(Boolean).join(" / ");
    }

    function comparisonValues(actual, goal) {
        const hasActual = visibleTon(actual), hasGoal = visibleTon(goal);
        if (hasActual && hasGoal) return `${tonsValue(actual)} / ${tonsValue(goal)}`;
        if (hasActual) return `Realizado: ${tonsValue(actual)}`;
        if (hasGoal) return `Meta: ${tonsValue(goal)}`;
        return "";
    }

    function dailyTarget(item) {
        const achieved = item.meta_batida;
        const progressValue = achieved ? item.realizado_ton : item.pendente_ton;
        const hasGoal = visibleTon(item.toneladas), hasPending = visibleTon(progressValue);
        if (!hasGoal) return "";
        const goal = hasGoal ? `<span class="receiving-daily-goal" aria-label="Meta diária: ${tonsValue(item.toneladas)}">${formatReportDecimal(item.toneladas, 2)} TON</span>` : "";
        const pending = showSupplementaryFields && hasPending ? `<div class="receiving-daily-pending${achieved ? " is-achieved" : ""}"><strong>${achieved ? "Meta Batida" : "Pendente"}</strong><span>${tonsValue(progressValue)}</span></div>` : "";
        return `<div class="receiving-target-row"><div class="receiving-line receiving-daily-heading"><strong>${marker(item.unidade.toLowerCase())}${item.unidade}</strong>${goal}</div>${pending}${targetDetails(item)}</div>`;
    }

    function monthlyUnit(item) {
        const target = item.meta, values = comparisonValues(item.realizado_ton, target.toneladas);
        if (!values) return "";
        let balance = "";
        if (target.dias_meta_negativa) balance = "Meta negativa: revisar planejamento";
        else if (visibleTon(item.excedente_ton)) balance = `Superou em ${tonsValue(item.excedente_ton)}`;
        else if (visibleTon(item.faltam_ton)) balance = `Faltam ${tonsValue(item.faltam_ton)}`;
        const percentage = visiblePercent(item.percentual) ? `${formatReportDecimal(item.percentual, 2)}%` : "";
        const progress = percentage ? `<div class="receiving-progress" role="progressbar" aria-label="Cumprimento da meta ${item.unidade}" aria-valuemin="0" aria-valuemax="100" aria-valuenow="${Math.min(100, Math.max(0, Number(item.percentual)))}" aria-valuetext="${esc(percentage)}"><span style="width:${Math.min(100, Math.max(0, Number(item.percentual)))}%"></span></div>` : "";
        const label = item.unidade === "A2BR" ? "A2BR (CDMA + PRU)" : item.unidade;
        return `<div class="receiving-month-unit"><div class="receiving-line"><strong>${marker(item.unidade.toLowerCase())}${label}</strong><span>${values}</span></div>${balance || percentage ? `<div class="receiving-month-balance">${balance ? `<span>${esc(balance)}</span>` : ""}${percentage ? `<strong>${esc(percentage)}</strong>` : ""}</div>` : ""}${progress}${targetDetails(target)}</div>`;
    }

    function monthlyTotal(total) {
        const values = comparisonValues(total.realizado_ton, total.meta_ton);
        return values ? `<div class="receiving-comparison-total"><div class="receiving-line receiving-total"><strong>Total</strong><span>${values}</span></div></div>` : "";
    }

    function render(result) {
        const start = result.gerado_em.slice(0, 10);
        const basis = "Bip";
        const updated = new Date(result.gerado_em);
        const generatedTime = updated.toLocaleTimeString("pt-BR", {
            timeZone: "America/Sao_Paulo", hour: "2-digit", minute: "2-digit", hourCycle: "h23",
        });
        $("recebimentoPreviewPeriod").textContent = `Data: ${displayDate(start)} · Bip de 00:00 a ${generatedTime}`;
        $("recebimentoTargetTitle").textContent = "Meta dia";
        $("recebimentoTargetPeriod").textContent = `Data: ${displayDate(start)}`;
        $("recebimentoPreviewRows").innerHTML = result.previa.filter(item => item.notas > 0 || visibleTon(item.toneladas)).map(item => `<div class="receiving-line"><strong>${marker(item.grupo)}${groupNames[item.grupo]}</strong><span>${noteVolume(item)}</span></div>`).join("");
        $("recebimentoPreviewTotalValue").textContent = noteVolume(result.total_dia);
        $("recebimentoPreviewTotal").style.display = noteVolume(result.total_dia) ? "" : "none";
        $("recebimentoTargetRows").innerHTML = result.metas_periodo.map(dailyTarget).join("");
        const dailyTotalValue = result.meta_dia_batida ? result.total_excedente_dia : result.total_pendente_dia;
        const showDailyTotal = visibleTon(dailyTotalValue) || result.meta_dia_batida;
        $("recebimentoTargetTotalLabel").textContent = result.meta_dia_batida ? "Saldo além da Meta" : "Volume Pendente";
        $("recebimentoTargetTotalValue").textContent = showDailyTotal ? tonsValue(dailyTotalValue) : "";
        $("recebimentoTargetTotal").style.display = showDailyTotal ? "" : "none";
        const missingGoals = result.metas_periodo.filter(item => item.toneladas == null).length;
        $("recebimentoTargetTotalHint").textContent = result.total_meta_dia != null && missingGoals ? `Total parcial: ${missingGoals} material sem meta.` : "";
        $("recebimentoTargetTotalHint").style.display = showSupplementaryFields ? "" : "none";
        $("recebimentoTargetTotalHint").hidden = !$("recebimentoTargetTotalHint").textContent;
        $("recebimentoMonthlyRows").innerHTML = result.meses.map(month => {
            const label = new Date(month.ano, month.mes - 1, 1).toLocaleDateString("pt-BR", { month: "long", year: "numeric" });
            return `<section class="receiving-month"><h4>${esc(label)}</h4><p class="receiving-period">Realizado por ${basis} de ${displayDate(month.realizado_inicio)} a ${displayDate(month.realizado_fim)} às ${generatedTime} · meta do mês completo</p>${month.unidades.map(monthlyUnit).join("")}${monthlyTotal(month.total)}</section>`;
        }).join("");
        const warnings = [];
        if (!result.previa.some(item => item.notas > 0)) warnings.push("Nenhuma nota dos grupos A1BR/A2BR foi encontrada no período da prévia.");
        if (result.notas_nao_classificadas) warnings.push(`${integer.format(result.notas_nao_classificadas)} nota(s) do período não entram nos três grupos de produto/local deste relatório, mas estão incluídas no Total do dia.`);
        if (result.notas_sem_peso_valido) warnings.push(`${integer.format(result.notas_sem_peso_valido)} nota(s) classificadas têm peso ausente ou inválido: entram na contagem, sem somar toneladas.`);
        const monthlyUnknown = result.meses.reduce((sum, month) => sum + month.notas_nao_classificadas, 0);
        const monthlyWeight = result.meses.reduce((sum, month) => sum + month.notas_sem_peso_valido, 0);
        if (monthlyUnknown > result.notas_nao_classificadas) warnings.push(`No acumulado mensal, ${integer.format(monthlyUnknown)} nota(s) não correspondem aos grupos do relatório.`);
        if (monthlyWeight > result.notas_sem_peso_valido) warnings.push(`No acumulado mensal, ${integer.format(monthlyWeight)} nota(s) classificadas não têm peso válido.`);
        $("recebimentoWarnings").textContent = warnings.join(" ");
        $("recebimentoWarnings").hidden = !warnings.length;
        $("recebimentoLastUpdate").textContent = `Referência: ${updated.toLocaleString("pt-BR", { timeZone: "America/Sao_Paulo" })} · horário de Brasília`;
        $("recebimentoReportEmpty").hidden = true;
        $("recebimentoReportResults").hidden = false;
        setStatus("Relatório diário por Bip pronto.");
    }

    async function loadReport(instant) {
        cancelRequest();
        ready = false;
        const id = requestId;
        controller = new AbortController();
        const params = new URLSearchParams({ referencia_em: instant.toISOString() });
        $("recebimentoReportSection").setAttribute("aria-busy", "true");
        showEmpty("Consultando o recebimento do dia...");
        setStatus("Preparando relatório diário por Bip...");
        try {
            const response = await fetch(`/metas/recebimento/acompanhamento/?${params}`, { credentials: "include", cache: "no-store", signal: controller.signal });
            const data = await response.json();
            if (!response.ok) {
                const detail = Array.isArray(data.detail) ? data.detail.map(item => item.msg).join("; ") : data.detail;
                throw new Error(detail || `Erro ${response.status}`);
            }
            if (id !== requestId || !dialog.open) throw new Error("Relatório fechado.");
            render(data);
            ready = true;
        } catch (error) {
            if (id === requestId && dialog.open) {
                setStatus(error.message || "Não foi possível consultar o recebimento.", true);
                showEmpty("Não foi possível gerar o relatório. Feche e tente novamente.");
            }
            throw error;
        } finally {
            if (id === requestId) {
                controller = null;
                $("recebimentoReportSection").setAttribute("aria-busy", "false");
            }
        }
    }

    async function captureModal() {
        if (!ready || !dialog.open) throw new Error("O relatório ainda não está pronto.");
        await document.fonts.ready;
        const section = $("recebimentoReportSection");
        await Promise.all([...section.querySelectorAll("img")].map(img => img.decode()));
        // Formato vertical somente no clone para leitura da imagem no celular.
        // O painel original preserva o layout e o estado de maximizacao.
        const captureWidth = 560;
        const canvas = await html2canvas(section, {
            backgroundColor: "#ffffff", scale: 2, logging: false,
            windowWidth: 1440, windowHeight: 1000,
            onclone: doc => {
                const copy = doc.getElementById("recebimentoReportSection");
                const modal = doc.getElementById("recebimentoReportDialog");
                modal.style.cssText = `position:absolute;inset:0 auto auto 0;display:block;width:${captureWidth}px;height:auto;max-width:none;max-height:none;overflow:visible;margin:0;padding:0;border:0`;
                copy.classList.remove("maximized");
                copy.classList.add("receiving-whatsapp");
                copy.style.cssText = `position:relative;inset:auto;width:${captureWidth}px;height:auto;max-height:none;max-width:none;box-sizing:border-box;overflow:visible;margin:0;padding:14px;background:white;box-shadow:none`;
                doc.getElementById("recebimentoReportTitle").textContent = "Relatório de Recebimento";
                copy.querySelector(".receiving-brand small").textContent = "Bip diário e acompanhamento mensal · TON";
                // Preservar a ordem do painel: Previa -> Meta dia -> Mensal.
                doc.getElementById("recebimentoReportResults").style.cssText = "overflow:visible;flex:none;min-height:0";
                copy.querySelector(".receiving-criteria").hidden = true;
            },
        });
        if (!dialog.open) throw new Error("Relatório fechado.");
        return new Promise((resolve, reject) => canvas.toBlob(blob => blob ? resolve(blob) : reject(new Error("Não foi possível gerar a imagem.")), "image/png"));
    }

    function setBusy(value) {
        busy = value;
        $("recebimentoWhatsApp").disabled = value;
        $("recebimentoCopy").disabled = value || !ready;
    }

    async function copyReport(openNew = false) {
        if (busy || !allowed()) return;
        setBusy(true);
        let image;
        const supportsClipboard = !!(navigator.clipboard?.write && window.ClipboardItem);
        try {
            if (openNew) {
                const instant = new Date();
                if (!dialog.open) dialog.showModal();
                setModalMaximized("recebimentoReportSection", false);
                image = loadReport(instant).then(captureModal);
            } else image = captureModal();
            // Iniciar a escrita no gesto do clique; o PNG e resolvido após a consulta.
            image.catch(() => {});
            if (!supportsClipboard) {
                await image;
                throw new Error("Este navegador não permite copiar imagens. Abra no Edge ou Chrome com HTTPS.");
            }
            await navigator.clipboard.write([new ClipboardItem({ "image/png": image })]);
            if (dialog.open) setStatus("Imagem copiada! Use Ctrl+V no WhatsApp para colar o relatório.");
            toast("Imagem copiada. Cole com Ctrl+V no WhatsApp.");
        } catch (error) {
            if (image) await image.catch(() => {});
            if (dialog.open) setStatus(ready && supportsClipboard ? "A cópia foi bloqueada. Clique em Copiar imagem e permita o acesso à área de transferência." : error.message, true);
        } finally { setBusy(false); }
    }

    function closeReport() {
        cancelRequest();
        ready = false;
        dialog.close();
        setModalMaximized("recebimentoReportSection", false);
    }

    $("recebimentoWhatsApp").addEventListener("click", () => copyReport(true));
    $("recebimentoCopy").addEventListener("click", () => copyReport());
    $("recebimentoReportClose").addEventListener("click", closeReport);
    $("recebimentoReportFooterClose").addEventListener("click", closeReport);
    dialog.addEventListener("cancel", event => { event.preventDefault(); closeReport(); });
})();
