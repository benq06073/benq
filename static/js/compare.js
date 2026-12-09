(() => {
  const STORAGE_KEY = "benq_compare";
  const MAX_ITEMS = 4;
  const MIN_ITEMS = 2;
  const DIGITS = "۰۱۲۳۴۵۶۷۸۹";
  const SAFE_PATH = /^\/(?!\/|\\)[\w\-./%?=&]*$/i;

  const bar = document.querySelector("[data-compare-bar]");
  const itemsEl = document.querySelector("[data-compare-items]");
  const countEl = document.querySelector("[data-compare-count]");
  const goLink = document.querySelector("[data-compare-go]");
  const toastEl = document.querySelector("[data-compare-toast]");
  if (!bar || !itemsEl || !countEl || !goLink) return;

  let toastTimer = null;

  function faDigits(value) {
    return String(value).replace(/\d/g, (d) => DIGITS[d]);
  }

  function safePath(value) {
    const text = String(value || "").trim();
    return SAFE_PATH.test(text) ? text : "";
  }

  function sanitizeItem(raw) {
    if (!raw || typeof raw !== "object") return null;
    const slug = typeof raw.slug === "string" ? raw.slug.trim() : "";
    if (!slug || !/^[\w\-]+$/.test(slug)) return null;
    return {
      slug,
      title: String(raw.title || "").slice(0, 180),
      price: String(raw.price || "").slice(0, 40),
      image: safePath(raw.image),
      url: safePath(raw.url) || `/phones/${encodeURIComponent(slug)}/`,
    };
  }

  function readItems() {
    try {
      const raw = localStorage.getItem(STORAGE_KEY);
      const parsed = raw ? JSON.parse(raw) : [];
      if (!Array.isArray(parsed)) return [];
      return parsed.map(sanitizeItem).filter(Boolean).slice(0, MAX_ITEMS);
    } catch (_err) {
      return [];
    }
  }

  function writeItems(items) {
    localStorage.setItem(
      STORAGE_KEY,
      JSON.stringify(items.map(sanitizeItem).filter(Boolean).slice(0, MAX_ITEMS))
    );
  }

  function compareUrl(items) {
    const base = goLink.getAttribute("href").split("?")[0];
    if (!items.length) return base;
    return `${base}?slugs=${encodeURIComponent(items.map((item) => item.slug).join(","))}`;
  }

  function showToast(message) {
    if (!toastEl) return;
    toastEl.textContent = message;
    toastEl.hidden = false;
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => {
      toastEl.hidden = true;
    }, 2600);
  }

  function syncToggleButtons(items) {
    const selected = new Set(items.map((item) => item.slug));
    document.querySelectorAll("[data-compare-toggle]").forEach((button) => {
      const slug = button.dataset.slug;
      const active = selected.has(slug);
      button.classList.toggle("is-active", active);
      button.setAttribute("aria-pressed", active ? "true" : "false");
      if (button.classList.contains("compare-icon")) {
        const label = active ? "حذف از مقایسه" : "افزودن به مقایسه";
        button.setAttribute("aria-label", label);
        button.setAttribute("data-tooltip", active ? "حذف از مقایسه" : "مقایسه کالا");
        button.removeAttribute("title");
        return;
      }
      if (button.classList.contains("btn-block")) {
        button.textContent = active ? "حذف از مقایسه" : "مقایسه با گوشی‌های دیگر";
      } else {
        button.textContent = active ? "در مقایسه" : "مقایسه";
      }
    });
  }

  function renderBar(items) {
    countEl.textContent = faDigits(items.length);
    goLink.href = compareUrl(items);
    goLink.classList.toggle("is-disabled", items.length < MIN_ITEMS);
    goLink.setAttribute("aria-disabled", items.length < MIN_ITEMS ? "true" : "false");

    itemsEl.replaceChildren();
    items.forEach((item) => {
      const chip = document.createElement("div");
      chip.className = "compare-bar-chip";

      const link = document.createElement("a");
      link.className = "compare-bar-thumb";
      link.href = item.url || "#";
      if (item.title) link.title = item.title;

      if (item.image) {
        const img = document.createElement("img");
        img.src = item.image;
        img.alt = "";
        link.appendChild(img);
      } else {
        const fallback = document.createElement("span");
        fallback.className = "compare-bar-fallback";
        link.appendChild(fallback);
      }

      const remove = document.createElement("button");
      remove.type = "button";
      remove.className = "compare-bar-remove";
      remove.setAttribute("data-compare-remove", item.slug);
      remove.setAttribute("aria-label", "حذف از مقایسه");
      remove.innerHTML =
        '<svg viewBox="0 0 12 12" aria-hidden="true"><path d="M2.5 2.5l7 7M9.5 2.5l-7 7" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"/></svg>';

      chip.appendChild(link);
      chip.appendChild(remove);
      itemsEl.appendChild(chip);
    });

    bar.hidden = items.length === 0;
    document.body.classList.toggle("has-compare-bar", items.length > 0);
    syncToggleButtons(items);
  }

  function addItem(payload) {
    const safe = sanitizeItem(payload);
    if (!safe) return readItems();
    const items = readItems();
    if (items.some((item) => item.slug === safe.slug)) {
      showToast("این گوشی از قبل در لیست مقایسه است.");
      return items;
    }
    if (items.length >= MAX_ITEMS) {
      showToast(`حداکثر ${faDigits(MAX_ITEMS)} گوشی می‌توانید مقایسه کنید.`);
      return items;
    }
    items.push(safe);
    writeItems(items);
    showToast("به لیست مقایسه اضافه شد.");
    return items;
  }

  function removeItem(slug) {
    const items = readItems().filter((item) => item.slug !== slug);
    writeItems(items);
    return items;
  }

  function clearItems() {
    writeItems([]);
    return [];
  }

  function payloadFromButton(button) {
    return sanitizeItem({
      slug: button.dataset.slug,
      title: button.dataset.title || "",
      price: button.dataset.price || "",
      image: button.dataset.image || "",
      url: button.dataset.url || "",
    });
  }

  function refreshComparePage(items) {
    if (!document.querySelector("[data-compare-table], .compare-empty")) return;
    const next = compareUrl(items);
    if (window.location.pathname.includes("/phones/compare")) {
      window.location.href = next;
    }
  }

  document.addEventListener("click", (event) => {
    const toggle = event.target.closest("[data-compare-toggle]");
    if (toggle) {
      event.preventDefault();
      const slug = toggle.dataset.slug;
      if (!slug) return;
      let items = readItems();
      if (items.some((item) => item.slug === slug)) {
        items = removeItem(slug);
        showToast("از لیست مقایسه حذف شد.");
      } else {
        const payload = payloadFromButton(toggle);
        if (!payload) return;
        items = addItem(payload);
      }
      renderBar(items);
      return;
    }

    const removeBtn = event.target.closest("[data-compare-remove]");
    if (removeBtn) {
      event.preventDefault();
      const items = removeItem(removeBtn.getAttribute("data-compare-remove"));
      renderBar(items);
      refreshComparePage(items);
      return;
    }

    const clearBtn = event.target.closest("[data-compare-clear]");
    if (clearBtn) {
      event.preventDefault();
      const items = clearItems();
      renderBar(items);
      refreshComparePage(items);
      showToast("لیست مقایسه پاک شد.");
      return;
    }
  });

  goLink.addEventListener("click", (event) => {
    const items = readItems();
    if (items.length < MIN_ITEMS) {
      event.preventDefault();
      showToast(`برای مقایسه حداقل ${faDigits(MIN_ITEMS)} گوشی انتخاب کنید.`);
    }
  });

  const diffToggle = document.querySelector("[data-compare-diff-only]");
  if (diffToggle) {
    const applyDiffFilter = () => {
      const onlyDiff = diffToggle.checked;
      document.querySelectorAll("[data-compare-row]").forEach((row) => {
        const different = row.getAttribute("data-different") === "1";
        row.hidden = onlyDiff && !different;
      });
    };
    diffToggle.addEventListener("change", applyDiffFilter);
    applyDiffFilter();
  }

  const pageCols = document.querySelectorAll(".compare-product-col[data-slug]");
  if (pageCols.length) {
    const pageSlugs = [...pageCols].map((col) => col.getAttribute("data-slug"));
    const stored = readItems();
    const kept = stored.filter((item) => pageSlugs.includes(item.slug));
    const bySlug = Object.fromEntries(kept.map((item) => [item.slug, item]));
    const synced = pageSlugs
      .map((slug) => bySlug[slug] || { slug, title: "", price: "", image: "", url: `/phones/${slug}/` })
      .map(sanitizeItem)
      .filter(Boolean);
    writeItems(synced);
    renderBar(synced);
  } else {
    renderBar(readItems());
  }
})();
