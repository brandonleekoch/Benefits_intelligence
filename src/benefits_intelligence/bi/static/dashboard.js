"use strict";

const themeSelect = document.querySelector("#theme");
const preference = window.matchMedia("(prefers-color-scheme: dark)");
function setTheme() {
  document.documentElement.dataset.theme = themeSelect.value === "system"
    ? (preference.matches ? "dark" : "light") : themeSelect.value;
  window.dispatchEvent(new Event("dashboard-theme"));
}
themeSelect.value = localStorage.getItem("benefits-theme") || "system";
themeSelect.addEventListener("change", () => {
  localStorage.setItem("benefits-theme", themeSelect.value);
  setTheme();
});
preference.addEventListener("change", setTheme);
setTheme();
const nav = document.querySelector("nav");
const activePage = nav.querySelector("[aria-current=page]");
nav.scrollLeft = activePage.offsetLeft - nav.offsetLeft - (nav.clientWidth - activePage.offsetWidth) / 2;

const filters = document.querySelector("#filters");
filters.querySelector("#run").addEventListener("change", event => {
  const url = new URL(location.href);
  url.search = "";
  url.searchParams.set("run", event.target.value);
  location.assign(url);
});
for (const key of ["flow", "rule"]) {
  filters.querySelector("#" + key)?.addEventListener("change", () => {
    const carrier = filters.querySelector("#carrier");
    if (carrier) carrier.value = "";
    filters.requestSubmit();
  });
}

for (const block of document.querySelectorAll(".data-panel")) {
  const rows = Array.from(block.querySelectorAll("tbody tr"));
  if (rows.length <= 10) continue;
  const control = block.querySelector(".pagination");
  const prev = control.querySelector("[data-prev]");
  const next = control.querySelector("[data-next]");
  let page = 0;
  function render() {
    rows.forEach((row, i) => { row.hidden = Math.floor(i / 10) !== page; });
    prev.disabled = page === 0;
    next.disabled = (page + 1) * 10 >= rows.length;
    control.querySelector("output").value =
      (page * 10 + 1) + "–" + Math.min((page + 1) * 10, rows.length) + " of " + rows.length;
  }
  control.style.display = "flex";
  prev.addEventListener("click", () => { page--; render(); });
  next.addEventListener("click", () => { page++; render(); });
  render();
}

for (const button of document.querySelectorAll("[data-scenario]")) {
  button.addEventListener("click", () => {
    for (const item of document.querySelectorAll("[data-scenario]")) {
      const active = button === item;
      item.setAttribute("aria-pressed", active);
      document.getElementById(item.dataset.scenario).hidden = !active;
    }
  });
}

const number = new Intl.NumberFormat("en-US", {maximumFractionDigits: 1});
const compact = new Intl.NumberFormat("en-US", {notation: "compact", maximumFractionDigits: 1});
const money = new Intl.NumberFormat("en-US", {style: "currency", currency: "USD", maximumFractionDigits: 2});
for (const chart of document.querySelectorAll("[data-chart]")) {
  const data = JSON.parse(chart.dataset.chart);
  const canvas = chart.querySelector("canvas");
  const tooltip = chart.querySelector("output");
  const ctx = canvas.getContext("2d");
  const isCurrency = data.fields.every(field => field.endsWith("_cents"));
  const line = /month$/.test(data.group);
  const series = [...chart.querySelectorAll("[data-series]")];
  const visible = new Set(data.fields);
  const colors = ["--blue", "--teal", "--violet", "--amber"];
  const scaled = value => isCurrency ? value / 100 : value;
  const format = (value, axis = false) =>
    isCurrency ? (axis ? "$" + compact.format(value) : money.format(value))
      : (axis ? compact.format(value) : number.format(value));
  let geometry = null;
  function render() {
    const size = canvas.getBoundingClientRect();
    const width = size.width;
    const height = size.height;
    if (!width || !height) return;
    const pixel = window.devicePixelRatio || 1;
    canvas.width = width * pixel;
    canvas.height = height * pixel;
    ctx.scale(pixel, pixel);
    const css = getComputedStyle(document.documentElement);
    const rows = data.rows;
    const fields = [...visible];
    const clean = rows.flatMap(row => fields.map(f => row[f])).filter(v => v !== null && v !== undefined).map(scaled);
    if (!clean.length) {
      ctx.fillStyle = css.getPropertyValue("--muted");
      ctx.font = "12px system-ui";
      ctx.fillText("No numeric observations", 8, 24);
      geometry = null;
      return;
    }
    const lo = Math.min(0, ...clean);
    const hi = Math.max(0, ...clean);
    const extent = hi - lo || 1;
    const left = isCurrency ? 69 : 45;
    const right = width - 10;
    const top = 12;
    const bottom = height - 34;
    const step = (right - left) / rows.length;
    const x = i => left + step * (i + .5);
    const y = v => bottom - (v - lo) * (bottom - top) / extent;
    geometry = {left, step, rows};
    ctx.font = "10px system-ui";
    const muted = css.getPropertyValue("--muted");
    const grid = css.getPropertyValue("--line");
    ctx.textAlign = "right";
    for (let i = 0; i <= 4; i++) {
      const value = lo + extent * i / 4;
      ctx.strokeStyle = grid;
      ctx.beginPath(); ctx.moveTo(left, y(value)); ctx.lineTo(right, y(value)); ctx.stroke();
      ctx.fillStyle = muted; ctx.fillText(format(value, true), left - 5, y(value) + 3);
    }
    if (lo < 0 && hi > 0) {
      ctx.strokeStyle = muted;
      ctx.beginPath(); ctx.moveTo(left, y(0)); ctx.lineTo(right, y(0)); ctx.stroke();
    }
    for (const [seriesIndex, field] of fields.entries()) {
      ctx.strokeStyle = ctx.fillStyle = css.getPropertyValue(colors[data.fields.indexOf(field)]);
      ctx.lineWidth = 2;
      let previous = null;
      for (const [i, row] of rows.entries()) {
        if (row[field] === null || row[field] === undefined) { previous = null; continue; }
        const v = scaled(row[field]);
        if (line) {
          if (previous !== null) {
            ctx.beginPath(); ctx.moveTo(x(previous.i), y(previous.v)); ctx.lineTo(x(i), y(v)); ctx.stroke();
          }
          ctx.beginPath(); ctx.arc(x(i), y(v), 2.8, 0, 2 * Math.PI); ctx.fill();
          previous = {i, v};
        } else {
          const bar = Math.min(24, step * .7 / fields.length);
          ctx.fillRect(x(i) + (seriesIndex - fields.length / 2) * bar, Math.min(y(0), y(v)), bar - 1,
                       Math.abs(y(v) - y(0)));
        }
      }
    }
    ctx.font = "10px system-ui";
    ctx.textAlign = "center";
    ctx.fillStyle = muted;
    const stride = Math.max(1, Math.ceil(70 / step));
    rows.forEach((row, i) => {
      if (i % stride) return;
      const label = String(row[data.group]);
      ctx.fillText(line ? label.slice(0, 7) : label.replaceAll("_", " ").slice(0, 16), x(i), bottom + 16);
    });
  }
  for (const button of series) {
    button.addEventListener("click", () => {
      const field = button.dataset.series;
      if (visible.has(field)) visible.delete(field); else visible.add(field);
      button.setAttribute("aria-pressed", visible.has(field));
      render();
    });
  }
  canvas.addEventListener("pointermove", event => {
    if (!geometry) return;
    const i = Math.floor((event.offsetX - geometry.left) / geometry.step);
    const row = geometry.rows[i];
    tooltip.hidden = !row;
    if (row) tooltip.textContent = [row[data.group], ...series.filter(button => visible.has(button.dataset.series))
      .map(button => {
        const value = row[button.dataset.series];
        return button.textContent.trim() + " · " + (value == null ? "Unavailable" : format(scaled(value)));
      })].join("\n");
  });
  canvas.addEventListener("pointerleave", () => { tooltip.hidden = true; });
  new ResizeObserver(render).observe(chart);
  window.addEventListener("dashboard-theme", render);
  render();
}
