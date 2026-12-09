(function () {
  function setupRail(rail) {
    const track = rail.querySelector("[data-rail-track]");
    const prev = rail.querySelector("[data-rail-prev]");
    const next = rail.querySelector("[data-rail-next]");
    if (!track || !prev || !next) return;

    function maxScroll() {
      return Math.max(0, track.scrollWidth - track.clientWidth);
    }

    function progress() {
      const max = maxScroll();
      if (max <= 0) return { max: 0, pos: 0 };
      const raw = track.scrollLeft;
      // Chromium RTL uses 0 at start and negative values toward the end.
      const pos = raw <= 0 ? Math.abs(raw) : raw;
      return { max: max, pos: Math.min(max, pos) };
    }

    function syncNav() {
      const state = progress();
      const overflow = state.max > 4;
      // At start: show «next» (more items). At end: show «prev».
      next.hidden = !overflow || state.pos >= state.max - 2;
      prev.hidden = !overflow || state.pos <= 2;
    }

    function step() {
      const item = track.querySelector(".product-rail-item");
      return item ? Math.max(160, item.getBoundingClientRect().width * 2.1) : Math.max(220, track.clientWidth * 0.65);
    }

    function scrollMore(towardEnd) {
      const amount = step();
      const rtl = getComputedStyle(track).direction === "rtl";
      let delta;
      if (rtl) {
        // Toward end in Chromium RTL = more negative scrollLeft.
        delta = towardEnd ? -amount : amount;
        if (track.scrollLeft > 0) {
          // Firefox-style RTL: positive scrollLeft toward end.
          delta = towardEnd ? amount : -amount;
        }
      } else {
        delta = towardEnd ? amount : -amount;
      }
      track.scrollBy({ left: delta, behavior: "smooth" });
    }

    next.addEventListener("click", function () {
      scrollMore(true);
    });
    prev.addEventListener("click", function () {
      scrollMore(false);
    });
    track.addEventListener("scroll", syncNav, { passive: true });
    window.addEventListener("resize", syncNav);
    if ("ResizeObserver" in window) {
      new ResizeObserver(syncNav).observe(track);
    }
    syncNav();
  }

  document.querySelectorAll("[data-product-rail]").forEach(setupRail);
})();
