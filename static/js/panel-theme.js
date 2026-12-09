(function () {
  try {
    var theme = localStorage.getItem("benq-panel-theme");
    if (theme === "dark" || theme === "light") {
      document.documentElement.setAttribute("data-theme", theme);
    }
  } catch (_err) {
    /* ignore storage errors */
  }
})();
