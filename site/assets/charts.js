/* Small inline-SVG charts. Every text node is set with textContent; data never becomes markup. */
(function () {
  const SVG = "http://www.w3.org/2000/svg";
  const CLASSES = ["mcu", "mcu-npu", "edge-npu", "fpga", "other-edge", "neuromorphic"];
  const CLASS_LABEL = { "mcu": "MCU", "mcu-npu": "MCU with NPU", "edge-npu": "Edge NPU", "fpga": "FPGA",
    "other-edge": "Other edge (SBC, Jetson)", "neuromorphic": "Neuromorphic" };
  const CLASS_VAR = { "mcu": "--s1", "mcu-npu": "--s3", "edge-npu": "--s4", "fpga": "--s2", "other-edge": "--muted",
    "neuromorphic": "--s5" };
  const css = (v) => getComputedStyle(document.documentElement).getPropertyValue(v).trim();
  const color = (cls) => css(CLASS_VAR[cls] || "--muted");
  const pct = (x) => (x == null ? "n/a" : (100 * x).toFixed(x < 0.1 ? 1 : 0) + "%");

  function el(tag, attrs, text, ns) {
    const n = ns ? document.createElementNS(SVG, tag) : document.createElement(tag);
    for (const [k, v] of Object.entries(attrs || {})) n.setAttribute(k, v);
    if (text != null) n.textContent = String(text);
    return n;
  }
  const s = (tag, attrs, text) => el(tag, attrs, text, true);
  function clear(c) { while (c.firstChild) c.removeChild(c.firstChild); }
  function empty(c, msg) { clear(c); c.appendChild(el("div", { class: "pending" }, msg || "No papers for this filter yet.")); }

  function numbersTable(c, head, rows) {
    const d = el("details", { class: "numbers" }); d.appendChild(el("summary", { class: "muted" }, "Show the numbers"));
    const t = el("table"); const tr = el("tr"); head.forEach((h) => tr.appendChild(el("th", {}, h))); t.appendChild(tr);
    rows.forEach((r) => { const row = el("tr"); r.forEach((v) => row.appendChild(el("td", {}, v))); t.appendChild(row); });
    d.appendChild(t); c.appendChild(d);
  }
  function legend(c, keys) {
    const l = el("div", { class: "legend" });
    keys.forEach((k) => { const sp = el("span"); const i = el("i"); i.style.background = color(k); sp.appendChild(i);
      sp.appendChild(document.createTextNode(CLASS_LABEL[k] || k)); l.appendChild(sp); });
    c.appendChild(l);
  }

  function leaderboard(c, data, entities) {
    clear(c);
    if (!data.rows.length) return empty(c);
    const t = el("table", { class: "lb" });
    const top = Math.max(...data.rows.map((r) => r.share || 0)) || 1;
    data.rows.forEach((r, i) => {
      const tr = el("tr");
      tr.appendChild(el("td", { class: "num muted" }, i + 1));
      const name = el("td"); const a = el("a", { href: "papers.html?platform=" + encodeURIComponent(r.entity_id) }, r.name);
      name.appendChild(a); if (r.family && !/\(all\)/.test(r.name)) name.appendChild(el("span", { class: "muted small" }, " (all)")); tr.appendChild(name);
      const bar = el("td", { class: "barcell" }); const sp = el("span", { class: r.class === "neuromorphic" ? "neuromorphic" : "" });
      sp.style.width = Math.max(2, 100 * (r.share || 0) / top) + "%"; bar.appendChild(sp); tr.appendChild(bar);
      tr.appendChild(el("td", { class: "num" }, pct(r.share)));
      const dcls = r.delta_pts == null ? "muted" : r.delta_pts > 0.05 ? "up" : r.delta_pts < -0.05 ? "down" : "muted";
      const dtxt = r.delta_pts == null ? "–" : (r.delta_pts > 0 ? "▲" : r.delta_pts < 0 ? "▼" : "") + Math.abs(r.delta_pts).toFixed(1);
      tr.appendChild(el("td", { class: "num " + dcls }, dtxt));
      t.appendChild(tr);
    });
    c.appendChild(t);
    c.appendChild(el("div", { class: "muted small" }, data.population + " deployment papers in the window"));
  }

  function stackedBars(c, pyc, mode) {
    clear(c);
    const years = Object.keys(pyc.population).sort();
    if (!years.length) return empty(c);
    const src = mode === "shares" ? pyc.shares : pyc.counts;
    const present = CLASSES.filter((k) => years.some((y) => (src[y] || {})[k]));
    const W = 560, H = 220, L = 40, B = 22, T = 8, step = (W - L) / years.length, bw = Math.max(4, step - 2);
    const totals = years.map((y) => present.reduce((a, k) => a + ((src[y] || {})[k] || 0), 0));
    const top = Math.max(...totals) || 1;
    const svg = s("svg", { viewBox: `0 0 ${W} ${H}`, role: "img", "aria-label": "Deployment papers per year by platform class" });
    [0.5, 1].forEach((f) => { const y = T + (H - T - B) * (1 - f);
      svg.appendChild(s("line", { class: "gridline", x1: L, x2: W, y1: y, y2: y }));
      svg.appendChild(s("text", { class: "axis", x: L - 4, y: y + 3, "text-anchor": "end" }, mode === "shares" ? pct(top * f) : Math.round(top * f))); });
    years.forEach((yr, i) => {
      let y0 = H - B; const x = L + i * step;
      present.forEach((k) => { const v = (src[yr] || {})[k] || 0; if (!v) return;
        const h = (H - T - B) * v / top; const r = s("rect", { class: "mark", x, y: y0 - h + 1, width: bw, height: Math.max(0, h - 2), rx: 2 });
        r.style.fill = color(k); r.appendChild(s("title", {}, `${yr} · ${CLASS_LABEL[k]}: ${mode === "shares" ? pct(v) : v}`));
        svg.appendChild(r); y0 -= h; });
      if (years.length <= 12 || i % 2 === 0) svg.appendChild(s("text", { class: "axis", x: x + bw / 2, y: H - 6, "text-anchor": "middle" },
        yr === pyc.year_to_date ? yr + "*" : yr));
    });
    c.appendChild(svg); legend(c, present);
    numbersTable(c, ["Year", "Papers"].concat(present.map((k) => CLASS_LABEL[k])),
      years.map((y) => [y, pyc.population[y]].concat(present.map((k) => mode === "shares" ? pct((pyc.shares[y] || {})[k]) : ((pyc.counts[y] || {})[k] || 0)))));
  }

  function heatmap(c, data, entities) {
    clear(c);
    const apps = Object.keys(data.counts);
    if (!apps.length) return empty(c);
    const present = CLASSES.filter((k) => apps.some((a) => data.counts[a][k]));
    const max = Math.max(...apps.flatMap((a) => present.map((k) => data.counts[a][k] || 0))) || 1;
    const t = el("table", { class: "heat" }); const h = el("tr"); h.appendChild(el("th"));
    present.forEach((k) => h.appendChild(el("th", {}, CLASS_LABEL[k]))); t.appendChild(h);
    apps.sort((a, b) => present.reduce((s2, k) => s2 + (data.counts[b][k] || 0), 0) - present.reduce((s2, k) => s2 + (data.counts[a][k] || 0), 0));
    apps.forEach((a) => { const tr = el("tr"); tr.appendChild(el("td", { class: "rowh" }, (entities[a] || {}).name || a));
      present.forEach((k) => { const v = data.counts[a][k] || 0; const td = el("td", { title: `${(entities[a] || {}).name || a} on ${CLASS_LABEL[k]}: ${v}` }, v || "");
        td.style.background = `color-mix(in srgb, ${css("--s1")} ${Math.round(8 + 80 * v / max)}%, transparent)`;
        if (v / max > 0.55) td.style.color = "#fff"; tr.appendChild(td); });
      t.appendChild(tr); });
    c.appendChild(t);
  }

  const BUCKETS = ["int8", "int4-or-mixed", "binary-ternary", "fp16-or-higher", "spiking"];
  const BUCKET_LABEL = { "int8": "INT8", "int4-or-mixed": "INT4 or mixed", "binary-ternary": "Binary or ternary", "fp16-or-higher": "FP16 or higher", "spiking": "Spiking" };
  const BUCKET_VAR = { "int8": "--s1", "int4-or-mixed": "--s3", "binary-ternary": "--s2", "fp16-or-higher": "--s4", "spiking": "--s5" };

  function lines(c, data) {
    clear(c);
    const years = Object.keys(data.shares).sort();
    if (years.length < 2) return empty(c, years.length ? "Needs at least two years of tagged papers." : undefined);
    const present = BUCKETS.filter((b) => years.some((y) => data.shares[y][b]));
    const W = 360, H = 180, L = 34, B = 20, T = 8;
    const top = Math.max(...years.flatMap((y) => present.map((b) => data.shares[y][b] || 0))) || 1;
    const X = (i) => L + (W - L - 6) * i / (years.length - 1), Y = (v) => T + (H - T - B) * (1 - v / top);
    const svg = s("svg", { viewBox: `0 0 ${W} ${H}`, role: "img", "aria-label": "Precision shares per year" });
    svg.appendChild(s("line", { class: "gridline", x1: L, x2: W, y1: Y(top), y2: Y(top) }));
    svg.appendChild(s("text", { class: "axis", x: L - 4, y: Y(top) + 3, "text-anchor": "end" }, pct(top)));
    present.forEach((b) => { const pts = years.map((y, i) => `${X(i)},${Y(data.shares[y][b] || 0)}`).join(" ");
      const pl = s("polyline", { points: pts, fill: "none", "stroke-width": 2 }); pl.style.stroke = css(BUCKET_VAR[b]); svg.appendChild(pl);
      years.forEach((y, i) => { const m = s("circle", { class: "mark", cx: X(i), cy: Y(data.shares[y][b] || 0), r: 4 });
        m.style.fill = css(BUCKET_VAR[b]); m.style.stroke = css("--card"); m.style.strokeWidth = 2;
        m.appendChild(s("title", {}, `${y} · ${BUCKET_LABEL[b]}: ${pct(data.shares[y][b] || 0)}`)); svg.appendChild(m); }); });
    [0, years.length - 1].forEach((i) => svg.appendChild(s("text", { class: "axis", x: X(i), y: H - 5, "text-anchor": i ? "end" : "start" }, years[i])));
    c.appendChild(svg);
    const l = el("div", { class: "legend" });
    present.forEach((b) => { const sp = el("span"); const i = el("i"); i.style.background = css(BUCKET_VAR[b]); sp.appendChild(i);
      sp.appendChild(document.createTextNode(BUCKET_LABEL[b])); l.appendChild(sp); });
    c.appendChild(l);
  }

  function hbars(c, data) {
    clear(c);
    if (!data.rows.length) return empty(c);
    const t = el("table", { class: "lb" }); const top = Math.max(...data.rows.map((r) => r.share || 0)) || 1;
    data.rows.slice(0, 8).forEach((r) => { const tr = el("tr"); tr.appendChild(el("td", {}, r.name));
      const bar = el("td", { class: "barcell" }); const sp = el("span"); sp.style.width = Math.max(2, 100 * (r.share || 0) / top) + "%";
      bar.appendChild(sp); tr.appendChild(bar); tr.appendChild(el("td", { class: "num" }, pct(r.share))); t.appendChild(tr); });
    c.appendChild(t);
  }

  window.RadarCharts = { el, clear, empty, leaderboard, stackedBars, heatmap, lines, hbars, CLASS_LABEL, pct };
})();
