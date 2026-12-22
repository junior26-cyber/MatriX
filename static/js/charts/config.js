window.MatriXChartConfig = Object.freeze({
  palette: Object.freeze([
    "--color-chart-series-1", "--color-chart-series-2", "--color-chart-series-3",
    "--color-chart-series-4", "--color-chart-series-5", "--color-chart-series-6",
  ].map((name) => getComputedStyle(document.documentElement).getPropertyValue(name).trim())),
  color(name, fallback) {
    return getComputedStyle(document.documentElement).getPropertyValue(name).trim() || fallback;
  },
  format(value, unit) {
    const formatted = new Intl.NumberFormat("fr-FR", { maximumFractionDigits: 2 }).format(value);
    return unit === "montant" ? `${formatted} FCFA` : formatted;
  },
});
