(() => {
  const chartInstances = new Map();

  const destroy = (target) => {
    const existing = chartInstances.get(target);
    if (existing) {
      existing.destroy();
      chartInstances.delete(target);
    }
  };

  const destroyWithin = (container) => {
    if (!container) return;
    for (const [target, chart] of chartInstances.entries()) {
      if (container.contains(target)) {
        chart.destroy();
        chartInstances.delete(target);
      }
    }
  };

  const renderEmpty = (target, message) => {
    destroy(target);
    const box = document.createElement("div");
    box.className = "chart-empty-state";
    const text = document.createElement("p");
    text.className = "chart-empty";
    text.textContent = message;
    box.append(text);
    target.replaceChildren(box);
  };

  const createCenterKpiPlugin = ({ kpiLabel, kpiValue, statusText, statusColor }) => ({
    id: "matrixCenterKpi",
    afterDraw(chart) {
      const meta = chart.getDatasetMeta(0);
      if (!meta?.data?.length) return;
      const { ctx } = chart;
      const arc = meta.data[0];
      const cx = arc.x;
      const cy = arc.y;
      ctx.save();
      ctx.textAlign = "center";
      ctx.textBaseline = "middle";

      const muted = window.MatriXChartConfig.color("--color-text-muted", "#475569");
      const ink = window.MatriXChartConfig.color("--color-text", "#0f172a");

      ctx.font = "600 10px Inter, Segoe UI, system-ui, sans-serif";
      ctx.fillStyle = muted;
      ctx.fillText(kpiLabel.toUpperCase(), cx, cy - 18);

      ctx.font = "700 15px Inter, Segoe UI, system-ui, sans-serif";
      ctx.fillStyle = ink;
      ctx.fillText(kpiValue, cx, cy + 2);

      if (statusText) {
        ctx.font = "600 10px Inter, Segoe UI, system-ui, sans-serif";
        ctx.fillStyle = statusColor || muted;
        ctx.fillText(statusText, cx, cy + 20);
      }
      ctx.restore();
    },
  });

  const buildThresholdBanner = (data) => {
    const seuil = Number(data.seuil_caisse || window.MatriXChartConfig.CASH_MIN_FLOAT);
    const total = Number(
      data.kpi_total ?? (data.valeurs || []).reduce((sum, val) => sum + (Number(val) || 0), 0),
    );
    const deficit = Math.max(seuil - total, 0);
    const ratio = Math.min(Math.round((total / seuil) * 100), 100);
    const isCritical = total < seuil / 2;
    const isWarning = total < seuil;

    const banner = document.createElement("div");
    banner.className = "caisse-threshold-banner";
    banner.dataset.state = isCritical ? "danger" : isWarning ? "warning" : "success";

    const topRow = document.createElement("div");
    topRow.className = "caisse-threshold-head";

    const title = document.createElement("span");
    title.className = "caisse-threshold-label";
    title.textContent = `Fond minimal caisse : ${window.MatriXChartConfig.formatFCFA(seuil)}`;

    const badge = document.createElement("span");
    badge.className = "status-cell tabular-nums";
    badge.dataset.status = isCritical ? "danger" : isWarning ? "warning" : "success";
    badge.textContent = isWarning
      ? `Écart : -${window.MatriXChartConfig.formatFCFA(deficit)}`
      : `Seuil atteint (+${window.MatriXChartConfig.formatFCFA(total - seuil)})`;

    topRow.append(title, badge);

    const track = document.createElement("div");
    track.className = "caisse-threshold-track";
    const fill = document.createElement("div");
    fill.className = "caisse-threshold-fill";
    fill.style.width = `${ratio}%`;
    track.append(fill);

    banner.append(topRow, track);
    return banner;
  };

  const mount = (target, data) => {
    if (!target) return;
    if (!data) {
      renderEmpty(target, "Les données du graphique sont indisponibles.");
      return;
    }

    const hasValues = Array.isArray(data.valeurs) && data.valeurs.length > 0;
    const hasLabels = Array.isArray(data.labels) && data.labels.length > 0;
    if (!hasLabels || !hasValues) {
      renderEmpty(target, "Aucune donnée à représenter sur cette période.");
      return;
    }

    if (!window.Chart) {
      renderEmpty(target, "La bibliothèque Chart.js n’est pas disponible.");
      return;
    }

    destroy(target);
    target.replaceChildren();

    const cfg = window.MatriXChartConfig;
    const palette = cfg.palette;
    const textColor = cfg.color("--color-text-muted", "#475569");
    const gridColor = cfg.color("--color-border", "#e2e6ec");
    const surfaceColor = cfg.color("--color-surface", "#ffffff");
    const slate = cfg.color("--color-chart-series-1", "#1e293b");
    const amber = cfg.color("--color-chart-series-2", "#d97706");
    const teal = cfg.color("--color-chart-series-3", "#0f766e");
    const danger = cfg.color("--color-danger", "#b91c1c");
    const mutedBar = cfg.color("--color-border-strong", "#cbd5e1");

    const isDoughnut = data.type === "doughnut";
    const isMixed = data.type === "mixed" && data.series_mixed;
    const isLine = data.type === "line";
    const isHorizontal =
      data.orientation === "horizontal" ||
      data.id === "produits-vendus" ||
      (!isDoughnut && !isLine && !isMixed && !data.seuils && data.labels.length > 6);
    const isStockComparison = Boolean(
      (data.seuils && Array.isArray(data.seuils)) || data.id === "sante-stock" || data.id === "stock-alertes",
    );

    if (isDoughnut && data.valeurs.every((val) => Number(val) === 0)) {
      renderEmpty(target, "Aucun encaissement ou document sur cette période.");
      if (data.seuil_caisse) {
        target.append(buildThresholdBanner(data));
      }
      return;
    }

    const canvasWrap = document.createElement("div");
    canvasWrap.className = "chart-canvas-inner";
    const canvas = document.createElement("canvas");
    canvas.setAttribute("role", "img");
    canvas.setAttribute("aria-label", data.titre || "Graphique MatriX");
    canvasWrap.append(canvas);
    target.append(canvasWrap);

    if (data.seuil_caisse) {
      target.append(buildThresholdBanner(data));
    }

    let chartType = "bar";
    let datasets = [];
    const plugins = [];

    if (isMixed) {
      chartType = "bar";
      const barSpec = data.series_mixed.bar;
      const lineSpec = data.series_mixed.line;
      datasets = [
        {
          type: "bar",
          label: barSpec.label,
          data: barSpec.data,
          backgroundColor: slate,
          borderRadius: 4,
          maxBarThickness: 32,
          order: 2,
        },
        {
          type: "line",
          label: lineSpec.label,
          data: lineSpec.data,
          borderColor: amber,
          backgroundColor: amber,
          pointBackgroundColor: surfaceColor,
          pointBorderColor: amber,
          pointBorderWidth: 2,
          pointRadius: 4,
          pointHoverRadius: 6,
          borderWidth: 2.5,
          tension: 0.25,
          fill: false,
          order: 1,
        },
      ];
    } else if (isDoughnut) {
      chartType = "doughnut";
      const total = data.kpi_total ?? data.valeurs.reduce((sum, val) => sum + (Number(val) || 0), 0);
      const isMoney = data.format === "montant";
      const formattedTotal = isMoney ? cfg.formatFCFA(total) : cfg.format(total, data.format);

      let statusText = "";
      let statusColor = textColor;
      if (data.seuil_caisse) {
        const seuil = Number(data.seuil_caisse);
        statusText = total >= seuil ? "Seuil OK" : `Seuil : ${cfg.formatCompact(seuil)}`;
        statusColor = total >= seuil ? cfg.color("--color-success", "#15803d") : amber;
      }

      plugins.push(
        createCenterKpiPlugin({
          kpiLabel: isMoney ? "Total encaissé" : "Total",
          kpiValue: formattedTotal,
          statusText,
          statusColor,
        }),
      );

      datasets = [
        {
          label: data.titre,
          data: data.valeurs,
          backgroundColor: data.labels.map((_, idx) => palette[idx % palette.length]),
          borderColor: surfaceColor,
          borderWidth: 2.5,
          hoverOffset: 4,
        },
      ];
    } else if (isStockComparison && data.seuils) {
      chartType = "bar";
      const stockColors = data.valeurs.map((val, idx) => {
        const threshold = Number(data.seuils[idx] ?? 0);
        const qty = Number(val ?? 0);
        if (qty <= 0) return danger;
        if (qty <= threshold) return amber;
        return slate;
      });
      datasets = [
        {
          label: "Stock actuel",
          data: data.valeurs,
          backgroundColor: stockColors,
          borderRadius: 4,
          maxBarThickness: 26,
        },
        {
          label: "Seuil minimum",
          data: data.seuils,
          backgroundColor: mutedBar,
          borderColor: amber,
          borderWidth: 1.5,
          borderRadius: 4,
          maxBarThickness: 26,
        },
      ];
    } else if (isLine && data.series && Object.keys(data.series).length) {
      chartType = "line";
      const linePalette = [slate, amber, teal, danger];
      datasets = Object.entries(data.series).map(([label, values], index) => {
        const col = linePalette[index % linePalette.length];
        return {
          label,
          data: values,
          borderColor: col,
          backgroundColor: `${col}1f`,
          pointBackgroundColor: surfaceColor,
          pointBorderColor: col,
          pointBorderWidth: 2,
          pointRadius: 3,
          pointHoverRadius: 5,
          borderWidth: 2.5,
          tension: 0.25,
          fill: false,
        };
      });
    } else if (isLine) {
      chartType = "line";
      datasets = [
        {
          label: data.titre,
          data: data.valeurs,
          borderColor: slate,
          backgroundColor: `${slate}18`,
          pointBackgroundColor: amber,
          pointBorderColor: slate,
          pointBorderWidth: 1.5,
          pointRadius: 3,
          pointHoverRadius: 5,
          borderWidth: 2.5,
          tension: 0.25,
          fill: true,
        },
      ];
    } else {
      chartType = "bar";
      const barBackground = isHorizontal
        ? data.valeurs.map((_, idx) => (idx === 0 ? amber : slate))
        : slate;
      datasets = [
        {
          label: data.titre,
          data: data.valeurs,
          backgroundColor: barBackground,
          borderRadius: 4,
          borderSkipped: false,
          maxBarThickness: isHorizontal ? 24 : 34,
        },
      ];
    }

    const formatTick = (value) =>
      data.format === "montant" ? cfg.formatCompact(value) : cfg.format(value, data.format);

    const scales = isDoughnut
      ? {}
      : isHorizontal
        ? {
            x: {
              beginAtZero: true,
              ticks: { color: textColor, callback: formatTick, font: { size: 11 } },
              grid: { color: gridColor, drawBorder: false },
            },
            y: {
              ticks: { color: textColor, font: { size: 11 } },
              grid: { display: false },
            },
          }
        : {
            x: {
              ticks: { color: textColor, maxRotation: 0, autoSkip: true, font: { size: 11 } },
              grid: { display: false },
            },
            y: {
              beginAtZero: true,
              ticks: { color: textColor, callback: formatTick, font: { size: 11 } },
              grid: { color: gridColor, drawBorder: false },
            },
          };

    const reducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    const options = {
      responsive: true,
      maintainAspectRatio: false,
      indexAxis: isHorizontal ? "y" : "x",
      cutout: isDoughnut ? "68%" : undefined,
      animation: reducedMotion ? false : { duration: 240 },
      interaction: { mode: isDoughnut ? "nearest" : "index", intersect: isDoughnut },
      plugins: {
        legend: {
          display: isDoughnut || datasets.length > 1,
          position: "bottom",
          labels: {
            color: textColor,
            usePointStyle: true,
            pointStyle: "rectRounded",
            padding: 14,
            font: { size: 11, weight: "600" },
          },
        },
        tooltip: {
          backgroundColor: "#0f172a",
          titleColor: "#f8fafc",
          bodyColor: "#e2e8f0",
          borderColor: "#334155",
          borderWidth: 1,
          padding: 10,
          cornerRadius: 6,
          callbacks: {
            label(context) {
              const rawVal = isDoughnut
                ? context.raw
                : isHorizontal
                  ? context.parsed?.x
                  : context.parsed?.y;
              const prefix = context.dataset.label || context.label || "";
              return `${prefix} : ${cfg.format(rawVal, data.format)}`;
            },
          },
        },
      },
      scales,
    };

    const chart = new window.Chart(canvas, {
      type: chartType,
      data: { labels: data.labels, datasets },
      options,
      plugins,
    });
    chartInstances.set(target, chart);
  };

  window.MatriXChartRenderer = Object.freeze({
    mount,
    destroy,
    destroyWithin,
  });
})();
