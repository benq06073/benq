(function () {
  const toggle = document.querySelector(".nav-toggle");
  const nav = document.querySelector(".site-nav");
  if (toggle && nav) {
    toggle.addEventListener("click", function () {
      const open = nav.classList.toggle("is-open");
      toggle.setAttribute("aria-expanded", open ? "true" : "false");
    });
  }

  const accountMenu = document.querySelector(".account-menu");
  const accountToggle = document.querySelector(".account-toggle");
  const catalogMenu = document.querySelector(".catalog-menu");
  const catalogToggle = document.querySelector(".catalog-toggle");

  function closeAccountMenu() {
    if (!accountMenu || !accountToggle) return;
    accountMenu.classList.remove("is-open");
    accountToggle.setAttribute("aria-expanded", "false");
  }
  function closeCatalogMenu() {
    if (!catalogMenu || !catalogToggle) return;
    catalogMenu.classList.remove("is-open");
    catalogToggle.setAttribute("aria-expanded", "false");
    catalogMenu.querySelectorAll(".catalog-branch.is-open").forEach(function (branch) {
      branch.classList.remove("is-open");
      const btn = branch.querySelector(".catalog-branch-toggle");
      if (btn) btn.setAttribute("aria-expanded", "false");
    });
  }

  if (accountMenu && accountToggle) {
    accountToggle.addEventListener("click", function () {
      closeCatalogMenu();
      const open = accountMenu.classList.toggle("is-open");
      accountToggle.setAttribute("aria-expanded", open ? "true" : "false");
    });
    accountMenu.querySelectorAll(".account-dropdown a").forEach(function (link) {
      link.addEventListener("click", closeAccountMenu);
    });
  }

  if (catalogMenu && catalogToggle) {
    function openCatalogMenu() {
      closeAccountMenu();
      catalogMenu.classList.add("is-open");
      catalogToggle.setAttribute("aria-expanded", "true");
    }
    catalogMenu.addEventListener("mouseenter", openCatalogMenu);
    catalogMenu.addEventListener("mouseleave", closeCatalogMenu);
    catalogToggle.addEventListener("click", function () {
      // Mobile / touch: tap still toggles when hover is unavailable.
      if (window.matchMedia("(hover: hover) and (pointer: fine)").matches) {
        openCatalogMenu();
        return;
      }
      closeAccountMenu();
      const open = catalogMenu.classList.toggle("is-open");
      catalogToggle.setAttribute("aria-expanded", open ? "true" : "false");
    });
    catalogMenu.querySelectorAll(".catalog-branch-toggle").forEach(function (btn) {
      btn.addEventListener("click", function (event) {
        event.preventDefault();
        event.stopPropagation();
        const branch = btn.closest(".catalog-branch");
        if (!branch) return;
        const open = !branch.classList.contains("is-open");
        catalogMenu.querySelectorAll(".catalog-branch.is-open").forEach(function (other) {
          if (other === branch) return;
          other.classList.remove("is-open");
          const otherBtn = other.querySelector(".catalog-branch-toggle");
          if (otherBtn) otherBtn.setAttribute("aria-expanded", "false");
        });
        branch.classList.toggle("is-open", open);
        btn.setAttribute("aria-expanded", open ? "true" : "false");
      });
    });
    // Brand / leaf links navigate; close the menu afterward.
    catalogMenu.querySelectorAll(".catalog-panel a").forEach(function (link) {
      link.addEventListener("click", closeCatalogMenu);
    });
  }

  document.addEventListener("click", function (event) {
    if (accountMenu && !accountMenu.contains(event.target)) closeAccountMenu();
    if (catalogMenu && !catalogMenu.contains(event.target)) closeCatalogMenu();
  });

  document.addEventListener("click", function (event) {
    var trigger = event.target.closest("[data-confirm]");
    if (!trigger) return;
    var message = trigger.getAttribute("data-confirm");
    if (message && !window.confirm(message)) {
      event.preventDefault();
    }
  });
  document.addEventListener("keydown", function (event) {
    if (event.key !== "Escape") return;
    if (accountMenu && accountMenu.classList.contains("is-open")) {
      closeAccountMenu();
      accountToggle.focus();
    }
    if (catalogMenu && catalogMenu.classList.contains("is-open")) {
      closeCatalogMenu();
      catalogToggle.focus();
    }
  });

  const roleInputs = document.querySelectorAll('input[name="role"]');
  const shopFields = document.querySelectorAll(".shop-only");
  function syncRole() {
    const selected = document.querySelector('input[name="role"]:checked');
    const isShop = selected && selected.value === "shop";
    shopFields.forEach(function (field) {
      field.classList.toggle("is-visible", Boolean(isShop));
    });
  }
  roleInputs.forEach(function (input) {
    input.addEventListener("change", syncRole);
  });
  syncRole();

  const imageInput = document.querySelector('input[name="images"]');
  const imageHint = document.querySelector("[data-image-hint]");
  if (imageInput && imageHint) {
    imageInput.addEventListener("change", function () {
      const count = imageInput.files ? imageInput.files.length : 0;
      imageHint.textContent = count ? count + " فایل انتخاب شد." : "حداکثر ۶ تصویر JPG، PNG یا WEBP.";
    });
  }

  // Eye toggle on every password field: show/hide the typed password.
  document.querySelectorAll('input[type="password"]').forEach(function (input) {
    const wrap = document.createElement("span");
    wrap.className = "pw-wrap";
    input.parentNode.insertBefore(wrap, input);
    wrap.appendChild(input);

    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = "pw-toggle";
    btn.setAttribute("aria-label", "نمایش رمز عبور");
    btn.setAttribute("aria-pressed", "false");
    btn.innerHTML =
      '<svg class="pw-eye" viewBox="0 0 24 24" aria-hidden="true"><path d="M2 12s3.5-7 10-7 10 7 10 7-3.5 7-10 7-10-7-10-7Z"/><circle cx="12" cy="12" r="3"/></svg>' +
      '<svg class="pw-eye-off" viewBox="0 0 24 24" aria-hidden="true"><path d="M3 3l18 18"/><path d="M10.6 5.1A9.8 9.8 0 0 1 12 5c6.5 0 10 7 10 7a17.6 17.6 0 0 1-2.9 3.9M6.6 6.9A16.9 16.9 0 0 0 2 12s3.5 7 10 7c1.5 0 2.9-.4 4.1-1"/><path d="M9.9 9.9a3 3 0 0 0 4.2 4.2"/></svg>';
    btn.addEventListener("click", function () {
      const show = input.type === "password";
      input.type = show ? "text" : "password";
      btn.classList.toggle("is-on", show);
      btn.setAttribute("aria-pressed", show ? "true" : "false");
      btn.setAttribute("aria-label", show ? "مخفی‌کردن رمز عبور" : "نمایش رمز عبور");
      input.focus();
    });
    wrap.appendChild(btn);
  });

  // Ask before destructive form submits (e.g. removing a cart item).
  // Without JavaScript the forms simply submit as before.
  const confirmDialog = document.querySelector("[data-confirm-dialog]");
  if (confirmDialog) {
    const itemEl = confirmDialog.querySelector("[data-confirm-item]");
    const okBtn = confirmDialog.querySelector("[data-confirm-ok]");
    const cancelBtn = confirmDialog.querySelector("[data-confirm-cancel]");
    let pendingForm = null;
    let lastTrigger = null;
    let closeTimer = null;
    const closeDelay = window.matchMedia("(prefers-reduced-motion: reduce)").matches ? 0 : 190;

    function openConfirm(form) {
      if (closeTimer) {
        window.clearTimeout(closeTimer);
        closeTimer = null;
      }
      confirmDialog.classList.remove("is-closing");
      pendingForm = form;
      lastTrigger = form.querySelector("button[type='submit']");
      if (itemEl) itemEl.textContent = form.getAttribute("data-item-title") || "";
      confirmDialog.hidden = false;
      document.body.classList.add("confirm-open");
      if (okBtn) okBtn.focus();
    }
    function closeConfirm() {
      if (confirmDialog.hidden || confirmDialog.classList.contains("is-closing")) return;
      confirmDialog.classList.add("is-closing");
      closeTimer = window.setTimeout(function () {
        closeTimer = null;
        confirmDialog.hidden = true;
        confirmDialog.classList.remove("is-closing");
        document.body.classList.remove("confirm-open");
        pendingForm = null;
        if (lastTrigger) lastTrigger.focus();
      }, closeDelay);
    }

    document.querySelectorAll("form[data-confirm-remove]").forEach(function (form) {
      form.addEventListener("submit", function (event) {
        event.preventDefault();
        openConfirm(form);
      });
    });
    if (okBtn) {
      okBtn.addEventListener("click", function () {
        const form = pendingForm;
        closeConfirm();
        if (form) {
          // Let the closing animation play, then actually submit.
          window.setTimeout(function () { form.submit(); }, closeDelay);
        }
      });
    }
    if (cancelBtn) cancelBtn.addEventListener("click", closeConfirm);
    confirmDialog.addEventListener("click", function (event) {
      if (event.target === confirmDialog) closeConfirm();
    });
    document.addEventListener("keydown", function (event) {
      if (event.key === "Escape" && !confirmDialog.hidden) closeConfirm();
    });
  }

  document.querySelectorAll("[data-slider]").forEach(function (slider) {
    const slides = Array.from(slider.querySelectorAll(".slider-slide"));
    const thumbs = Array.from(slider.querySelectorAll("[data-slider-goto]"));
    if (!slides.length) return;
    let index = 0;

    function show(next) {
      index = (next + slides.length) % slides.length;
      slides.forEach(function (slide, i) {
        slide.classList.toggle("is-active", i === index);
      });
      thumbs.forEach(function (thumb, i) {
        thumb.classList.toggle("is-active", i === index);
      });
    }

    const prev = slider.querySelector("[data-slider-prev]");
    const next = slider.querySelector("[data-slider-next]");
    if (prev) prev.addEventListener("click", function () { show(index - 1); });
    if (next) next.addEventListener("click", function () { show(index + 1); });
    thumbs.forEach(function (thumb) {
      thumb.addEventListener("click", function () {
        show(Number(thumb.getAttribute("data-slider-goto")) || 0);
      });
    });

    slider.addEventListener("keydown", function (event) {
      if (event.key === "ArrowLeft") show(index + 1);
      if (event.key === "ArrowRight") show(index - 1);
    });

    slider._showSlide = show;
    slider._getIndex = function () { return index; };
  });

  /* Product image lightbox */
  (function () {
    const dialog = document.querySelector("[data-lightbox-dialog]");
    if (!dialog) return;
    const slides = Array.from(dialog.querySelectorAll(".lightbox-slide"));
    if (!slides.length) return;
    const counter = dialog.querySelector("[data-lightbox-counter]");
    const DIGITS = "۰۱۲۳۴۵۶۷۸۹";
    let index = 0;

    function faDigits(value) {
      return String(value).replace(/\d/g, function (d) { return DIGITS[d]; });
    }

    function syncCounter() {
      if (!counter) return;
      if (slides.length < 2) {
        counter.hidden = true;
        return;
      }
      counter.hidden = false;
      counter.textContent = faDigits(index + 1) + " از " + faDigits(slides.length);
    }

    function show(next) {
      index = (next + slides.length) % slides.length;
      slides.forEach(function (slide, i) {
        slide.classList.toggle("is-active", i === index);
      });
      syncCounter();
      const pageSlider = document.querySelector("[data-slider]");
      if (pageSlider && typeof pageSlider._showSlide === "function") {
        pageSlider._showSlide(index);
      }
    }

    function openAt(start) {
      show(Number(start) || 0);
      if (typeof dialog.showModal === "function") dialog.showModal();
      else dialog.setAttribute("open", "");
      document.body.classList.add("lightbox-open");
    }

    function close() {
      if (typeof dialog.close === "function") dialog.close();
      else dialog.removeAttribute("open");
      document.body.classList.remove("lightbox-open");
    }

    document.querySelectorAll("[data-lightbox-open]").forEach(function (btn) {
      btn.addEventListener("click", function () {
        openAt(btn.getAttribute("data-lightbox-open"));
      });
    });

    const prev = dialog.querySelector("[data-lightbox-prev]");
    const next = dialog.querySelector("[data-lightbox-next]");
    if (prev) prev.addEventListener("click", function () { show(index - 1); });
    if (next) next.addEventListener("click", function () { show(index + 1); });
    dialog.querySelectorAll("[data-lightbox-close]").forEach(function (btn) {
      btn.addEventListener("click", close);
    });
    dialog.addEventListener("click", function (event) {
      if (event.target === dialog) close();
    });
    dialog.addEventListener("keydown", function (event) {
      if (event.key === "ArrowLeft") show(index + 1);
      if (event.key === "ArrowRight") show(index - 1);
      if (event.key === "Escape") close();
    });
    dialog.addEventListener("close", function () {
      document.body.classList.remove("lightbox-open");
    });
  })();
})();
