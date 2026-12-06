/* Paper feed: filters over data/feed_index.json. */
(function () {
  const C = window.RadarCharts;
  const PAGE = 100;
  const params = new URLSearchParams(location.search);
  let items = [], entities = {}, shown = PAGE;
  const $ = (s) => document.querySelector(s);
  const DEVICE = ["measured-on-device", "ran-on-device-unmeasured"];
  const GROUP = { conventional: ["mcu", "mcu-npu", "edge-npu", "fpga", "other-edge"], neuromorphic: ["neuromorphic"] };

  function ancestors(id) { const out = []; let p = (entities[id] || {}).parent; while (p) { out.push(p); p = (entities[p] || {}).parent; } return out; }

  function matches(it) {
    const q = $("#q").value.trim().toLowerCase();
    if (q && !it.title.toLowerCase().includes(q)) return false;
    const scope = $("#f-scope").value;
    if (scope === "in" && !it.in_scope) return false;
    if (scope === "untagged" && it.tagged) return false;
    const lvl = $("#f-level").value;
    if (lvl === "device" && !DEVICE.includes(it.level)) return false;
    if (lvl && lvl !== "device" && it.level !== lvl) return false;
    const rv = $("#f-review").value;
    if (rv && it.review !== rv) return false;
    const deployed = it.platforms.filter((p) => p.role === "deployed-on" && p.entity_id);
    const grp = $("#f-group").value;
    if (grp && !deployed.some((p) => GROUP[grp].includes((entities[p.entity_id] || {}).class))) return false;
    const plat = params.get("platform");
    if (plat && !deployed.some((p) => p.entity_id === plat || ancestors(p.entity_id).includes(plat))) return false;
    return true;
  }

  function render() {
    const list = items.filter(matches);
    const ol = $("#feed"); C.clear(ol);
    $("#count").textContent = `${list.length} of ${items.length} items`;
    list.slice(0, shown).forEach((p) => {
      const li = C.el("li");
      li.appendChild(C.el("a", { href: "paper.html?id=" + encodeURIComponent(p.id) }, p.title));
      const meta = C.el("div");
      meta.appendChild(C.el("span", { class: "muted small" }, p.date + (p.venue ? " · " + p.venue : "") + " "));
      p.platforms.forEach((x) => { const cls = (entities[x.entity_id] || {}).class;
        meta.appendChild(C.el("span", { class: "tag " + (x.role === "deployed-on" ? "platform " : "") + (cls === "neuromorphic" ? "neuromorphic" : ""),
          title: x.role }, x.name + (x.role === "compared-against" ? " (baseline)" : ""))); });
      p.applications.forEach((a) => meta.appendChild(C.el("span", { class: "tag" }, (entities[a] || {}).name || a)));
      if (p.level) meta.appendChild(C.el("span", { class: "tag" }, p.level));
      if (p.low_confidence) meta.appendChild(C.el("span", { class: "tag", title: "Tagged from the title only" }, "title only"));
      meta.appendChild(C.el("span", { class: "review " + p.review }, !p.tagged ? " not tagged yet" : p.review === "checked" ? " ✓ checked" : " ◌ machine"));
      li.appendChild(meta); ol.appendChild(li);
    });
    $("#more").hidden = list.length <= shown;
    const plat = params.get("platform");
    $("#active").textContent = plat ? `Platform: ${(entities[plat] || {}).name || plat}` : "";
  }

  let allLoaded = false;
  function ensureAll() {  /* in-scope papers load by default; everything else only when asked for */
    if (allLoaded || $("#f-scope").value === "in") return Promise.resolve();
    $("#count").textContent = "Loading all items…";
    return fetch("data/feed_all.json").then((r) => r.json()).then((f) => { items = f.items; allLoaded = true; });
  }
  ["#q", "#f-group", "#f-level", "#f-scope", "#f-review"].forEach((s) => $(s).addEventListener("input", () => { shown = PAGE; ensureAll().then(render); }));
  $("#more").addEventListener("click", () => { shown += PAGE; render(); });
  Promise.all([fetch("data/feed_index.json").then((r) => r.json()), fetch("data/entities.json").then((r) => r.json())])
    .then(([f, e]) => { items = f.items; entities = e; render(); })
    .catch(() => { $("#count").textContent = "Data not available yet."; });
})();
