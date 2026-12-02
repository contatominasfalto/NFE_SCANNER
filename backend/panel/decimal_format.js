/* Exibicao decimal exata: nao converte pesos ou percentuais para Number. */
function formatReportDecimal(value, minimumFractionDigits = 3) {
    const match = /^([+-]?)(\d+)(?:\.(\d+))?(?:[eE]([+-]?\d+))?$/.exec(String(value).trim());
    if (!match) throw new TypeError("Valor decimal inválido.");
    const exponent = Number(match[4] || 0);
    if (!Number.isInteger(exponent) || Math.abs(exponent) > 1000) throw new RangeError("Expoente decimal inválido.");
    const digits = match[2] + (match[3] || "");
    const point = match[2].length + exponent;
    let whole, fraction;
    if (point <= 0) {
        whole = "0";
        fraction = "0".repeat(-point) + digits;
    } else {
        whole = digits.slice(0, point).padEnd(point, "0");
        fraction = digits.slice(point);
    }
    fraction = fraction.replace(/0+$/, "").padEnd(minimumFractionDigits, "0");
    const negative = match[1] === "-" && /[1-9]/.test(whole + fraction);
    const integer = new Intl.NumberFormat("pt-BR").format(BigInt(whole));
    return `${negative ? "-" : ""}${integer}${fraction ? "," + fraction : ""}`;
}

if (typeof module !== "undefined" && module.exports) module.exports = formatReportDecimal;
