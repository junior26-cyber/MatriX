(() => {
  const root = document.documentElement;
  const themeButton = document.querySelector("[data-theme-toggle]");
  const themeIcon = document.querySelector("[data-theme-icon]");
  const themeLabel = document.querySelector("[data-theme-label]");
  const themePreference = window.matchMedia("(prefers-color-scheme: dark)");

  const readThemePreference = () => {
    try {
      return window.localStorage.getItem("matrix-theme");
    } catch {
      return null;
    }
  };

  const currentTheme = () => root.dataset.theme || (themePreference.matches ? "dark" : "light");
  const updateThemeButton = () => {
    const dark = currentTheme() === "dark";
    if (themeIcon) themeIcon.textContent = dark ? "â˜€" : "â˜¾";
    if (themeLabel) themeLabel.textContent = dark ? "Activer le thÃ¨me clair" : "Activer le thÃ¨me sombre";
    if (themeButton) {
      themeButton.setAttribute("aria-label", dark ? "Activer le thÃ¨me clair" : "Activer le thÃ¨me sombre");
      themeButton.setAttribute("aria-pressed", String(dark));
      themeButton.title = dark ? "ThÃ¨me sombre Â· activer le thÃ¨me clair" : "ThÃ¨me clair Â· activer le thÃ¨me sombre";
    }
  };

  const savedTheme = readThemePreference();
  if (savedTheme === "dark" || savedTheme === "light") root.dataset.theme = savedTheme;
  updateThemeButton();

  themeButton?.addEventListener("click", () => {
    const nextTheme = currentTheme() === "dark" ? "light" : "dark";
    root.dataset.theme = nextTheme;
    try {
      window.localStorage.setItem("matrix-theme", nextTheme);
    } catch {
      // The selected theme still applies for this page if storage is unavailable.
    }
    updateThemeButton();
    window.dispatchEvent(new CustomEvent("matrix:theme-change", { detail: { theme: nextTheme } }));
  });

  themePreference.addEventListener?.("change", () => {
    if (!root.dataset.theme) {
      updateThemeButton();
      window.dispatchEvent(new CustomEvent("matrix:theme-change", { detail: { theme: currentTheme() } }));
    }
  });

  const currentPath = window.location.pathname.replace(/\/$/, "");
  document.querySelectorAll(".sidebar-nav a").forEach((link) => {
    const linkPath = new URL(link.href, window.location.origin).pathname.replace(/\/$/, "");
    if (linkPath === currentPath || (linkPath !== "" && currentPath.startsWith(`${linkPath}/`))) {
      link.setAttribute("aria-current", "page");
    }
  });

  document.querySelectorAll(".table-wrap table").forEach((table) => {
    if (!table.tHead || !table.tBodies.length || table.closest(".chart-data-details")) return;
    const headers = [...table.tHead.rows[0].cells].map((cell) => cell.textContent.trim());
    [...table.tBodies[0].rows].forEach((row) => {
      [...row.cells].forEach((cell, index) => {
        if (headers[index]) cell.dataset.label = headers[index];
        const text = cell.textContent.trim();
        const status = {
          "Valid\u00e9e": "success", "Pay\u00e9e": "success", "Sold\u00e9e": "success", "R\u00e9ceptionn\u00e9e": "success",
          "En cours": "info", "\u00c9carts identifi\u00e9s": "warning", "En attente": "warning",
          "En attente de validation": "warning", "Rejet\u00e9e": "danger", "Refus\u00e9e": "danger",
          "Annul\u00e9e": "danger", "Brouillon": "neutral", "\u00c0 cr\u00e9dit": "info",
        }[text];
        if (status && cell.children.length === 0) {
          cell.classList.add("status-cell");
          cell.dataset.status = status;
        }
      });
    });
    table.dataset.responsiveCards = "true";
    const wrapper = table.closest(".table-wrap");
    const filter = document.createElement("input");
    filter.type = "search";
    filter.className = "table-local-filter";
    filter.placeholder = "Filtrer les lignes affichÃ©esâ€¦";
    filter.setAttribute("aria-label", "Filtrer les lignes affichÃ©es du tableau");
    wrapper.before(filter);
    filter.addEventListener("input", () => {
      const query = filter.value.trim().toLocaleLowerCase("fr");
      [...table.tBodies[0].rows].forEach((row) => {
        row.hidden = !row.textContent.toLocaleLowerCase("fr").includes(query);
      });
    });
    [...table.tHead.rows[0].cells].forEach((header, columnIndex) => {
      const label = header.textContent.trim();
      if (!label) return;
      const sort = document.createElement("button");
      sort.type = "button";
      sort.className = "table-sort-button";
      sort.textContent = label;
      sort.setAttribute("aria-label", `Trier par ${label}`);
      sort.setAttribute("aria-sort", "none");
      header.replaceChildren(sort);
      sort.addEventListener("click", () => {
        const ascending = sort.getAttribute("aria-sort") !== "ascending";
        [...table.tHead.rows[0].cells].forEach((cell) => {
          cell.querySelector("button")?.setAttribute("aria-sort", "none");
        });
        sort.setAttribute("aria-sort", ascending ? "ascending" : "descending");
        const collator = new Intl.Collator("fr", { numeric: true, sensitivity: "base" });
        const rows = [...table.tBodies[0].rows];
        rows.sort((left, right) => {
          const a = left.cells[columnIndex]?.textContent.trim() || "";
          const b = right.cells[columnIndex]?.textContent.trim() || "";
          return (ascending ? 1 : -1) * collator.compare(a, b);
        });
        rows.forEach((row) => table.tBodies[0].append(row));
      });
    });
  });

  const password = document.querySelector("[data-password-form] input[type='password']");
  const strength = document.querySelector("[data-password-strength]");
  password?.addEventListener("input", () => {
    if (!strength) return;
    const value = password.value;
    const score = [
      value.length >= 12,
      /[a-z]/.test(value) && /[A-Z]/.test(value),
      /\d/.test(value),
      /[^\p{L}\p{N}]/u.test(value),
    ].filter(Boolean).length;
    const labels = ["TrÃ¨s faible", "Faible", "Moyen", "Bon", "Robuste"];
    strength.dataset.level = String(score);
    strength.querySelector("small").textContent = value ? `Robustesse indicative : ${labels[score]}.` : "Saisissez un mot de passe pour voir son indicateur de robustesse.";
    strength.setAttribute("aria-label", value ? `Robustesse indicative : ${labels[score]}` : "Indicateur de robustesse du mot de passe");
  });

  document.querySelectorAll("[data-print]").forEach((button) => {
    button.addEventListener("click", () => window.print());
  });

  document.querySelectorAll("[data-validation-form]").forEach((form) => {
    const reason = form.querySelector("[name='motif']");
    form.addEventListener("submit", (event) => {
      if (event.submitter?.value === "refuser" && !reason?.value.trim()) {
        event.preventDefault();
        reason.setCustomValidity("Un motif est nÃ©cessaire pour rejeter cette demande.");
        reason.reportValidity();
        reason.focus();
      } else {
        reason?.setCustomValidity("");
      }
    });
    reason?.addEventListener("input", () => reason.setCustomValidity(""));
  });

  document.querySelectorAll("[data-line-form]").forEach((form) => {
    const product = form.querySelector("[data-product-selector]");
    const quantity = form.querySelector("input[name='quantite']");
    const estimate = form.querySelector("[data-line-estimate]");
    const updateEstimate = () => {
      const option = product?.selectedOptions[0];
      const amount = Number(quantity?.value || 0);
      if (!option?.dataset.prix || !amount) {
        estimate.textContent = "Choisissez un produit et une quantitÃ©.";
        estimate.removeAttribute("data-warning");
        return;
      }
      const available = Number(option.dataset.stock || 0);
      const total = Number(option.dataset.prix) * amount;
      estimate.textContent = `${new Intl.NumberFormat("fr-FR", { maximumFractionDigits: 2 }).format(total)} FCFA estimÃ©s Â· ${new Intl.NumberFormat("fr-FR", { maximumFractionDigits: 3 }).format(available)} ${option.dataset.unite} en stock`;
      estimate.toggleAttribute("data-warning", amount > available);
      if (amount > available) estimate.textContent += " Â· quantitÃ© supÃ©rieure au stock affichÃ©";
    };
    product?.addEventListener("change", updateEstimate);
    quantity?.addEventListener("input", updateEstimate);
  });

  const menuButton = document.querySelector(".mobile-menu-button");
  const sidebar = document.querySelector(".app-sidebar");
  if (menuButton && sidebar) {
    menuButton.addEventListener("click", () => {
      const isOpen = sidebar.classList.toggle("is-open");
      menuButton.setAttribute("aria-expanded", String(isOpen));
    });
    document.addEventListener("click", (event) => {
      if (window.innerWidth <= 900 && sidebar.classList.contains("is-open") &&
          !sidebar.contains(event.target) && !menuButton.contains(event.target)) {
        sidebar.classList.remove("is-open");
        menuButton.setAttribute("aria-expanded", "false");
      }
    });
  }

  const dialog = document.querySelector("[data-command-dialog]");
  const openSearch = document.querySelector("[data-search-open]");
  const closeSearch = document.querySelector("[data-search-close]");
  const searchInput = document.querySelector("[data-search-input]");
  const results = document.querySelector("[data-command-results]");
  const permittedLinks = [...document.querySelectorAll(".sidebar-nav a")];
  let activeResult = 0;
  let entityResults = [];
  let searchTimer;
  let searchController;

  const renderSearchResults = () => {
    if (!results || !searchInput) return;
    const query = searchInput.value.trim().toLocaleLowerCase("fr");
    const modules = permittedLinks.filter((link) => link.textContent.trim().toLocaleLowerCase("fr").includes(query));
    results.replaceChildren();
    const addOption = (title, detail, href, index) => {
      const result = document.createElement("a");
      result.href = href;
      result.className = "command-result";
      result.setAttribute("role", "option");
      result.setAttribute("aria-selected", String(index === activeResult));
      const copy = document.createElement("span");
      copy.className = "command-result-copy";
      const titleNode = document.createElement("strong");
      titleNode.textContent = title;
      copy.append(titleNode);
      if (detail) {
        const detailNode = document.createElement("small");
        detailNode.textContent = detail;
        copy.append(detailNode);
      }
      result.append(copy);
      result.addEventListener("mouseenter", () => {
        activeResult = index;
        renderSearchResults();
      });
      results.append(result);
    };
    modules.forEach((link, index) => addOption(link.textContent.trim(), "Module", link.href, index));
    const visibleEntities = entityResults.filter((item) =>
      `${item.titre} ${item.detail}`.toLocaleLowerCase("fr").includes(query),
    );
    visibleEntities.forEach((item, index) => addOption(item.titre, `${item.categorie} Â· ${item.detail}`, item.url, modules.length + index));
    if (!modules.length && !visibleEntities.length) {
      const empty = document.createElement("p");
      empty.className = "command-empty";
      empty.textContent = "Aucune page accessible ne correspond Ã  cette recherche.";
      results.append(empty);
    }
  };

  const showSearch = () => {
    if (!dialog) return;
    dialog.showModal();
    if (searchInput) {
      searchInput.value = "";
      activeResult = 0;
      renderSearchResults();
      searchInput.focus();
    }
  };
  openSearch?.addEventListener("click", showSearch);
  closeSearch?.addEventListener("click", () => dialog?.close());
  searchInput?.addEventListener("input", () => {
    activeResult = 0;
    entityResults = [];
    renderSearchResults();
    window.clearTimeout(searchTimer);
    searchController?.abort();
    const query = searchInput.value.trim();
    if (query.length < 2 || !dialog?.dataset.searchApi) return;
    searchController = new AbortController();
    searchTimer = window.setTimeout(async () => {
      try {
        const url = new URL(dialog.dataset.searchApi, window.location.origin);
        url.searchParams.set("q", query);
        const response = await fetch(url, {
          credentials: "same-origin",
          headers: { Accept: "application/json" },
          signal: searchController.signal,
          cache: "no-store",
        });
        if (!response.ok) throw new Error("Recherche indisponible");
        entityResults = (await response.json()).resultats || [];
        activeResult = 0;
        renderSearchResults();
      } catch (error) {
        if (error.name !== "AbortError") {
          entityResults = [];
          renderSearchResults();
        }
      }
    }, 180);
  });
  dialog?.addEventListener("click", (event) => {
    if (event.target === dialog) dialog.close();
  });
  dialog?.addEventListener("keydown", (event) => {
    const options = [...(results?.querySelectorAll(".command-result") || [])];
    if (event.key === "ArrowDown" || event.key === "ArrowUp") {
      event.preventDefault();
      if (options.length) {
        activeResult = (activeResult + (event.key === "ArrowDown" ? 1 : -1) + options.length) % options.length;
        renderSearchResults();
      }
    } else if (event.key === "Enter" && options.length) {
      event.preventDefault();
      options[activeResult]?.click();
    }
  });
  document.addEventListener("keydown", (event) => {
    if ((event.ctrlKey || event.metaKey) && event.key.toLocaleLowerCase() === "k") {
      event.preventDefault();
      showSearch();
    }
  });

  const chartRoot = document.querySelector("[data-report-chart]");
  let chartData = null;

  const makeMessage = (message, target = chartRoot) => {
    const paragraph = document.createElement("p");
    paragraph.className = "chart-empty";
    paragraph.textContent = message;
    target.replaceChildren(paragraph);
  };

  const chartInstances = new Map();
  const makeChartCanvas = (target, data) => {
    chartInstances.get(target)?.destroy();
    target.replaceChildren();
    const canvas = document.createElement("canvas");
    canvas.setAttribute("role", "img");
    canvas.setAttribute("aria-label", data.titre || "Graphique du rapport");
    target.append(canvas);
    if (!window.Chart) {
      makeMessage("La biblioth?que de graphiques n?est pas disponible.", target);
      return;
    }

    const palette = window.MatriXChartConfig.palette;
    const text = window.MatriXChartConfig.color("--color-text-muted", "#667783");
    const grid = window.MatriXChartConfig.color("--color-border", "#e3e8eb");
    const format = (value) => window.MatriXChartConfig.format(value, data.format);
    const isDoughnut = data.type === "doughnut" && data.labels.length <= 5;
    const isLine = data.type === "line";
    let datasets;
    if (isLine && data.series && Object.keys(data.series).length) {
      datasets = Object.entries(data.series).map(([label, values], index) => ({
        label,
        data: values,
        borderColor: palette[index % palette.length],
        backgroundColor: `${palette[index % palette.length]}55`,
        pointBackgroundColor: palette[index % palette.length],
        pointRadius: 3,
        pointHoverRadius: 5,
        borderWidth: 2.5,
        tension: 0.28,
        fill: false,
      }));
    } else {
      datasets = [{
        label: data.titre,
        data: data.valeurs,
        backgroundColor: isDoughnut ? palette.slice(0, data.labels.length) : palette[2],
        borderColor: isDoughnut ? window.MatriXChartConfig.color("--color-surface", "#fff") : palette[2],
        borderWidth: isDoughnut ? 2 : 0,
        borderRadius: isDoughnut ? 0 : 5,
        borderSkipped: false,
        maxBarThickness: 38,
      }];
    }

    const options = {
      responsive: true,
      maintainAspectRatio: false,
      animation: window.matchMedia("(prefers-reduced-motion: reduce)").matches ? false : { duration: 250 },
      plugins: {
        legend: { display: isDoughnut || datasets.length > 1, position: "bottom", labels: { color: text, usePointStyle: true, padding: 18 } },
        tooltip: { callbacks: { label: (context) => `${context.dataset.label || context.label}: ${format(context.parsed?.x ?? context.parsed?.y ?? context.parsed ?? context.raw)}` } },
      },
      scales: isDoughnut ? {} : {
        x: { ticks: { color: text, maxRotation: 0, autoSkip: true }, grid: { color: grid, drawBorder: false }, ...(isLine ? {} : { beginAtZero: true }) },
        y: { ticks: { color: text, callback: (value) => data.format === "montant" ? new Intl.NumberFormat("fr-FR", { notation: "compact", maximumFractionDigits: 1 }).format(value) : value }, grid: { color: grid, drawBorder: false }, beginAtZero: true },
      },
    };
    if (!isDoughnut && !isLine && data.labels.length > 6) {
      options.indexAxis = "y";
      options.scales = {
        x: { ticks: { color: text, callback: (value) => data.format === "montant" ? new Intl.NumberFormat("fr-FR", { notation: "compact", maximumFractionDigits: 1 }).format(value) : value }, grid: { color: grid, drawBorder: false }, beginAtZero: true },
        y: { ticks: { color: text }, grid: { display: false }, beginAtZero: true },
      };
    }
    const chart = new window.Chart(canvas, { type: isDoughnut ? "doughnut" : isLine ? "line" : "bar", data: { labels: data.labels, datasets }, options });
    chartInstances.set(target, chart);
  };

  const renderChart = (target = chartRoot, data = chartData) => {
    if (!data) return makeMessage("Les donn?es du graphique sont indisponibles.", target);
    if (!data.valeurs?.length || !data.labels?.length) return makeMessage("Aucune donn?e ? repr?senter sur cette p?riode.", target);
    makeChartCanvas(target, data);
  };

  const periodControl = document.querySelector("[data-chart-period]");
  const periodLabel = document.querySelector("[data-chart-period-label]");
  const updatedLabel = document.querySelector("[data-chart-updated]");
  const dataTable = document.querySelector("[data-chart-data-table]");
  const chartCard = chartRoot?.closest("[data-chart-api]");
  const retryButton = document.querySelector("[data-chart-retry]");

  const renderDataTable = () => {
    if (!dataTable || !chartData?.labels?.length) return;
    const table = document.createElement("table");
    const head = document.createElement("thead");
    const heading = document.createElement("tr");
    ["LibellÃ©", "Valeur"].forEach((text) => {
      const cell = document.createElement("th");
      cell.scope = "col";
      cell.textContent = text;
      heading.append(cell);
    });
    head.append(heading);
    const body = document.createElement("tbody");
    chartData.labels.forEach((label, index) => {
      const row = document.createElement("tr");
      const name = document.createElement("td");
      name.textContent = label;
      const value = document.createElement("td");
      value.textContent = window.MatriXChartConfig?.format(chartData.valeurs[index], chartData.format) || String(chartData.valeurs[index]);
      row.append(name, value);
      body.append(row);
    });
    table.append(head, body);
    dataTable.replaceChildren(table);
  };

  const loadChart = async () => {
    if (!chartCard) return renderChart(chartRoot, chartData);
    const endpoint = chartCard.dataset.chartApi;
    const params = new URLSearchParams();
    if (periodControl?.value) {
      params.set("periode", periodControl.value);
    } else {
      params.set("periode", "personnalisee");
      params.set("debut", chartData?.debut || chartCard.dataset.chartStart || "");
      params.set("fin", chartData?.fin || chartCard.dataset.chartEnd || "");
    }
    chartRoot.classList.add("is-loading");
    chartRoot.setAttribute("aria-busy", "true");
    const skeleton = document.createElement("p");
    skeleton.className = "chart-loading";
    skeleton.textContent = "Mise Ã  jour du graphiqueâ€¦";
    chartRoot.replaceChildren(skeleton);
    try {
      const response = await fetch(`${endpoint}?${params}`, {
        credentials: "same-origin",
        headers: { Accept: "application/json" },
        cache: "no-store",
      });
      if (!response.ok) throw new Error("Le graphique nâ€™a pas pu Ãªtre actualisÃ©.");
      chartData = await response.json();
      renderChart();
      renderDataTable();
      if (periodLabel) periodLabel.textContent = `${chartData.debut} â€” ${chartData.fin}`;
      if (updatedLabel) {
        updatedLabel.textContent = `Mis Ã  jour Ã  ${new Intl.DateTimeFormat("fr-FR", { hour: "2-digit", minute: "2-digit" }).format(new Date())}`;
      }
    } catch {
      makeMessage("Impossible de charger le graphique. VÃ©rifiez la connexion puis rÃ©essayez.");
      if (retryButton) retryButton.hidden = false;
    } finally {
      chartRoot.classList.remove("is-loading");
      chartRoot.setAttribute("aria-busy", "false");
    }
  };

  const exportCsvButton = document.querySelector("[data-chart-csv]");
  const exportCsv = (data, filename = "matrix-graphique.csv") => {
    if (!data?.labels?.length) return;
    const quote = (value) => {
      let safeValue = String(value);
      if (/^\s*[=+@-]/.test(safeValue)) safeValue = `'${safeValue}`;
      return `"${safeValue.replaceAll('"', '""')}"`;
    };
    const rows = [["LibellÃ©", "Valeur"], ...data.labels.map((label, index) => [label, data.valeurs[index]])];
    const csv = `\uFEFF${rows.map((row) => row.map(quote).join(",")).join("\r\n")}`;
    const url = URL.createObjectURL(new Blob([csv], { type: "text/csv;charset=utf-8" }));
    const link = document.createElement("a");
    link.href = url;
    link.download = filename;
    link.click();
    URL.revokeObjectURL(url);
  };
  exportCsvButton?.addEventListener("click", () => exportCsv(chartData));

  const exportPngButton = document.querySelector("[data-chart-png]");
  const exportPng = (target, filename) => {
    const sourceCanvas = target?.querySelector("canvas");
    if (!sourceCanvas) return;
    const link = document.createElement("a");
    link.download = filename;
    link.href = sourceCanvas.toDataURL("image/png");
    link.click();
  };
  exportPngButton?.addEventListener("click", () => exportPng(chartRoot, "matrix-graphique.png"));

  periodControl?.addEventListener("change", loadChart);
  retryButton?.addEventListener("click", loadChart);
  if (chartRoot) {
    loadChart();
    window.addEventListener("matrix:theme-change", () => renderChart(chartRoot, chartData));
  }

  const dashboardSection = document.querySelector("[data-dashboard-api]");
  const dashboardList = document.querySelector("[data-dashboard-chart-list]");
  const dashboardPeriod = document.querySelector("[data-dashboard-period]");
  const dashboardUpdated = document.querySelector("[data-dashboard-updated]");
  let dashboardData = [];

  const renderDashboard = () => {
    if (!dashboardList) return;
    for (const [target, chart] of chartInstances) {
      if (dashboardList.contains(target)) {
        chart.destroy();
        chartInstances.delete(target);
      }
    }
    if (!dashboardData.length) {
      makeMessage("Aucune donnÃ©e disponible pour cette pÃ©riode.", dashboardList);
      return;
    }
    const cards = dashboardData.map((data) => {
      const card = document.createElement("article");
      card.className = "dashboard-chart-card";
      card.dataset.graphType = data.type || "bar";
      const heading = document.createElement("div");
      heading.className = "dashboard-chart-heading";
      const title = document.createElement("h3");
      title.textContent = data.titre;
      const actions = document.createElement("div");
      actions.className = "dashboard-chart-actions";
      const csv = document.createElement("button");
      csv.className = "button-quiet";
      csv.type = "button";
      csv.textContent = "CSV";
      csv.setAttribute("aria-label", `Exporter ${data.titre} en CSV`);
      csv.addEventListener("click", () => exportCsv(data, `matrix-${data.id}.csv`));
      const png = document.createElement("button");
      png.className = "button-quiet";
      png.type = "button";
      png.textContent = "PNG";
      png.setAttribute("aria-label", `TÃ©lÃ©charger ${data.titre} en PNG`);
      png.addEventListener("click", () => exportPng(canvas, `matrix-${data.id}.png`));
      actions.append(csv, png);
      heading.append(title, actions);
      const canvas = document.createElement("div");
      canvas.className = "chart-canvas dashboard-chart-canvas";
      canvas.setAttribute("aria-label", data.titre);
      canvas.setAttribute("role", "group");
      const details = document.createElement("details");
      details.className = "chart-data-details";
      const summary = document.createElement("summary");
      summary.textContent = "Voir les donnÃ©es";
      const tableWrap = document.createElement("div");
      tableWrap.className = "table-wrap";
      const table = document.createElement("table");
      const thead = document.createElement("thead");
      const headerRow = document.createElement("tr");
      ["LibellÃ©", data.format === "montant" ? "Montant" : "Valeur"].forEach((label) => {
        const cell = document.createElement("th");
        cell.scope = "col";
        cell.textContent = label;
        headerRow.append(cell);
      });
      thead.append(headerRow);
      const tbody = document.createElement("tbody");
      data.labels.forEach((label, index) => {
        const row = document.createElement("tr");
        const name = document.createElement("td");
        name.textContent = label;
        const value = document.createElement("td");
        value.textContent = window.MatriXChartConfig?.format(data.valeurs[index], data.format) || String(data.valeurs[index]);
        row.append(name, value);
        tbody.append(row);
      });
      table.append(thead, tbody);
      tableWrap.append(table);
      details.append(summary, tableWrap);
      card.append(heading, canvas, details);
      renderChart(canvas, data);
      return card;
    });
    dashboardList.replaceChildren(...cards);
  };

  const loadDashboard = async () => {
    if (!dashboardSection || !dashboardList) return;
    const skeletons = Array.from({ length: 4 }, () => {
      const skeleton = document.createElement("article");
      skeleton.className = "dashboard-chart-card chart-loading";
      skeleton.setAttribute("aria-label", "Chargement du graphique");
      return skeleton;
    });
    dashboardList.replaceChildren(...skeletons);
    const params = new URLSearchParams({ periode: dashboardPeriod?.value || "30jours" });
    try {
      const response = await fetch(`${dashboardSection.dataset.dashboardApi}?${params}`, {
        credentials: "same-origin",
        headers: { Accept: "application/json" },
        cache: "no-store",
      });
      if (!response.ok) throw new Error("Chargement impossible");
      const payload = await response.json();
      dashboardData = payload.graphiques || [];
      renderDashboard();
      if (dashboardUpdated) {
        const time = new Intl.DateTimeFormat("fr-FR", { hour: "2-digit", minute: "2-digit" }).format(new Date());
        dashboardUpdated.textContent = `Mis Ã  jour Ã  ${time}`;
      }
    } catch {
      makeMessage("Impossible de charger les indicateurs. RÃ©essayez.", dashboardList);
      const retry = document.createElement("button");
      retry.className = "button-quiet";
      retry.type = "button";
      retry.textContent = "RÃ©essayer";
      retry.addEventListener("click", loadDashboard);
      dashboardList.append(retry);
    }
  };

  if (dashboardSection && dashboardList) {
    dashboardPeriod?.addEventListener("change", loadDashboard);
    document.querySelector("[data-dashboard-refresh]")?.addEventListener("click", loadDashboard);
    loadDashboard();
    window.setInterval(loadDashboard, 60_000);
    window.addEventListener("matrix:theme-change", renderDashboard);
  }
})();
