/* BENQ management panel: sidebar behaviour and dashboard charts. No dependencies. */
(function () {
  "use strict";

  var shell = document.getElementById("panel-shell");
  if (!shell) return;

  var toggle = document.getElementById("panel-nav-toggle");
  var scrim = document.getElementById("panel-scrim");
  var mobileQuery = window.matchMedia("(max-width: 980px)");
  var STORAGE_KEY = "benq-panel-collapsed";

  function isMobile() {
    return mobileQuery.matches;
  }

  function syncToggle() {
    if (!toggle) return;
    var expanded = isMobile()
      ? shell.getAttribute("data-nav-open") === "true"
      : shell.getAttribute("data-collapsed") !== "true";
    toggle.setAttribute("aria-expanded", expanded ? "true" : "false");
  }

  function closeDrawer() {
    shell.removeAttribute("data-nav-open");
    if (scrim) scrim.hidden = true;
    document.body.classList.remove("pn-nav-locked");
    syncToggle();
  }

  function openDrawer() {
    shell.setAttribute("data-nav-open", "true");
    if (scrim) scrim.hidden = false;
    document.body.classList.add("pn-nav-locked");
    syncToggle();
  }

  // Restore the desktop collapsed state (never applied to the mobile drawer).
  try {
    if (!isMobile() && window.localStorage.getItem(STORAGE_KEY) === "1") {
      shell.setAttribute("data-collapsed", "true");
    }
  } catch (error) {
    /* localStorage may be unavailable (private mode); the sidebar just stays open. */
  }
  syncToggle();

  if (toggle) {
    toggle.addEventListener("click", function () {
      if (isMobile()) {
        if (shell.getAttribute("data-nav-open") === "true") closeDrawer();
        else openDrawer();
        return;
      }
      var collapsed = shell.getAttribute("data-collapsed") === "true";
      if (collapsed) shell.removeAttribute("data-collapsed");
      else shell.setAttribute("data-collapsed", "true");
      try {
        window.localStorage.setItem(STORAGE_KEY, collapsed ? "0" : "1");
      } catch (error) {
        /* ignore */
      }
      syncToggle();
    });
  }

  if (scrim) scrim.addEventListener("click", closeDrawer);

  document.addEventListener("keydown", function (event) {
    if (event.key === "Escape") closeDrawer();
  });

  shell.querySelectorAll(".panel-nav a").forEach(function (link) {
    link.addEventListener("click", function () {
      if (isMobile()) closeDrawer();
    });
  });

  function onViewportChange() {
    closeDrawer();
    syncToggle();
  }
  if (mobileQuery.addEventListener) mobileQuery.addEventListener("change", onViewportChange);
  else if (mobileQuery.addListener) mobileQuery.addListener(onViewportChange);

  /* Theme toggle: light (cream + dark teal) / dark (navy + neon). Saved per browser. */
  var themeToggle = document.getElementById("panel-theme-toggle");
  var THEME_KEY = "benq-panel-theme";
  function syncThemeToggle() {
    if (!themeToggle) return;
    var dark = document.documentElement.getAttribute("data-theme") === "dark";
    themeToggle.setAttribute("aria-pressed", dark ? "true" : "false");
  }
  syncThemeToggle();
  if (themeToggle) {
    themeToggle.addEventListener("click", function () {
      var next = document.documentElement.getAttribute("data-theme") === "dark" ? "light" : "dark";
      document.documentElement.setAttribute("data-theme", next);
      try {
        window.localStorage.setItem(THEME_KEY, next);
      } catch (error) {
        /* ignore */
      }
      syncThemeToggle();
    });
  }

  /* Dashboard charts: daily/monthly tabs plus a readable value line for every bar. */
  var tabs = shell.querySelectorAll("[data-chart-tab]");
  var panels = shell.querySelectorAll("[data-chart-panel]");
  tabs.forEach(function (tab) {
    tab.addEventListener("click", function () {
      var target = tab.getAttribute("data-chart-tab");
      tabs.forEach(function (other) {
        var active = other === tab;
        other.classList.toggle("is-active", active);
        other.setAttribute("aria-selected", active ? "true" : "false");
      });
      panels.forEach(function (panel) {
        panel.hidden = panel.getAttribute("data-chart-panel") !== target;
      });
    });
  });

  panels.forEach(function (panel) {
    var info = panel.querySelector("[data-chart-info]");
    var bars = panel.querySelectorAll("[data-chart-bar]");
    if (!info || !bars.length) return;
    var defaultText = info.textContent;
    function show(bar) {
      bars.forEach(function (other) {
        other.classList.toggle("is-selected", other === bar);
      });
      info.textContent =
        bar.getAttribute("data-label") + ": " + bar.getAttribute("data-value") + " · " + bar.getAttribute("data-orders");
    }
    bars.forEach(function (bar) {
      bar.addEventListener("mouseenter", function () { show(bar); });
      bar.addEventListener("focus", function () { show(bar); });
      bar.addEventListener("click", function () { show(bar); });
    });
    panel.addEventListener("mouseleave", function () {
      bars.forEach(function (bar) { bar.classList.remove("is-selected"); });
      info.textContent = defaultText;
    });
  });

  /* Hero sparkline in the green KPI card: hovering a month bar shows its value. */
  var spark = shell.querySelector(".pn-spark");
  var sparkInfo = shell.querySelector("[data-spark-info]");
  if (spark && sparkInfo) {
    var sparkBars = spark.querySelectorAll("[data-spark-bar]");
    var sparkDefault = sparkInfo.textContent;
    function showSpark(bar) {
      sparkBars.forEach(function (other) {
        other.classList.toggle("is-selected", other === bar);
      });
      sparkInfo.textContent =
        bar.getAttribute("data-label") + ": " + bar.getAttribute("data-value") + " · " + bar.getAttribute("data-orders");
    }
    sparkBars.forEach(function (bar) {
      bar.addEventListener("mouseenter", function () { showSpark(bar); });
      bar.addEventListener("focus", function () { showSpark(bar); });
      bar.addEventListener("click", function () { showSpark(bar); });
    });
    spark.addEventListener("mouseleave", function () {
      sparkBars.forEach(function (bar) { bar.classList.remove("is-selected"); });
      sparkInfo.textContent = sparkDefault;
    });
  }

  /* Count-up numbers (small KPI figures + "needs attention" counts): from zero
     to the real value once visible. The real number is already in the HTML, so
     no-JS/reduced-motion users see it as-is. */
  var counterGroups = [
    shell.querySelectorAll("[data-countup]"),
    shell.querySelectorAll(".pn-attention strong"),
    shell.querySelectorAll("[data-countup-tail]")
  ];
  var reduceMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  if ((counterGroups[0].length || counterGroups[1].length || counterGroups[2].length) && !reduceMotion && "IntersectionObserver" in window) {
    var FA_DIGITS = "۰۱۲۳۴۵۶۷۸۹";
    function parseCount(text) {
      var en = String(text).replace(/[۰-۹]/g, function (d) { return FA_DIGITS.indexOf(d); })
                           .replace(/[٠-٩]/g, function (d) { return "٠١٢٣٤٥٦٧٨٩".indexOf(d); })
                           .replace(/[^0-9]/g, "");
      var n = parseInt(en, 10);
      return isNaN(n) ? null : n;
    }
    function formatCount(n) {
      var grouped = String(n).replace(/\B(?=(\d{3})+(?!\d))/g, ",");
      return grouped.replace(/\d/g, function (d) { return FA_DIGITS[d]; });
    }
    function countUp(el, delay) {
      var target = parseCount(el.textContent);
      if (!target) return;
      /* Big amounts: only the last 3 digits roll; the leading digits stay fixed. */
      var from = el.hasAttribute("data-countup-tail") && target >= 1000
        ? target - (target % 1000)
        : 0;
      window.setTimeout(function () {
        var duration = 900;
        var start = null;
        el.textContent = formatCount(from);
        function step(now) {
          if (!start) start = now;
          var t = Math.min((now - start) / duration, 1);
          var eased = 1 - Math.pow(1 - t, 3);
          el.textContent = formatCount(Math.round(from + (target - from) * eased));
          if (t < 1) window.requestAnimationFrame(step);
        }
        window.requestAnimationFrame(step);
      }, delay);
    }
    var counterObserver = new IntersectionObserver(function (entries) {
      entries.forEach(function (entry) {
        if (entry.isIntersecting) {
          countUp(entry.target, Number(entry.target.getAttribute("data-count-delay") || 0));
          counterObserver.unobserve(entry.target);
        }
      });
    }, { threshold: 0.4 });
    counterGroups.forEach(function (group) {
      group.forEach(function (el, i) {
        el.setAttribute("data-count-delay", String(Math.min(i * 120, 600)));
        counterObserver.observe(el);
      });
    });

    /* Stat-row bars (order pipeline / inventory): grow from 0 to the real
       width once visible, in step with their counting numbers. */
    var barTracks = shell.querySelectorAll(".pn-stat-track");
    function growBar(track, delay) {
      var fill = track.querySelector("span");
      if (!fill) return;
      var target = parseFloat(window.getComputedStyle(fill).getPropertyValue("--w")) || 0;
      fill.style.width = "0%";
      if (!target) return;
      window.setTimeout(function () {
        var duration = 900;
        var start = null;
        function step(now) {
          if (!start) start = now;
          var t = Math.min((now - start) / duration, 1);
          var eased = 1 - Math.pow(1 - t, 3);
          fill.style.width = (target * eased).toFixed(1) + "%";
          if (t < 1) window.requestAnimationFrame(step);
        }
        window.requestAnimationFrame(step);
      }, delay);
    }
    var barObserver = new IntersectionObserver(function (entries) {
      entries.forEach(function (entry) {
        if (entry.isIntersecting) {
          growBar(entry.target, Number(entry.target.getAttribute("data-bar-delay") || 0));
          barObserver.unobserve(entry.target);
        }
      });
    }, { threshold: 0.4 });
    barTracks.forEach(function (track, i) {
      track.setAttribute("data-bar-delay", String(Math.min((i % 8) * 120, 600)));
      barObserver.observe(track);
    });
  }

  /* CSP-safe confirm dialogs (no inline onclick). */
  document.addEventListener("click", function (event) {
    var trigger = event.target.closest("[data-confirm]");
    if (!trigger) return;
    var message = trigger.getAttribute("data-confirm");
    if (message && !window.confirm(message)) {
      event.preventDefault();
    }
  });
})();
