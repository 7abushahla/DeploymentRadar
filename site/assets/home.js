/* Home page: loads the precomputed aggregates for the selected filters and draws the panels. */
(function () {
  const C = window.RadarCharts;
  const state = { group: "all", window: "12m", mode: "counts" };
  let entities = {};
  const $ = (sel, root) => (root || document).querySelector(sel);

  async function json(path) { const r = await fetch(path, { cache: "no-cache" }); if (!r.ok) throw new Error(path + " " + r.status); return r.json(); }

  function setText(key, value) { document.querySelectorAll(`[data-k="${key}"]`).forEach((n) => { n.textContent = value; }); }

  function renderPapers(list) {
    const ol = $("#panel-12 ol.papers"); C.clear(ol);
    if (!list.length) { ol.appendChild(C.el("li", { class: "muted" }, "No tagged papers yet.")); return; }
    list.slice(0, 8).forEach((p) => {
      const li = C.el("li"); li.appendChild(C.el("a", { href: "paper.html?id=" + encodeURIComponent(p.id) }, p.title));
      const meta = C.el("div");
      p.platforms.filter((x) => x.role === "deployed-on").forEach((x) => {
        const cls = (entities[x.entity_id] || {}).class; meta.appendChild(C.el("span", { class: "tag platform " + (cls === "neuromorphic" ? "neuromorphic" : "") }, x.name)); });
      p.applications.forEach((a) => meta.appendChild(C.el("span", { class: "tag" }, (entities[a] || {}).name || a)));
      p.precision.forEach((b) => meta.appendChild(C.el("span", { class: "tag" }, b)));
      meta.appendChild(C.el("span", { class: "review " + p.review }, p.review === "checked" ? " ✓ checked" : " ◌ machine"));
      li.appendChild(meta); ol.appendChild(li);
    });
  }

  async function load() {
    const base = `data/${state.group}-${state.window}/`;
    $("#status").textContent = "Loading…";
    try {
      const [kpi, pyc, lb, heat, prec, tools, newp, meta] = await Promise.all(
        ["kpi", "per_year_class", "leaderboard", "heatmap", "precision_by_year", "toolchains", "new_papers", "meta"].map((n) => json(base + n + ".json")));
      setText("papers_this_week", kpi.papers_this_week);
      setText("papers_sub", kpi.four_week_mean == null ? `collecting history since ${kpi.coverage_start}` : `four-week mean ${kpi.four_week_mean.toFixed(1)} a week`);
      setText("new_platforms_90d", kpi.new_platforms_90d == null ? "–" : kpi.new_platforms_90d);
      if (kpi.new_platforms_90d == null) setText("new_platforms_sub", `needs 90 days of history (since ${kpi.coverage_start})`);
      if (kpi.new_platforms_90d != null) setText("new_platforms_sub", kpi.new_platforms.slice(0, 4).map((e) => (entities[e] || {}).name || e).join(", "));
      renderPapers(newp.items);
      const trends = meta.publish_trends;
      document.querySelectorAll(".trend .chart").forEach((c) => { if (!trends) C.empty(c, "Trends unlock when the tagger passes its accuracy gate."); });
      if (trends) {
        C.leaderboard($("#panel-6 .chart"), lb, entities);
        C.stackedBars($("#panel-7 .chart"), pyc, state.mode);
        C.heatmap($("#panel-8 .chart"), heat, entities);
        C.lines($("#panel-9 .chart"), prec);
        C.hbars($("#panel-10 .chart"), tools);
      }
      $("#status").textContent = `${meta.tagged} tagged of ${meta.items} items · ${meta.checked} checked by the lab`;
      $("#foot").textContent = `Updated ${meta.generated_at.replace("T", " ").slice(0, 16)} UTC. Shares count in-scope papers that ran on a physical device; a part also counts toward its family.`;
    } catch (e) {
      $("#status").textContent = "Data not available yet.";
    }
  }

  document.querySelectorAll(".chips").forEach((group) => group.addEventListener("click", (ev) => {
    const b = ev.target.closest("button"); if (!b) return;
    group.querySelectorAll("button").forEach((x) => x.classList.toggle("on", x === b));
    state[group.dataset.filter] = b.dataset.value; load();
  }));
  document.querySelectorAll(".toggle").forEach((t) => t.addEventListener("click", (ev) => {
    const b = ev.target.closest("button"); if (!b) return;
    t.querySelectorAll("button").forEach((x) => x.classList.toggle("on", x === b));
    state.mode = b.dataset.value; load();
  }));

  json("data/entities.json").then((e) => { entities = e; }).catch(() => {}).finally(load);
})();
