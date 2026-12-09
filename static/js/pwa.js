(function () {
  "use strict";

  var DISMISS_KEY = "benq_pwa_install_dismissed";
  var DISMISS_DAYS = 14;
  var deferredPrompt = null;

  function qs(sel, root) {
    return (root || document).querySelector(sel);
  }

  function qsa(sel, root) {
    return Array.prototype.slice.call((root || document).querySelectorAll(sel));
  }

  function isStandalone() {
    return (
      window.matchMedia("(display-mode: standalone)").matches ||
      window.matchMedia("(display-mode: fullscreen)").matches ||
      window.navigator.standalone === true
    );
  }

  function isIos() {
    var ua = window.navigator.userAgent || "";
    if (/iphone|ipod|ipad/i.test(ua)) return true;
    return window.navigator.platform === "MacIntel" && window.navigator.maxTouchPoints > 1;
  }

  function isAndroid() {
    return /android/i.test(window.navigator.userAgent || "");
  }

  function dismissedRecently() {
    try {
      var raw = window.localStorage.getItem(DISMISS_KEY);
      if (!raw) return false;
      var ts = parseInt(raw, 10);
      if (!ts) return false;
      return Date.now() - ts < DISMISS_DAYS * 24 * 60 * 60 * 1000;
    } catch (_err) {
      return false;
    }
  }

  function setDismissed() {
    try {
      window.localStorage.setItem(DISMISS_KEY, String(Date.now()));
    } catch (_err) {
      /* ignore quota / private mode */
    }
  }

  function setInstallUiVisible(visible) {
    qsa("[data-pwa-install]").forEach(function (el) {
      if (visible) el.removeAttribute("hidden");
      else el.setAttribute("hidden", "");
    });
  }

  function openDialog(dialog) {
    if (!dialog) return;
    if (typeof dialog.showModal === "function") dialog.showModal();
    else dialog.setAttribute("open", "");
  }

  function closeDialog(dialog) {
    if (!dialog) return;
    if (typeof dialog.close === "function") dialog.close();
    else dialog.removeAttribute("open");
  }

  function syncPlatformHints() {
    var iosBlock = qs("[data-pwa-ios-steps]");
    var androidBlock = qs("[data-pwa-android-steps]");
    var desktopBlock = qs("[data-pwa-desktop-steps]");
    if (iosBlock) iosBlock.hidden = !isIos();
    if (androidBlock) androidBlock.hidden = !(isAndroid() || (!isIos() && deferredPrompt));
    if (desktopBlock) desktopBlock.hidden = isIos() || isAndroid() || !!deferredPrompt;
  }

  async function triggerNativeInstall() {
    if (!deferredPrompt) return false;
    deferredPrompt.prompt();
    try {
      await deferredPrompt.userChoice;
    } catch (_err) {
      /* user dismissed / browser aborted */
    }
    deferredPrompt = null;
    setInstallUiVisible(false);
    return true;
  }

  function pulseInstallControl(el) {
    if (!el) return;
    el.classList.add("is-pressing");
    el.classList.add("is-busy");
    window.setTimeout(function () {
      el.classList.remove("is-pressing");
    }, 160);
    window.setTimeout(function () {
      el.classList.remove("is-busy");
    }, 520);
  }

  function onInstallClick(event) {
    event.preventDefault();
    pulseInstallControl(event.currentTarget);
    if (isStandalone()) {
      setInstallUiVisible(false);
      return;
    }
    if (deferredPrompt) {
      triggerNativeInstall();
      return;
    }
    var dialog = qs("[data-pwa-install-dialog]");
    syncPlatformHints();
    openDialog(dialog);
  }

  function wireDialog() {
    var dialog = qs("[data-pwa-install-dialog]");
    if (!dialog) return;
    qsa("[data-pwa-install-close]", dialog).forEach(function (btn) {
      btn.addEventListener("click", function () {
        setDismissed();
        closeDialog(dialog);
      });
    });
    dialog.addEventListener("cancel", function () {
      setDismissed();
    });
    var nativeBtn = qs("[data-pwa-native-install]", dialog);
    if (nativeBtn) {
      nativeBtn.addEventListener("click", function (event) {
        pulseInstallControl(event.currentTarget);
        triggerNativeInstall().then(function (ok) {
          if (ok) closeDialog(dialog);
        });
      });
    }
  }

  function wireConnectivity() {
    var toast = qs("[data-pwa-offline-toast]");
    if (!toast) return;
    var timer = null;
    function show(message, isOnline) {
      toast.textContent = message;
      toast.hidden = false;
      toast.classList.toggle("is-online", !!isOnline);
      clearTimeout(timer);
      timer = setTimeout(function () {
        toast.hidden = true;
      }, 3200);
    }
    window.addEventListener("offline", function () {
      show("اتصال اینترنت قطع شد. برخی بخش‌ها ممکن است در دسترس نباشند.", false);
    });
    window.addEventListener("online", function () {
      show("اتصال برقرار شد.", true);
    });
  }

  var pendingUpdateWorker = null;
  var updateReloadArmed = false;

  function isSensitiveCheckoutPath() {
    var path = window.location.pathname || "";
    if (path.indexOf("/orders/cart") === 0) return true;
    if (path.indexOf("/orders/checkout") === 0) return true;
    if (path.indexOf("/orders/payment") === 0) return true;
    if (/^\/orders\/[^/]+\/pay\/?$/.test(path)) return true;
    return false;
  }

  function hideUpdateToast() {
    var toast = qs("[data-pwa-update-toast]");
    if (toast) toast.setAttribute("hidden", "");
  }

  function showUpdateToast(options) {
    var toast = qs("[data-pwa-update-toast]");
    if (!toast) return;
    var title = qs("[data-pwa-update-title]", toast);
    var detail = qs("[data-pwa-update-detail]", toast);
    var applyBtn = qs("[data-pwa-update-apply]", toast);
    var sensitive = !!(options && options.sensitive);
    if (title) {
      title.textContent = sensitive
        ? "نسخه جدید آماده است"
        : "نسخه جدید BENQ آماده است";
    }
    if (detail) {
      detail.textContent = sensitive
        ? "خرید یا پرداخت را تمام کنید؛ سپس می‌توانید فروشگاه را به‌روز کنید."
        : "برای دریافت بهبودها، فروشگاه را به‌روز کنید.";
    }
    if (applyBtn) {
      applyBtn.disabled = !!sensitive;
      applyBtn.hidden = !!sensitive;
      applyBtn.textContent = "به‌روزرسانی";
    }
    toast.classList.toggle("is-deferred", !!sensitive);
    toast.removeAttribute("hidden");
  }

  function applyWaitingUpdate(reg) {
    var worker = pendingUpdateWorker || (reg && reg.waiting);
    if (!worker) return;
    if (isSensitiveCheckoutPath()) {
      showUpdateToast({ sensitive: true });
      return;
    }
    updateReloadArmed = true;
    worker.postMessage({ type: "SKIP_WAITING" });
  }

  function wireUpdateToast(reg) {
    var toast = qs("[data-pwa-update-toast]");
    if (!toast) return;
    var applyBtn = qs("[data-pwa-update-apply]", toast);
    var laterBtn = qs("[data-pwa-update-later]", toast);
    if (applyBtn) {
      applyBtn.addEventListener("click", function () {
        applyWaitingUpdate(reg);
      });
    }
    if (laterBtn) {
      laterBtn.addEventListener("click", function () {
        hideUpdateToast();
      });
    }
  }

  function onUpdateInstalled(reg, worker) {
    if (!navigator.serviceWorker.controller) return;
    pendingUpdateWorker = worker || reg.waiting;
    showUpdateToast({ sensitive: isSensitiveCheckoutPath() });
  }

  function registerServiceWorker() {
    if (!("serviceWorker" in navigator)) return;
    var swUrl = document.body.getAttribute("data-pwa-sw") || "/sw.js";
    var enable = document.body.getAttribute("data-pwa-enabled") === "1";
    if (!enable) return;

    navigator.serviceWorker.addEventListener("controllerchange", function () {
      if (!updateReloadArmed) return;
      if (isSensitiveCheckoutPath()) return;
      window.location.reload();
    });

    navigator.serviceWorker
      .register(swUrl, { scope: "/" })
      .then(function (reg) {
        if (!reg) return;
        wireUpdateToast(reg);
        if (reg.waiting && navigator.serviceWorker.controller) {
          onUpdateInstalled(reg, reg.waiting);
        }
        reg.addEventListener("updatefound", function () {
          var worker = reg.installing;
          if (!worker) return;
          worker.addEventListener("statechange", function () {
            if (worker.state === "installed" && navigator.serviceWorker.controller) {
              onUpdateInstalled(reg, worker);
            }
          });
        });
        // Light check: on focus / every 5 minutes while tab is visible.
        var checkUpdate = function () {
          if (document.visibilityState === "hidden") return;
          reg.update().catch(function () {});
        };
        checkUpdate();
        window.setInterval(checkUpdate, 5 * 60 * 1000);
        document.addEventListener("visibilitychange", function () {
          if (document.visibilityState === "visible") checkUpdate();
        });
      })
      .catch(function () {
        /* Registration can fail on insecure origins outside localhost. */
      });
  }

  function initInstall() {
    if (isStandalone()) {
      document.documentElement.classList.add("is-pwa-standalone");
      setInstallUiVisible(false);
      return;
    }

    window.addEventListener("beforeinstallprompt", function (event) {
      event.preventDefault();
      deferredPrompt = event;
      setInstallUiVisible(true);
      syncPlatformHints();
      var nativeBtn = qs("[data-pwa-native-install]");
      if (nativeBtn) nativeBtn.hidden = false;
      var banner = qs("[data-pwa-install-banner]");
      if (banner && !dismissedRecently()) banner.removeAttribute("hidden");
    });

    window.addEventListener("appinstalled", function () {
      deferredPrompt = null;
      setInstallUiVisible(false);
      setDismissed();
    });

    qsa("[data-pwa-install-trigger]").forEach(function (btn) {
      btn.addEventListener("click", onInstallClick);
    });

    wireDialog();

    // Soft banner: only when installable or iOS, and not recently dismissed.
    var banner = qs("[data-pwa-install-banner]");
    if (banner) {
      if (dismissedRecently()) {
        banner.setAttribute("hidden", "");
      } else if (isIos()) {
        banner.removeAttribute("hidden");
      }
      var dismiss = qs("[data-pwa-banner-dismiss]", banner);
      if (dismiss) {
        dismiss.addEventListener("click", function () {
          setDismissed();
          banner.setAttribute("hidden", "");
        });
      }
    }

    // Footer/header install controls stay available on iOS even without BIP.
    if (isIos()) setInstallUiVisible(true);
  }

  document.documentElement.classList.toggle("is-pwa-standalone", isStandalone());
  initInstall();
  wireConnectivity();
  registerServiceWorker();
})();
