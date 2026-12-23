(() => {
  const root = document.documentElement;
  const themeButton = document.querySelector("[data-theme-toggle]");
  const themeIcon = document.querySelector("[data-theme-icon]");
  const themeLabel = document.querySelector("[data-theme-label]");

  const readThemePreference = () => {
    try {
      return window.localStorage.getItem("matrix-theme");
    } catch {
      return null;
    }
  };

  const currentTheme = () => (root.dataset.theme === "dark" ? "dark" : "light");

  const updateThemeButton = () => {
    const dark = currentTheme() === "dark";
    if (themeIcon) themeIcon.textContent = dark ? "\u2600" : "\u263E";
    if (themeLabel) {
      themeLabel.textContent = dark ? "Activer le th\u00e8me clair" : "Activer le th\u00e8me sombre";
    }
    if (themeButton) {
      const label = dark ? "Activer le th\u00e8me clair" : "Activer le th\u00e8me sombre";
      themeButton.setAttribute("aria-label", label);
      themeButton.setAttribute("aria-pressed", String(dark));
      themeButton.title = dark
        ? "Th\u00e8me sombre \u00b7 basculer en clair"
        : "Th\u00e8me clair \u00b7 basculer en sombre";
    }
  };

  const savedTheme = readThemePreference();
  if (savedTheme === "dark" || savedTheme === "light") {
    root.dataset.theme = savedTheme;
  } else {
    root.dataset.theme = "light";
  }
  updateThemeButton();

  themeButton?.addEventListener("click", () => {
    const nextTheme = currentTheme() === "dark" ? "light" : "dark";
    root.dataset.theme = nextTheme;
    try {
      window.localStorage.setItem("matrix-theme", nextTheme);
    } catch {
      // Storage may be disabled; theme stays active in DOM.
    }
    updateThemeButton();
    window.dispatchEvent(new CustomEvent("matrix:theme-change", { detail: { theme: nextTheme } }));
  });

  // Active navigation link highlighting
  const currentPath = window.location.pathname.replace(/\/$/, "");
  document.querySelectorAll(".sidebar-nav a").forEach((link) => {
    const linkPath = new URL(link.href, window.location.origin).pathname.replace(/\/$/, "");
    if (linkPath === currentPath || (linkPath !== "" && currentPath.startsWith(`${linkPath}/`))) {
      link.setAttribute("aria-current", "page");
    }
  });

  // Toast auto-dismiss & manual close
  document.querySelectorAll("[data-toast]").forEach((toast) => {
    const closeBtn = toast.querySelector("[data-toast-close]");
    const dismiss = () => {
      toast.classList.add("is-dismissed");
      window.setTimeout(() => toast.remove(), 220);
    };
    closeBtn?.addEventListener("click", dismiss);
    let timer = window.setTimeout(dismiss, 6500);
    toast.addEventListener("mouseenter", () => window.clearTimeout(timer));
    toast.addEventListener("mouseleave", () => {
      timer = window.setTimeout(dismiss, 3000);
    });
  });

  // Status badge mapping across all 4 profiles and document types
  const STATUS_MAP = {
    "Valid\u00e9e": "success",
    "Valid\u00e9": "success",
    "Pay\u00e9e": "success",
    "Sold\u00e9e": "success",
    "R\u00e9ceptionn\u00e9e": "success",
    "Accept\u00e9e": "success",
    "Disponible": "success",
    "Actif": "success",
    "En cours": "info",
    "\u00c0 cr\u00e9dit": "info",
    "\u00c9carts identifi\u00e9s": "warning",
    "En attente": "warning",
    "En attente de validation": "warning",
    "Alerte": "warning",
    "Rejet\u00e9e": "danger",
    "Refus\u00e9e": "danger",
    "Annul\u00e9e": "danger",
    "D\u00e9sactiv\u00e9": "danger",
    "Brouillon": "neutral",
    "Inactif": "neutral",
  };

  document.querySelectorAll(".table-wrap table").forEach((table) => {
    if (!table.tHead || !table.tBodies.length || table.closest(".chart-data-details")) return;
    const headers = [...table.tHead.rows[0].cells].map((cell) => cell.textContent.trim());
    [...table.tBodies[0].rows].forEach((row) => {
      [...row.cells].forEach((cell, index) => {
        if (headers[index]) cell.dataset.label = headers[index];
        const text = cell.textContent.trim();
        const status = STATUS_MAP[text];
        if (status && cell.children.length === 0) {
          const badge = document.createElement("span");
          badge.className = "status-cell";
          badge.dataset.status = status;
          badge.textContent = text;
          cell.replaceChildren(badge);
        }
      });
    });

    table.dataset.responsiveCards = "true";
    const wrapper = table.closest(".table-wrap");
    if (wrapper && !wrapper.previousElementSibling?.classList?.contains("table-toolbar")) {
      const toolbar = document.createElement("div");
      toolbar.className = "table-toolbar";

      const filter = document.createElement("input");
      filter.type = "search";
      filter.className = "table-local-filter";
      filter.placeholder = "Filtrer les lignes affich\u00e9es\u2026";
      filter.setAttribute("aria-label", "Filtrer les lignes affich\u00e9es du tableau");

      const count = document.createElement("span");
      count.className = "table-row-count tabular-nums";
      const totalRows = [...table.tBodies[0].rows].filter((r) => !r.querySelector("td[colspan]")).length;
      if (totalRows > 0) {
        count.textContent = `${totalRows} ligne${totalRows > 1 ? "s" : ""}`;
      }

      toolbar.append(filter, count);
      wrapper.before(toolbar);

      filter.addEventListener("input", () => {
        const query = filter.value.trim().toLocaleLowerCase("fr");
        let visible = 0;
        [...table.tBodies[0].rows].forEach((row) => {
          if (row.querySelector("td[colspan]")) return;
          const match = row.textContent.toLocaleLowerCase("fr").includes(query);
          row.hidden = !match;
          if (match) visible += 1;
        });
        if (totalRows > 0) {
          count.textContent = `${visible} / ${totalRows} ligne${totalRows > 1 ? "s" : ""}`;
        }
      });
    }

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

  // Password strength meter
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
    const labels = ["Tr\u00e8s faible", "Faible", "Moyen", "Bon", "Robuste"];
    strength.dataset.level = String(score);
    strength.querySelector("small").textContent = value
      ? `Robustesse indicative : ${labels[score]}.`
      : "Saisissez un mot de passe pour voir son indicateur de robustesse.";
    strength.setAttribute(
      "aria-label",
      value ? `Robustesse indicative : ${labels[score]}` : "Indicateur de robustesse du mot de passe",
    );
  });

  document.querySelectorAll("[data-print]").forEach((button) => {
    button.addEventListener("click", () => window.print());
  });

  // Validation forms: preserve exact submission semantics + highlight motif on reject
  document.querySelectorAll("[data-validation-form]").forEach((form) => {
    const reason = form.querySelector("[name='motif']");
    form.addEventListener("submit", (event) => {
      if (event.submitter?.value === "refuser" && !reason?.value.trim()) {
        event.preventDefault();
        reason.classList.add("is-motif-error");
        reason.setCustomValidity("Un motif est n\u00e9cessaire pour rejeter cette demande.");
        reason.reportValidity();
        reason.focus();
      } else {
        reason?.setCustomValidity("");
      }
    });
    reason?.addEventListener("input", () => {
      reason.setCustomValidity("");
      reason.classList.remove("is-motif-error");
    });
  });

  // Confirmation / Rejection modal dialog (pure UI wrapper around existing POST forms)
  const confirmDialog = document.querySelector("[data-confirm-dialog]");
  const confirmTitle = confirmDialog?.querySelector("[data-confirm-title]");
  const confirmBody = confirmDialog?.querySelector("[data-confirm-body]");
  const confirmMotifGroup = confirmDialog?.querySelector("[data-confirm-motif-group]");
  const confirmMotifInput = confirmDialog?.querySelector("[data-confirm-motif-input]");
  const confirmMotifError = confirmDialog?.querySelector("[data-confirm-motif-error]");
  const confirmSubmitBtn = confirmDialog?.querySelector("[data-confirm-submit]");
  const confirmCancelBtns = confirmDialog?.querySelectorAll("[data-confirm-cancel]");
  let pendingModalAction = null;

  confirmCancelBtns?.forEach((btn) => {
    btn.addEventListener("click", () => {
      pendingModalAction = null;
      confirmDialog?.close();
    });
  });

  confirmDialog?.addEventListener("click", (event) => {
    if (event.target === confirmDialog) {
      pendingModalAction = null;
      confirmDialog.close();
    }
  });

  confirmMotifInput?.addEventListener("input", () => {
    if (confirmMotifError) confirmMotifError.hidden = true;
    confirmMotifInput.classList.remove("is-motif-error");
  });

  confirmSubmitBtn?.addEventListener("click", () => {
    if (!pendingModalAction) return;
    const { form, submitterName, submitterValue, motifField, requireMotif } = pendingModalAction;
    if (requireMotif) {
      const value = confirmMotifInput?.value.trim() || "";
      if (!value) {
        if (confirmMotifError) confirmMotifError.hidden = false;
        confirmMotifInput?.classList.add("is-motif-error");
        confirmMotifInput?.focus();
        return;
      }
      if (motifField) motifField.value = value;
    }
    if (submitterName && submitterValue) {
      let hidden = form.querySelector(`input[type="hidden"][data-modal-submitter="true"]`);
      if (!hidden) {
        hidden = document.createElement("input");
        hidden.type = "hidden";
        hidden.dataset.modalSubmitter = "true";
        form.append(hidden);
      }
      hidden.name = submitterName;
      hidden.value = submitterValue;
    }
    confirmDialog?.close();
    pendingModalAction = null;
    form.submit();
  });

  document.querySelectorAll("[data-confirm-trigger]").forEach((trigger) => {
    trigger.addEventListener("click", (event) => {
      if (!confirmDialog || typeof confirmDialog.showModal !== "function") return;
      const form = trigger.closest("form");
      if (!form) return;
      event.preventDefault();
      const requireMotif = trigger.dataset.requireMotif === "true";
      const motifSelector = trigger.dataset.motifTarget || "[name='motif']";
      const motifField = form.querySelector(motifSelector);
      const tone = trigger.dataset.confirmTone || "warning";

      if (confirmTitle) confirmTitle.textContent = trigger.dataset.confirmTitle || "Confirmer l\u2019action";
      if (confirmBody) confirmBody.textContent = trigger.dataset.confirmMessage || "";
      confirmDialog.dataset.tone = tone;

      if (confirmMotifGroup) confirmMotifGroup.hidden = !requireMotif;
      if (confirmMotifError) confirmMotifError.hidden = true;
      if (confirmMotifInput) {
        confirmMotifInput.value = motifField?.value || "";
        confirmMotifInput.classList.remove("is-motif-error");
      }
      if (confirmSubmitBtn) {
        confirmSubmitBtn.textContent = trigger.dataset.confirmButton || "Confirmer";
        confirmSubmitBtn.dataset.tone = tone;
      }

      pendingModalAction = {
        form,
        submitterName: trigger.name || "",
        submitterValue: trigger.value || "",
        motifField,
        requireMotif,
      };
      confirmDialog.showModal();
      if (requireMotif) confirmMotifInput?.focus();
    });
  });

  // Live line estimator on sales draft form
  document.querySelectorAll("[data-line-form]").forEach((form) => {
    const product = form.querySelector("[data-product-selector]");
    const quantity = form.querySelector("input[name='quantite']");
    const estimate = form.querySelector("[data-line-estimate]");
    const updateEstimate = () => {
      if (!estimate) return;
      const option = product?.selectedOptions[0];
      const amount = Number(quantity?.value || 0);
      if (!option?.dataset.prix || !amount) {
        estimate.textContent = "Choisissez un produit et une quantit\u00e9.";
        estimate.removeAttribute("data-warning");
        return;
      }
      const available = Number(option.dataset.stock || 0);
      const total = Math.round(Number(option.dataset.prix) * amount);
      const formattedTotal = new Intl.NumberFormat("fr-FR", { maximumFractionDigits: 0 }).format(total);
      const formattedAvail = new Intl.NumberFormat("fr-FR", { maximumFractionDigits: 3 }).format(available);
      estimate.textContent = `${formattedTotal} FCFA estim\u00e9s \u00b7 ${formattedAvail} ${option.dataset.unite} en stock`;
      estimate.toggleAttribute("data-warning", amount > available);
      if (amount > available) estimate.textContent += " \u00b7 quantit\u00e9 sup\u00e9rieure au stock affich\u00e9";
    };
    product?.addEventListener("change", updateEstimate);
    quantity?.addEventListener("input", updateEstimate);
  });

  // Responsive sidebar drawer
  const menuButton = document.querySelector(".mobile-menu-button");
  const sidebar = document.querySelector(".app-sidebar");
  const backdrop = document.querySelector("[data-sidebar-backdrop]");

  const closeSidebar = () => {
    if (!sidebar) return;
    sidebar.classList.remove("is-open");
    backdrop?.classList.remove("is-visible");
    menuButton?.setAttribute("aria-expanded", "false");
  };

  if (menuButton && sidebar) {
    menuButton.addEventListener("click", () => {
      const isOpen = sidebar.classList.toggle("is-open");
      backdrop?.classList.toggle("is-visible", isOpen);
      menuButton.setAttribute("aria-expanded", String(isOpen));
    });
    backdrop?.addEventListener("click", closeSidebar);
    document.addEventListener("keydown", (event) => {
      if (event.key === "Escape" && sidebar.classList.contains("is-open")) {
        closeSidebar();
      }
    });
  }

  // Command palette (Ctrl+K)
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
    const modules = permittedLinks.filter((link) =>
      link.textContent.trim().toLocaleLowerCase("fr").includes(query),
    );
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
    visibleEntities.forEach((item, index) =>
      addOption(item.titre, `${item.categorie} \u00b7 ${item.detail}`, item.url, modules.length + index),
    );
    if (!modules.length && !visibleEntities.length) {
      const empty = document.createElement("p");
      empty.className = "command-empty";
      empty.textContent = "Aucune page accessible ne correspond \u00e0 cette recherche.";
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

  // Chart data tables, exports, and Chart.js lifecycle
  const chartRoot = document.querySelector("[data-report-chart]");
  let chartData = null;

  const makeMessage = (message, target = chartRoot) => {
    if (!target) return;
    const paragraph = document.createElement("p");
    paragraph.className = "chart-empty";
    paragraph.textContent = message;
    target.replaceChildren(paragraph);
  };

  const renderChart = (target = chartRoot, data = chartData) => {
    if (!target) return;
    if (window.MatriXChartRenderer) {
      window.MatriXChartRenderer.mount(target, data);
    } else {
      makeMessage("Les donn\u00e9es du graphique sont indisponibles.", target);
    }
  };

  const buildDataTableElement = (data) => {
    const table = document.createElement("table");
    const head = document.createElement("thead");
    const heading = document.createElement("tr");

    const hasSeries = Boolean(data.series && Object.keys(data.series).length);
    const columns = hasSeries
      ? ["Libell\u00e9", ...Object.keys(data.series)]
      : ["Libell\u00e9", data.format === "montant" ? "Montant" : "Valeur"];

    columns.forEach((text) => {
      const cell = document.createElement("th");
      cell.scope = "col";
      cell.textContent = text;
      heading.append(cell);
    });
    head.append(heading);

    const body = document.createElement("tbody");
    (data.labels || []).forEach((label, index) => {
      const row = document.createElement("tr");
      const name = document.createElement("td");
      name.textContent = label;
      row.append(name);

      if (hasSeries) {
        Object.values(data.series).forEach((vals) => {
          const cell = document.createElement("td");
          cell.className = "tabular-nums";
          cell.textContent =
            window.MatriXChartConfig?.format(vals[index] ?? 0, data.format) || String(vals[index] ?? 0);
          row.append(cell);
        });
      } else {
        const value = document.createElement("td");
        value.className = "tabular-nums";
        value.textContent =
          window.MatriXChartConfig?.format(data.valeurs[index], data.format) || String(data.valeurs[index]);
        row.append(value);
      }
      body.append(row);
    });
    table.append(head, body);
    return table;
  };

  const periodControl = document.querySelector("[data-chart-period]");
  const periodLabel = document.querySelector("[data-chart-period-label]");
  const updatedLabel = document.querySelector("[data-chart-updated]");
  const dataTable = document.querySelector("[data-chart-data-table]");
  const chartCard = chartRoot?.closest("[data-chart-api]");
  const retryButton = document.querySelector("[data-chart-retry]");

  const renderDataTable = () => {
    if (!dataTable || !chartData?.labels?.length) return;
    dataTable.replaceChildren(buildDataTableElement(chartData));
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
    const skeleton = document.createElement("div");
    skeleton.className = "chart-skeleton";
    skeleton.setAttribute("aria-label", "Mise \u00e0 jour du graphique");
    chartRoot.replaceChildren(skeleton);
    try {
      const response = await fetch(`${endpoint}?${params}`, {
        credentials: "same-origin",
        headers: { Accept: "application/json" },
        cache: "no-store",
      });
      if (!response.ok) throw new Error("Le graphique n\u2019a pas pu \u00eatre actualis\u00e9.");
      chartData = await response.json();
      renderChart();
      renderDataTable();
      if (periodLabel) periodLabel.textContent = `${chartData.debut} \u2014 ${chartData.fin}`;
      if (updatedLabel) {
        updatedLabel.textContent = `Mis \u00e0 jour \u00e0 ${new Intl.DateTimeFormat("fr-FR", {
          hour: "2-digit",
          minute: "2-digit",
        }).format(new Date())}`;
      }
      if (retryButton) retryButton.hidden = true;
    } catch {
      makeMessage("Impossible de charger le graphique. V\u00e9rifiez la connexion puis r\u00e9essayez.");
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
    const hasSeries = Boolean(data.series && Object.keys(data.series).length);
    const header = hasSeries ? ["Libell\u00e9", ...Object.keys(data.series)] : ["Libell\u00e9", "Valeur"];
    const bodyRows = data.labels.map((label, index) =>
      hasSeries
        ? [label, ...Object.values(data.series).map((vals) => vals[index] ?? 0)]
        : [label, data.valeurs[index]],
    );
    const rows = [header, ...bodyRows];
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

  // Dashboard dynamic charts grid
  const dashboardSection = document.querySelector("[data-dashboard-api]");
  const dashboardList = document.querySelector("[data-dashboard-chart-list]");
  const dashboardPeriod = document.querySelector("[data-dashboard-period]");
  const dashboardUpdated = document.querySelector("[data-dashboard-updated]");
  let dashboardData = [];
  let dashboardIntervalId = null;

  const CHART_KIND_BADGES = {
    mixed: "Mixte \u00b7 Barres + Ligne",
    doughnut: "R\u00e9partition \u00b7 KPI",
    line: "Tendance",
    bar: "Comparatif",
  };

  const renderDashboard = () => {
    if (!dashboardList) return;
    window.MatriXChartRenderer?.destroyWithin(dashboardList);
    if (!dashboardData.length) {
      makeMessage("Aucune donn\u00e9e disponible pour cette p\u00e9riode.", dashboardList);
      return;
    }
    const cards = dashboardData.map((data) => {
      const card = document.createElement("article");
      card.className = "dashboard-chart-card";
      card.dataset.graphType = data.type || "bar";
      card.dataset.graphId = data.id || "";

      const heading = document.createElement("div");
      heading.className = "dashboard-chart-heading";

      const titleGroup = document.createElement("div");
      titleGroup.className = "dashboard-chart-title-group";
      const kindTag = document.createElement("span");
      kindTag.className = "chart-kind-pill";
      kindTag.textContent =
        data.orientation === "horizontal"
          ? "Barres horizontales"
          : data.seuils
            ? "Stock vs Seuil min"
            : CHART_KIND_BADGES[data.type] || "Indicateur";
      const title = document.createElement("h3");
      title.textContent = data.titre;
      titleGroup.append(kindTag, title);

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
      png.setAttribute("aria-label", `T\u00e9l\u00e9charger ${data.titre} en PNG`);

      const canvas = document.createElement("div");
      canvas.className = "chart-canvas dashboard-chart-canvas";
      canvas.setAttribute("aria-label", data.titre);
      canvas.setAttribute("role", "group");

      png.addEventListener("click", () => exportPng(canvas, `matrix-${data.id}.png`));
      actions.append(csv, png);
      heading.append(titleGroup, actions);

      const details = document.createElement("details");
      details.className = "chart-data-details";
      const summary = document.createElement("summary");
      summary.textContent = "Voir les donn\u00e9es chiffr\u00e9es";
      const tableWrap = document.createElement("div");
      tableWrap.className = "table-wrap";
      tableWrap.append(buildDataTableElement(data));
      details.append(summary, tableWrap);

      card.append(heading, canvas, details);
      renderChart(canvas, data);
      return card;
    });
    dashboardList.replaceChildren(...cards);
  };

  const loadDashboard = async () => {
    if (!dashboardSection || !dashboardList) return;
    window.MatriXChartRenderer?.destroyWithin(dashboardList);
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
        const time = new Intl.DateTimeFormat("fr-FR", {
          hour: "2-digit",
          minute: "2-digit",
        }).format(new Date());
        dashboardUpdated.textContent = `Actualis\u00e9 \u00e0 ${time}`;
      }
    } catch {
      makeMessage("Impossible de charger les indicateurs. R\u00e9essayez.", dashboardList);
      const retry = document.createElement("button");
      retry.className = "button-quiet";
      retry.type = "button";
      retry.textContent = "R\u00e9essayer";
      retry.addEventListener("click", loadDashboard);
      dashboardList.append(retry);
    }
  };

  if (dashboardSection && dashboardList) {
    dashboardPeriod?.addEventListener("change", loadDashboard);
    document.querySelector("[data-dashboard-refresh]")?.addEventListener("click", loadDashboard);
    loadDashboard();
    dashboardIntervalId = window.setInterval(loadDashboard, 60_000);
    window.addEventListener("matrix:theme-change", renderDashboard);
  }

  // Clean unmount teardown of Chart.js instances and timers
  window.addEventListener("pagehide", () => {
    if (dashboardIntervalId) window.clearInterval(dashboardIntervalId);
    window.MatriXChartRenderer?.destroy(chartRoot);
    window.MatriXChartRenderer?.destroyWithin(dashboardList);
  });
})();
