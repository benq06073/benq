/* BENQ product share dialog — copy link with site-styled modal. */
(function () {
  const openBtn = document.querySelector("[data-share-open]");
  const dialog = document.querySelector("[data-share-dialog]");
  if (!openBtn || !dialog) return;

  const copyBtn = dialog.querySelector("[data-share-copy]");
  const copyLabel = dialog.querySelector("[data-share-copy-label]");
  const closeButtons = dialog.querySelectorAll("[data-share-close]");
  const toastEl = document.querySelector("[data-compare-toast]");
  let toastTimer = null;
  let resetTimer = null;

  function shareUrl() {
    return openBtn.getAttribute("data-share-url") || window.location.href;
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

  function openDialog() {
    if (typeof dialog.showModal === "function") dialog.showModal();
    else dialog.setAttribute("open", "");
    resetCopyLabel();
  }

  function closeDialog() {
    if (typeof dialog.close === "function") dialog.close();
    else dialog.removeAttribute("open");
    resetCopyLabel();
  }

  function resetCopyLabel() {
    clearTimeout(resetTimer);
    if (copyLabel) copyLabel.textContent = "کپی کردن لینک";
    copyBtn.classList.remove("is-copied");
  }

  async function copyLink(url) {
    if (navigator.clipboard && window.isSecureContext) {
      await navigator.clipboard.writeText(url);
      return;
    }
    const input = document.createElement("input");
    input.value = url;
    input.setAttribute("readonly", "");
    input.style.position = "fixed";
    input.style.opacity = "0";
    document.body.appendChild(input);
    input.select();
    document.execCommand("copy");
    document.body.removeChild(input);
  }

  openBtn.addEventListener("click", openDialog);
  closeButtons.forEach((btn) => btn.addEventListener("click", closeDialog));
  dialog.addEventListener("click", (event) => {
    if (event.target === dialog) closeDialog();
  });

  copyBtn.addEventListener("click", async () => {
    try {
      await copyLink(shareUrl());
      if (copyLabel) copyLabel.textContent = "لینک کپی شد";
      copyBtn.classList.add("is-copied");
      showToast("لینک کالا کپی شد.");
      clearTimeout(resetTimer);
      resetTimer = setTimeout(resetCopyLabel, 2200);
    } catch (_err) {
      showToast("کپی لینک ممکن نشد.");
    }
  });
})();
