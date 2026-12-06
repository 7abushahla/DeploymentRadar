/* Paper page: one effective item (overrides applied) from data/items/<id>.json. */
(function () {
  const C = window.RadarCharts;
  const $ = (s) => document.querySelector(s);
  const id = new URLSearchParams(location.search).get("id") || "";
  const REPO = "https://github.com/7abushahla/DeploymentRadar";

  function row(t, label, value) { const tr = C.el("tr"); tr.appendChild(C.el("td", { class: "muted" }, label));
    const td = C.el("td"); if (value instanceof Node) td.appendChild(value); else td.textContent = value; tr.appendChild(td); t.appendChild(tr); }

  function quoteList(entries, withRole) {
    const wrap = C.el("div");
    if (!entries || !entries.length) { wrap.textContent = "none"; return wrap; }
    entries.forEach((e) => { const d = C.el("div");
      d.appendChild(C.el("strong", {}, e.name)); if (withRole) d.appendChild(C.el("span", { class: "muted" }, " · " + e.role));
      if (e.evidence) d.appendChild(C.el("div", { class: "muted small" }, "“" + e.evidence + "”")); wrap.appendChild(d); });
    return wrap;
  }

  fetch("data/items/" + encodeURIComponent(id) + ".json").then((r) => { if (!r.ok) throw new Error(); return r.json(); }).then((it) => {
    document.title = it.title + " · Deployment Radar";
    $("#title").textContent = it.title;
    $("#byline").textContent = [it.authors.slice(0, 6).join(", ") + (it.authors.length > 6 ? " et al." : ""), it.venue, it.date].filter(Boolean).join(" · ");
    const links = $("#links");
    if (it.url) links.appendChild(C.el("a", { href: it.url, rel: "noopener" }, "Source"));
    if (it.ids.arxiv) { links.appendChild(document.createTextNode(" · ")); links.appendChild(C.el("a", { href: "https://arxiv.org/abs/" + it.ids.arxiv, rel: "noopener" }, "arXiv")); }
    $("#abstract").textContent = it.abstract || "No abstract available. Tags come from the title only.";
    const t = $("#tags"); const g = it.tags;
    if (!g) { row(t, "Status", "Not tagged yet"); }
    else {
      row(t, "In scope", g.in_scope ? "yes" : "no");
      row(t, "Execution", g.execution_level);
      row(t, "Platforms", quoteList(g.platforms, true));
      row(t, "Applications", quoteList(g.applications));
      row(t, "Precision", (g.precision || []).join(", ") || "not stated");
      row(t, "Toolchains", quoteList(g.toolchains));
      const m = Object.entries(g.measurements || {}).filter(([, v]) => v).map(([k]) => k);
      row(t, "Measured on device", m.join(", ") || "nothing reported");
    }
    $("#review").textContent = it.review === "checked" ? "✓ Checked by the lab" : "◌ Tagged by the model, not yet checked";
    const pv = it.provenance;
    $("#provenance").textContent = pv ? `Tagged ${pv.tagged_at.slice(0, 10)} by ${pv.model} from the ${pv.input_mode}, prompt version ${pv.prompt_version}.` : "";
    $("#correct").href = REPO + "/issues/new?template=correct-tag.yml&labels=correction&title=" + encodeURIComponent("Correction: " + it.id) + "&item_id=" + encodeURIComponent(it.id);
  }).catch(() => { $("#title").textContent = "Paper not found"; });
})();
