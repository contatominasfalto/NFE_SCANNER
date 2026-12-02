const {test} = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const source = fs.readFileSync(require('node:path').join(__dirname, '../panel/metas.js'), 'utf8');
const quantityCode = source.slice(source.indexOf('    // Entrada em TON;'), source.indexOf('    function message'));
const {parseQuantityTon: parse, milliTon, formatTon} = vm.runInNewContext(
    `(() => { ${quantityCode}; return {parseQuantityTon, milliTon, formatTon}; })()`
);
test('entrada em TON nao divide por mil; aceita virgula e ponto decimal', () => {
    assert.equal(parse('80'), '80.000');
    assert.equal(parse('37,130'), '37.130');
    assert.equal(parse('37.130'), '37.130');
    assert.equal(parse('1.234,567'), '1234.567');
    assert.equal(parse('0,001'), '0.001');
    assert.equal(parse(''), null);
    assert.equal(parse('0'), '0.000');
});
test('edicao e totais preservam valores antigos e fracionarios sem reconversao', () => {
    for (const value of ['80.000', '37.130', '0.001', '999999999999.999', '-1.250']) {
        assert.equal(parse(formatTon(milliTon(value)), true), value);
    }
    assert.equal(formatTon(milliTon('37.130') + milliTon('67.650')), '104,780');
    assert.equal(formatTon(milliTon('0.001') + milliTon('0.002')), '0,003');
});
test('rejeita excesso de precisao, valores fora do limite e metas negativas', () => {
    for (const value of ['80,0001', '1.2345', '1000000000000', 'NaN', 'Infinity', '1e3']) {
        assert.throws(() => parse(value));
    }
    assert.throws(() => parse('-1'));
    assert.equal(parse('-1,250', true), '-1.250');
});
