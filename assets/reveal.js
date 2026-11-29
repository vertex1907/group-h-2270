// Match the printed y-axis intervals to the horizontal year spacing at the
// actual rendered size. Preserve Plotly’s native axis, hover and round ticks.
function spaceAxisLabels(chart) {
  const years = chart.querySelectorAll(".xtick text");
  const levels = Array.from(chart.querySelectorAll(".ytick text"));
  if (years.length < 2 || levels.length < 2) return;

  const yearGap = Math.abs(years[1].getBoundingClientRect().x - years[0].getBoundingClientRect().x);
  const levelGap = Math.abs(levels[1].getBoundingClientRect().y - levels[0].getBoundingClientRect().y);
  if (!yearGap || !levelGap) return;

  const stride = Math.max(1, Math.min(Math.floor(levels.length / 2), Math.round(yearGap / levelGap)));
  const valueOf = label => Number(label.textContent.replace(/[$,%]/g, "").replace("−", "-"));
  const step = Math.abs(valueOf(levels[1]) - valueOf(levels[0]));
  if (!step) return;
  for (const label of levels) {
    const units = Math.round(valueOf(label) / step);
    label.style.visibility = units % stride === 0 ? "visible" : "hidden";
  }
}

export default function ({ parentElement, data }) {
  const table = parentElement.querySelector(".comparison-panel");
  table.innerHTML = data;
  const section = parentElement.closest(".st-key-performance");
  if (!section) return;
  const controls = section.ownerDocument.querySelector(".st-key-controls");
  function colorSlider(thumb) {
    const low = Number(thumb.getAttribute("aria-valuemin"));
    const high = Number(thumb.getAttribute("aria-valuemax"));
    const value = Number(thumb.getAttribute("aria-valuenow"));
    if (high > low) thumb.closest('[data-baseweb="slider"]')
      ?.style.setProperty("--active-stop", ((value - low) * 100 / (high - low)) + "%");
  }
  function syncSliders() {
    controls?.querySelectorAll('[role="slider"]').forEach(colorSlider);
  }
  const sliderChanges = new MutationObserver(syncSliders);
  if (controls) sliderChanges.observe(controls, {subtree:true, childList:true,
    attributes:true, attributeFilter:["aria-valuenow","aria-valuemin","aria-valuemax"]});
  syncSliders();
  const reduced = matchMedia("(prefers-reduced-motion: reduce)");
  let chart;
  let frame;

  const entrance = new IntersectionObserver(entries => {
    for (const entry of entries) {
      const panel = entry.target;
      if (entry.intersectionRatio >= 0.12) {
        panel.dataset.reveal = "drawing";
        if (panel === table) {
          section.dataset.table = "seen";
          entrance.unobserve(table);
        }
      } else if (!entry.isIntersecting) {
        // Re-arm the performance graph after a full exit in either direction.
        panel.dataset.reveal = "waiting";
      }
    }
  }, {threshold: [0, 0.12]});

  function watchEntrance(panel) {
    if (reduced.matches) return;
    panel.dataset.reveal = "waiting";
    entrance.observe(panel);
  }

  function syncChart() {
    frame = 0;
    const next = section.querySelector('[data-testid="stPlotlyChart"]');
    if (chart !== next) {
      if (chart) {
        entrance.unobserve(chart);
        size.unobserve(chart);
      }
      chart = next;
      if (chart) {
        watchEntrance(chart);
        size.observe(chart);
      }
    }
    if (chart) spaceAxisLabels(chart);
  }
  function schedule() {
    if (!frame) frame = requestAnimationFrame(syncChart);
  }

  const size = new ResizeObserver(schedule);
  const mounts = new MutationObserver(records => {
    if (records.some(record => !record.target.closest?.(".hoverlayer"))) schedule();
  });
  mounts.observe(section, {childList: true, subtree: true});
  if (section.dataset.table !== "seen") watchEntrance(table);
  syncChart();
  return () => {
    cancelAnimationFrame(frame);
    mounts.disconnect();
    sliderChanges.disconnect();
    size.disconnect();
    entrance.disconnect();
    if (chart) delete chart.dataset.reveal;
    delete table.dataset.reveal;
  };
}
