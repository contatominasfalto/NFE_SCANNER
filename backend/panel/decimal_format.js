/* Exibicao decimal exata: nao converte pesos ou percentuais para Number. */
function formatReportDecimal(value, minimumFractionDigits = 0) {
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
    // HALF_UP apenas na exibicao, sem Number nem alterar os valores da API.
    const padded = fraction.padEnd(3, "0");
    const cents = BigInt(whole) * 100n + BigInt(padded.slice(0, 2)) + (padded[2] >= "5" ? 1n : 0n);
    fraction = String(cents % 100n).padStart(2, "0").replace(/0+$/, "").padEnd(minimumFractionDigits, "0");
    const negative = match[1] === "-" && cents !== 0n;
    const integer = new Intl.NumberFormat("pt-BR").format(cents / 100n);
    return `${negative ? "-" : ""}${integer}${fraction ? "," + fraction : ""}`;
}

if (typeof module !== "undefined" && module.exports) module.exports = formatReportDecimal;
