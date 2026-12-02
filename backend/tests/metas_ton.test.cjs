const {test} = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const source = fs.readFileSync(require('node:path').join(__dirname, '../panel/metas.js'), 'utf8');
const quantityCode = source.slice(source.indexOf('    // Entrada em TON;'), source.indexOf('    function message'));
const {parseQuantityTon: parse, milliTon, formatTon, inputTon} = vm.runInNewContext(
    `(() => { ${quantityCode}; return {parseQuantityTon, milliTon, formatTon, inputTon}; })()`
);
test('entrada em TON nao divide por mil; aceita virgula e ponto decimal', () => {
    assert.equal(parse('80'), '80.000');
    assert.equal(parse('37,13'), '37.130');
    assert.equal(parse('37.13'), '37.130');
    assert.equal(parse('1.234,56'), '1234.560');
    assert.equal(parse('0,01'), '0.010');
    assert.equal(parse(''), null);
    assert.equal(parse('0'), '0.000');
    assert.equal(formatTon(milliTon(parse('80000'))), '80.000,00');
    assert.equal(inputTon({value:'80,13',dataset:{originalDisplay:'80,13',originalTon:'80.125',metaField:'meta_a1br'}}), '80.125');
});
test('edicao e totais preservam valores antigos e fracionarios sem reconversao', () => {
    for (const value of ['80.000', '37.130', '0.010', '999999999999.990', '-1.250']) {
        assert.equal(parse(formatTon(milliTon(value)), true), value);
    }
    assert.equal(formatTon(milliTon('37.130') + milliTon('67.650')), '104,78');
    assert.equal(formatTon(milliTon('0.010') + milliTon('0.002')), '0,01');
});
test('rejeita excesso de precisao, valores fora do limite e metas negativas', () => {
    for (const value of ['80,0001', '1.234', '1.2345', '1000000000000', 'NaN', 'Infinity', '1e3']) {
        assert.throws(() => parse(value));
    }
    assert.throws(() => parse('-1'));
    assert.equal(parse('-1,25', true), '-1.250');
});
