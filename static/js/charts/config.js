window.MatriXChartConfig = Object.freeze({
  CASH_MIN_FLOAT: 200_000,
  get palette() {
    return [1, 2, 3, 4, 5, 6].map((index) => this.color(`--color-chart-series-${index}`, "#1e293b"));
  },
  color(name, fallback) {
    return getComputedStyle(document.documentElement).getPropertyValue(name).trim() || fallback;
  },
  formatFCFA(value) {
    const num = Math.round(Number(value) || 0);
    return `${new Intl.NumberFormat("fr-FR", { maximumFractionDigits: 0 }).format(num)} FCFA`;
  },
  formatCompact(value) {
    return new Intl.NumberFormat("fr-FR", {
      notation: "compact",
      maximumFractionDigits: 1,
    }).format(Number(value) || 0);
  },
  format(value, unit) {
    const num = Number(value) || 0;
    if (unit === "montant") {
      return this.formatFCFA(num);
    }
    return new Intl.NumberFormat("fr-FR", { maximumFractionDigits: 3 }).format(num);
  },
});
