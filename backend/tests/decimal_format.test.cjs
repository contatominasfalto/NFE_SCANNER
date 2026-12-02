const {test} = require('node:test');
const assert = require('node:assert/strict');
const format = require('../panel/decimal_format.js');
test('preserva kg fracionarios e totais em TON', () => {
    assert.equal(format('37.130000000'), '37,130');
    assert.equal(format('1.00025'), '1,00025');
    assert.equal(format('3.00075'), '3,00075');
    assert.equal(format('-0.00025'), '-0,00025');
});
test('preserva valores grandes sem conversao para ponto flutuante', () => {
    assert.equal(format('123456789012.123456789'), '123.456.789.012,123456789');
});
test('aceita expoentes e percentuais e normaliza zero', () => {
    assert.equal(format('1E-9'), '0,000000001');
    assert.equal(format('-0E-9'), '0,000');
    assert.equal(format('1.234E+4'), '12.340,000');
    assert.equal(format('100.00', 2), '100,00');
    assert.throws(() => format('NaN'));
});
