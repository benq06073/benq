/* BENQ listing price history — one chart per product, Chart.js, RTL/Persian. */
(function () {
  const openBtn = document.querySelector("[data-price-history-open]");
  const dialog = document.querySelector("[data-price-history-dialog]");
  if (!openBtn || !dialog || typeof Chart === "undefined") return;

  const urlBase = openBtn.getAttribute("data-price-history-url");
  const canvas = dialog.querySelector("[data-price-history-canvas]");
  const chartWrap = dialog.querySelector("[data-price-history-chart-wrap]");
  const emptyEl = dialog.querySelector("[data-price-history-empty]");
  const loadingEl = dialog.querySelector("[data-price-history-loading]");
  const statsEl = dialog.querySelector("[data-price-history-stats]");
  const rangeButtons = dialog.querySelectorAll("[data-range]");
  const closeButtons = dialog.querySelectorAll("[data-price-history-close]");

  let chart = null;
  let activeRange = "30d";
  let abortController = null;

  const lagoon = "#0f766e";
  const ink = "#122630";
  const muted = "#3e515b";
  const up = "#b42318";
  const down = "#0f766e";

  function faPrice(n) {
    try {
      return Number(n).toLocaleString("fa-IR");
    } catch (_) {
      return String(n);
    }
  }

  function setLoading(on) {
    loadingEl.hidden = !on;
  }

  function setEmpty(on, message) {
    emptyEl.hidden = !on;
    chartWrap.hidden = on;
    statsEl.hidden = on;
    if (message) emptyEl.querySelector("p").textContent = message;
  }

  function updateStats(data) {
    statsEl.hidden = false;
    statsEl.querySelector("[data-stat-current]").textContent = data.current_label;
    statsEl.querySelector("[data-stat-lowest]").textContent = data.lowest_label;
    statsEl.querySelector("[data-stat-highest]").textContent = data.highest_label;
    const changeEl = statsEl.querySelector("[data-stat-change]");
    const wrap = statsEl.querySelector("[data-stat-change-wrap]");
    wrap.classList.remove("is-up", "is-down", "is-flat");
    if (data.direction === "up") {
      wrap.classList.add("is-up");
      changeEl.textContent = `↑ ${data.change_label} (${data.change_pct_label}٪)`;
    } else if (data.direction === "down") {
      wrap.classList.add("is-down");
      changeEl.textContent = `↓ ${data.change_label} (${data.change_pct_label}٪)`;
    } else {
      wrap.classList.add("is-flat");
      changeEl.textContent = "بدون تغییر";
    }
  }

  function segmentColors(points) {
    const colors = [];
    for (let i = 0; i < points.length - 1; i += 1) {
      const a = points[i].price;
      const b = points[i + 1].price;
      if (b > a) colors.push(up);
      else if (b < a) colors.push(down);
      else colors.push(lagoon);
    }
    return colors;
  }

  function renderChart(data) {
    const points = data.points || [];
    if (!points.length) {
      if (chart) {
        chart.destroy();
        chart = null;
      }
      setEmpty(true, data.empty_message || "هنوز تاریخچه قیمتی موجود نیست.");
      return;
    }
    setEmpty(false);
    updateStats(data);

    const labels = points.map((p) => p.label);
    const values = points.map((p) => p.price);
    const colors = segmentColors(points);

    const dataset = {
      label: "قیمت",
      data: values,
      borderColor: lagoon,
      backgroundColor: "rgba(15, 118, 110, 0.12)",
      fill: true,
      tension: 0.35,
      pointRadius: points.length === 1 ? 4 : 3,
      pointHoverRadius: 6,
      pointBackgroundColor: "#fff",
      pointBorderColor: lagoon,
      pointBorderWidth: 2,
      borderWidth: 2.4,
      segment: {
        borderColor: (ctx) => colors[ctx.p0DataIndex] || lagoon,
      },
    };

    if (chart) {
      chart.data.labels = labels;
      chart.data.datasets[0] = dataset;
      chart.update("active");
      return;
    }

    chart = new Chart(canvas.getContext("2d"), {
      type: "line",
      data: { labels, datasets: [dataset] },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        animation: { duration: 650, easing: "easeOutQuart" },
        interaction: { mode: "index", intersect: false },
        plugins: {
          legend: { display: false },
          tooltip: {
            rtl: true,
            titleFont: { family: "inherit" },
            bodyFont: { family: "inherit" },
            backgroundColor: ink,
            titleColor: "#fff",
            bodyColor: "#fff",
            padding: 12,
            cornerRadius: 10,
            displayColors: false,
            callbacks: {
              title: (items) => (items[0] ? points[items[0].dataIndex].label : ""),
              label: (item) => `${faPrice(item.raw)} تومان`,
            },
          },
        },
        scales: {
          x: {
            grid: { display: false },
            ticks: {
              color: muted,
              maxRotation: 0,
              autoSkip: true,
              maxTicksLimit: 6,
              font: { size: 11, family: "inherit" },
            },
            border: { display: false },
          },
          y: {
            position: "left",
            grid: { color: "rgba(18, 38, 48, 0.06)", drawBorder: false },
            ticks: {
              color: muted,
              font: { size: 11, family: "inherit" },
              callback: (value) => faPrice(value),
            },
            border: { display: false },
          },
        },
      },
    });
  }

  async function loadRange(range) {
    activeRange = range;
    rangeButtons.forEach((btn) => {
      const on = btn.getAttribute("data-range") === range;
      btn.classList.toggle("is-active", on);
      btn.setAttribute("aria-selected", on ? "true" : "false");
    });

    if (abortController) abortController.abort();
    abortController = new AbortController();
    setLoading(true);
    try {
      const res = await fetch(`${urlBase}?range=${encodeURIComponent(range)}`, {
        headers: { Accept: "application/json" },
        signal: abortController.signal,
      });
      if (!res.ok) throw new Error("bad status");
      const data = await res.json();
      renderChart(data);
    } catch (err) {
      if (err.name === "AbortError") return;
      setEmpty(true, "بارگذاری تاریخچه قیمت ممکن نشد.");
    } finally {
      setLoading(false);
    }
  }

  function openDialog() {
    if (typeof dialog.showModal === "function") dialog.showModal();
    else dialog.setAttribute("open", "");
    loadRange(activeRange);
  }

  function closeDialog() {
    if (typeof dialog.close === "function") dialog.close();
    else dialog.removeAttribute("open");
  }

  openBtn.addEventListener("click", openDialog);
  closeButtons.forEach((btn) => btn.addEventListener("click", closeDialog));
  dialog.addEventListener("click", (event) => {
    if (event.target === dialog) closeDialog();
  });
  rangeButtons.forEach((btn) => {
    btn.addEventListener("click", () => loadRange(btn.getAttribute("data-range")));
  });

  // Default selected range matches Digikala-style 30d
  rangeButtons.forEach((btn) => {
    const on = btn.getAttribute("data-range") === "30d";
    btn.classList.toggle("is-active", on);
    btn.setAttribute("aria-selected", on ? "true" : "false");
  });
})();
