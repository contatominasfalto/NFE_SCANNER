const {test} = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const formatReportDecimal = require('../panel/decimal_format.js');
const source = fs.readFileSync(require('node:path').join(__dirname, '../panel/recebimento.js'), 'utf8');
const code = source.slice(source.indexOf('    const visibleTon'), source.indexOf('    function render'));
const helpers = vm.runInNewContext(`(() => {
    const integer = new Intl.NumberFormat('pt-BR');
    const tonsValue = value => formatReportDecimal(value) + ' TON';
    const marker = () => '', targetDetails = () => '', esc = value => value;
    ${code}
    return {noteVolume, dailyTarget, monthlyUnit, monthlyTotal};
})()`, {formatReportDecimal});
test('previa omite zeros mas preserva contagem positiva de nota sem peso', () => {
    assert.equal(helpers.noteVolume({notas:0, toneladas:'0E-9'}), '');
    assert.equal(helpers.noteVolume({notas:1, toneladas:'0'}), '1 nota(s)');
    assert.equal(helpers.noteVolume({notas:2, toneladas:'70.180'}), '2 nota(s) / 70,18 TON');
});
test('meta dia omite pendente nulo ou zero e mostra diferenca positiva ou negativa', () => {
    for (const pending of [null, '0', '0.000001']) {
        assert.equal(helpers.dailyTarget({unidade:'A1BR',pendente_ton:pending}), '');
    }
    assert.match(helpers.dailyTarget({unidade:'A2BR',pendente_ton:'9.820'}), /9,82 TON/);
    assert.match(helpers.dailyTarget({unidade:'A2BR',pendente_ton:'-9.820'}), /-9,82 TON/);
});
test('mensal mostra realizado sem inventar meta ou percentual', () => {
    const html = helpers.monthlyUnit({unidade:'A1BR',realizado_ton:'931.170',meta:{toneladas:null},percentual:null});
    assert.match(html, /Realizado: 931,17 TON/);
    assert.doesNotMatch(html, /informad|percentual|progressbar|0 TON/);
    assert.equal(helpers.monthlyUnit({unidade:'A1BR',realizado_ton:'0',meta:{toneladas:null}}), '');
});
test('meta dia mostra meta ao lado do material e pendente em linha separada', () => {
    const html = helpers.dailyTarget({unidade:'A1BR',toneladas:'30',pendente_ton:'2.620'});
    assert.match(html, /receiving-daily-goal[^>]*>30,00 TON<\/span>/);
    assert.match(html, /receiving-daily-pending.*Pendente.*2,62 TON/);
    const attained = helpers.dailyTarget({unidade:'A1BR',toneladas:'30',pendente_ton:'0',realizado_ton:'30',meta_batida:true});
    assert.match(attained, /30,00/);
    assert.match(attained, /is-achieved.*Meta Batida.*30 TON/);
    assert.doesNotMatch(attained, /<strong>Pendente/);
});
test('meta batida mostra realizado total e nao somente o excedente', () => {
    const html = helpers.dailyTarget({unidade:'A2BR',toneladas:'80',pendente_ton:'10',realizado_ton:'90',meta_batida:true});
    assert.match(html, /Meta Batida.*90 TON/);
    assert.doesNotMatch(html, /<span>10 TON/);
    const below = helpers.dailyTarget({unidade:'A2BR',toneladas:'80',pendente_ton:'-9.82',realizado_ton:'70.18',meta_batida:false});
    assert.match(below, /Pendente.*-9,82 TON/);
    assert.doesNotMatch(below, /Meta Batida/);
});
test('mensal mostra meta sem realizado zero e oculta total vazio', () => {
    const html = helpers.monthlyUnit({unidade:'A2BR',realizado_ton:'0',meta:{toneladas:'80'},percentual:'0',faltam_ton:'80'});
    assert.match(html, /Meta: 80 TON/);
    assert.doesNotMatch(html, /0,00%|progressbar/);
    assert.equal(helpers.monthlyTotal({realizado_ton:'0',meta_ton:null}), '');
});
