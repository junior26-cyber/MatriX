window.MatriXChartConfig = Object.freeze({
  get palette() {
    return [1, 2, 3, 4, 5, 6].map((index) => this.color(`--color-chart-series-${index}`, "#0874b9"));
  },
  color(name, fallback) {
    return getComputedStyle(document.documentElement).getPropertyValue(name).trim() || fallback;
  },
  format(value, unit) {
    const formatted = new Intl.NumberFormat("fr-FR", { maximumFractionDigits: 2 }).format(value);
    return unit === "montant" ? `${formatted} FCFA` : formatted;
  },
});
