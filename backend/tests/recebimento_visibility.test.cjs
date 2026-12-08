const {test} = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const formatReportDecimal = require('../panel/decimal_format.js');
const source = fs.readFileSync(require('node:path').join(__dirname, '../panel/recebimento.js'), 'utf8');
const code = source.slice(source.indexOf('    const visibleTon'), source.indexOf('    function render'));
const renderCode = source.slice(source.indexOf('    function render'), source.indexOf('    async function loadReport'));
const helpers = vm.runInNewContext(`(() => {
    const showSupplementaryFields = false;
    const integer = new Intl.NumberFormat('pt-BR');
    const tonsValue = value => formatReportDecimal(value) + ' TON';
    const marker = () => '', targetDetails = () => '', esc = value => value;
    const elements = {};
    const $ = id => elements[id] ||= {style:{}};
    const displayDate = value => value, setStatus = () => {}, groupNames = {};
    ${code}
    ${renderCode}
    return {noteVolume, dailyTarget, monthlyUnit, monthlyTotal, render, elements};
})()`, {formatReportDecimal});

test('total diario mantem Volume Pendente e mostra zero na igualdade ou acima da meta', () => {
    for (const [pending, excess, achieved, expected, display] of [
        ['29.82', '0', false, '29,82 TON', ''],
        ['0', '0', true, '0 TON', ''],
        ['0', '50.18', true, '0 TON', ''],
        [null, null, false, '', 'none'],
    ]) {
        helpers.render({
            gerado_em:'2026-12-08T12:00:00-03:00', previa:[], total_dia:{notas:0,toneladas:'0'},
            metas_periodo:[], meses:[], total_pendente_dia:pending, total_excedente_dia:excess,
            meta_dia_batida:achieved, total_meta_dia:null,
            notas_nao_classificadas:0, notas_sem_peso_valido:0,
        });
        assert.equal(helpers.elements.recebimentoTargetTotalLabel.textContent, 'Volume Pendente');
        assert.equal(helpers.elements.recebimentoTargetTotalValue.textContent, expected);
        assert.equal(helpers.elements.recebimentoTargetTotal.style.display, display);
    }
});
test('previa omite zeros mas preserva contagem positiva de nota sem peso', () => {
    assert.equal(helpers.noteVolume({notas:0, toneladas:'0E-9'}), '');
    assert.equal(helpers.noteVolume({notas:1, toneladas:'0'}), '1 nota(s)');
    assert.equal(helpers.noteVolume({notas:2, toneladas:'70.180'}), '2 nota(s) / 70,18 TON');
});
test('meta dia sem meta informada omite a linha mesmo com pendente', () => {
    for (const pending of [null, '0', '0.000001']) {
        assert.equal(helpers.dailyTarget({unidade:'A1BR',pendente_ton:pending}), '');
    }
    assert.equal(helpers.dailyTarget({unidade:'A2BR',pendente_ton:'9.820'}), '');
    assert.equal(helpers.dailyTarget({unidade:'A2BR',pendente_ton:'-9.820'}), '');
});
test('mensal mostra realizado sem inventar meta ou percentual', () => {
    const html = helpers.monthlyUnit({unidade:'A1BR',realizado_ton:'931.170',meta:{toneladas:null},percentual:null});
    assert.match(html, /Realizado: 931,17 TON/);
    assert.doesNotMatch(html, /informad|percentual|progressbar|0 TON/);
    assert.equal(helpers.monthlyUnit({unidade:'A1BR',realizado_ton:'0',meta:{toneladas:null}}), '');
});
test('meta dia mostra apenas a meta ao lado do material sem linha de pendente', () => {
    const html = helpers.dailyTarget({unidade:'A1BR',toneladas:'30',pendente_ton:'2.620'});
    assert.match(html, /receiving-daily-goal[^>]*>30,00 TON<\/span>/);
    assert.doesNotMatch(html, /receiving-daily-pending|Pendente/);
    const attained = helpers.dailyTarget({unidade:'A1BR',toneladas:'30',pendente_ton:'0',realizado_ton:'30',meta_batida:true});
    assert.match(attained, /30,00/);
    assert.doesNotMatch(attained, /receiving-daily-pending|Meta Batida/);
    assert.doesNotMatch(attained, /<strong>Pendente/);
});
test('linha auxiliar fica ausente abaixo e acima da meta', () => {
    const html = helpers.dailyTarget({unidade:'A2BR',toneladas:'80',pendente_ton:'10',realizado_ton:'90',meta_batida:true});
    assert.match(html, /80,00 TON/);
    assert.doesNotMatch(html, /Meta Batida|Pendente|receiving-daily-pending/);
    assert.doesNotMatch(html, /<span>10 TON/);
    const below = helpers.dailyTarget({unidade:'A2BR',toneladas:'80',pendente_ton:'-9.82',realizado_ton:'70.18',meta_batida:false});
    assert.match(below, /80,00 TON/);
    assert.doesNotMatch(below, /Pendente|receiving-daily-pending/);
    assert.doesNotMatch(below, /Meta Batida/);
});
test('mensal mostra meta sem realizado zero e oculta total vazio', () => {
    const html = helpers.monthlyUnit({unidade:'A2BR',realizado_ton:'0',meta:{toneladas:'80'},percentual:'0',faltam_ton:'80'});
    assert.match(html, /Meta: 80 TON/);
    assert.doesNotMatch(html, /0,00%|progressbar/);
    assert.equal(helpers.monthlyTotal({realizado_ton:'0',meta_ton:null}), '');
});
