/* BENQ header search suggest: recent (localStorage) + popular chips. */
(function () {
  const wrap = document.querySelector("[data-search-wrap]");
  if (!wrap) return;

  const form = wrap.querySelector("[data-search-form]");
  const input = wrap.querySelector("[data-search-input]");
  const panel = wrap.querySelector("[data-search-suggest]");
  const recentSection = wrap.querySelector("[data-search-recent-section]");
  const recentEl = wrap.querySelector("[data-search-recent]");
  const clearBtn = wrap.querySelector("[data-search-clear]");
  if (!form || !input || !panel) return;

  const STORAGE_KEY = "benq_recent_searches";
  const MAX_RECENT = 8;
  const listUrl = form.getAttribute("action") || "/phones/";

  function readRecent() {
    try {
      const raw = localStorage.getItem(STORAGE_KEY);
      const parsed = raw ? JSON.parse(raw) : [];
      if (!Array.isArray(parsed)) return [];
      return parsed
        .filter((item) => typeof item === "string" && item.trim())
        .map((item) => item.trim())
        .slice(0, MAX_RECENT);
    } catch (_err) {
      return [];
    }
  }

  function writeRecent(items) {
    localStorage.setItem(STORAGE_KEY, JSON.stringify(items.slice(0, MAX_RECENT)));
  }

  function addRecent(term) {
    const value = String(term || "").trim();
    if (!value) return;
    const next = [value].concat(readRecent().filter((item) => item.toLowerCase() !== value.toLowerCase()));
    writeRecent(next);
  }

  function chipHtml(term, kind) {
    const href = `${listUrl}?q=${encodeURIComponent(term)}`;
    const icon =
      kind === "recent"
        ? '<svg viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="8"/><path d="M12 8v4l2.5 1.5"/></svg>'
        : "";
    return `<a class="search-chip search-chip-${kind}" href="${href}">${icon}<span></span></a>`;
  }

  function renderRecent() {
    if (!recentSection || !recentEl) return;
    const items = readRecent();
    recentEl.innerHTML = "";
    if (!items.length) {
      recentSection.hidden = true;
      return;
    }
    recentSection.hidden = false;
    items.forEach((term) => {
      const temp = document.createElement("div");
      temp.innerHTML = chipHtml(term, "recent");
      const link = temp.firstElementChild;
      link.querySelector("span").textContent = term;
      recentEl.appendChild(link);
    });
  }

  function openPanel() {
    renderRecent();
    const hasRecent = recentSection && !recentSection.hidden;
    const hasPopular = Boolean(panel.querySelector(".search-chip-popular"));
    if (!hasRecent && !hasPopular) {
      panel.hidden = true;
      input.setAttribute("aria-expanded", "false");
      wrap.classList.remove("is-open");
      return;
    }
    panel.hidden = false;
    input.setAttribute("aria-expanded", "true");
    wrap.classList.add("is-open");
  }

  function closePanel() {
    panel.hidden = true;
    input.setAttribute("aria-expanded", "false");
    wrap.classList.remove("is-open");
  }

  input.addEventListener("focus", openPanel);
  input.addEventListener("click", openPanel);

  form.addEventListener("submit", function () {
    addRecent(input.value);
  });

  panel.addEventListener("click", function (event) {
    const chip = event.target.closest(".search-chip");
    if (!chip) return;
    const term = chip.querySelector("span");
    if (term && term.textContent) addRecent(term.textContent);
  });

  if (clearBtn) {
    clearBtn.addEventListener("click", function () {
      writeRecent([]);
      renderRecent();
      if (!panel.querySelector(".search-chip-popular")) closePanel();
    });
  }

  document.addEventListener("click", function (event) {
    if (!wrap.contains(event.target)) closePanel();
  });

  document.addEventListener("keydown", function (event) {
    if (event.key === "Escape" && wrap.classList.contains("is-open")) {
      closePanel();
      input.blur();
    }
  });
})();
