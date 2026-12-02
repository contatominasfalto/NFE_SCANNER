const {test} = require('node:test');
const assert = require('node:assert/strict');
const format = require('../panel/decimal_format.js');
test('arredonda exibicao em TON a duas casas sem zeros finais', () => {
    assert.equal(format('37.130000000'), '37,13');
    assert.equal(format('1.00025'), '1');
    assert.equal(format('3.00075'), '3');
    assert.equal(format('-0.00025'), '0');
});
test('formata valores grandes sem conversao para ponto flutuante', () => {
    assert.equal(format('123456789012.123456789'), '123.456.789.012,12');
});
test('aceita expoentes e percentuais e normaliza zero', () => {
    assert.equal(format('1E-9'), '0');
    assert.equal(format('-0E-9'), '0');
    assert.equal(format('1.234E+4'), '12.340');
    assert.equal(format('100.00', 2), '100,00');
    assert.equal(format('80000'), '80.000');
    assert.equal(format('70.180'), '70,18');
    assert.equal(format('35.900'), '35,9');
    assert.equal(format('1.235'), '1,24');
    assert.equal(format('999.995'), '1.000');
    assert.throws(() => format('NaN'));
});
