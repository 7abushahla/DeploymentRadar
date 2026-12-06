"""Placeholder page for GitHub Pages while the radar is built: the Phase 0 numbers measured so far.

python -m pipeline.placeholder   (writes docs/index.html)
"""

from __future__ import annotations

import html
import json
from pathlib import Path

W, H, PAD_L, PAD_B, PAD_T = 560, 220, 48, 26, 12


def _load(d: Path, name: str) -> dict:
    p = d / f"measure-{name}.json"
    return json.loads(p.read_text()) if p.exists() else {}


def _bars(series: dict, label: str) -> str:
    years = sorted(series, key=int)
    vals = [int(series[y]) for y in years]
    top = max(vals) or 1
    step = (W - PAD_L - 8) / len(years)
    bw = max(4.0, step - 2)  # 2px surface gap between bars
    parts = []
    for frac in (0.5, 1.0):  # recessive grid at half and full scale
        y = PAD_T + (H - PAD_T - PAD_B) * (1 - frac)
        parts.append(f'<line class="grid" x1="{PAD_L}" x2="{W - 4}" y1="{y:.1f}" y2="{y:.1f}"/>'
                     f'<text class="axis" x="{PAD_L - 6}" y="{y + 4:.1f}" text-anchor="end">{round(top * frac):,}</text>')
    for i, (yr, v) in enumerate(zip(years, vals)):
        h = (H - PAD_T - PAD_B) * v / top
        x = PAD_L + i * step
        y = H - PAD_B - h
        r = min(4.0, bw / 2, h / 2) if h > 0 else 0
        # bar with rounded data end, square at the baseline
        d = (f"M{x:.1f},{H - PAD_B} V{y + r:.1f} Q{x:.1f},{y:.1f} {x + r:.1f},{y:.1f} H{x + bw - r:.1f} "
             f"Q{x + bw:.1f},{y:.1f} {x + bw:.1f},{y + r:.1f} V{H - PAD_B} Z")
        parts.append(f'<path class="bar" d="{d}"><title>{yr}: {v:,}</title></path>')
        if i % 2 == 0 or i == len(years) - 1:
            parts.append(f'<text class="axis" x="{x + bw / 2:.1f}" y="{H - 8}" text-anchor="middle">{yr}</text>')
    return (f'<svg viewBox="0 0 {W} {H}" role="img" aria-label="{html.escape(label)}">'
            + "".join(parts) + "</svg>")


def render_page(results_dir: Path) -> str:
    d = Path(results_dir)
    vol, feeds, aff = _load(d, "volume"), _load(d, "feeds"), _load(d, "affiliations")
    arx, oa = vol.get("arxiv_by_year", {}), vol.get("openalex_by_year", {})
    rows = "".join(f"<tr><td>{y}</td><td>{arx.get(y, '')}</td><td>{oa.get(y, '')}</td></tr>"
                   for y in sorted(set(arx) | set(oa), key=int))
    vendors = "".join(
        f"<li><span class=\"dot {'on' if v.get('feed_url') else 'off'}\" aria-hidden=\"true\"></span>"
        f"{html.escape(v['name'])} <span class=\"muted\">{'feed' if v.get('feed_url') else 'no feed found'}"
        f"{' · newest ' + html.escape(v['newest_entry']) if v.get('newest_entry') else ''}</span></li>"
        for v in feeds.get("vendors", []))
    cov = aff.get("with_country")
    measured = html.escape(str(vol.get("measured_at", ""))[:10])
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Deployment Radar (in development)</title>
<style>
:root {{ --surface:#ffffff; --text:#191919; --muted:#666666; --grid:#e6e6e6; --series:#257de0; --card:#f6f6f6; --on:#008a17; --off:#b0b0b0; }}
@media (prefers-color-scheme: dark) {{ :root {{ --surface:#191919; --text:#efefef; --muted:#9c9c9c; --grid:#333333; --series:#338ced; --card:#222222; --on:#0aac23; --off:#5a5a5a; }} }}
* {{ box-sizing:border-box; }}
body {{ margin:0; background:var(--surface); color:var(--text); font:15px/1.5 system-ui,-apple-system,"Segoe UI",sans-serif; }}
main {{ max-width:1000px; margin:0 auto; padding:32px 20px 56px; }}
h1 {{ font-size:26px; margin:0 0 4px; }} h2 {{ font-size:16px; margin:0 0 10px; }}
.muted {{ color:var(--muted); }} .lead {{ max-width:70ch; }}
.tiles {{ display:grid; grid-template-columns:repeat(auto-fit,minmax(200px,1fr)); gap:12px; margin:24px 0; }}
.tile, .panel {{ background:var(--card); border-radius:10px; padding:14px 16px; }}
.tile .n {{ font-size:28px; font-weight:700; }} .tile .k {{ font-size:12px; color:var(--muted); }}
.grid2 {{ display:grid; grid-template-columns:repeat(auto-fit,minmax(420px,1fr)); gap:12px; }}
svg {{ width:100%; height:auto; display:block; }}
.bar {{ fill:var(--series); }} .bar:hover {{ opacity:.75; }}
.grid {{ stroke:var(--grid); stroke-width:1; }} .axis {{ fill:var(--muted); font-size:11px; }}
ul.vendors {{ list-style:none; padding:0; margin:0; columns:2; }} ul.vendors li {{ margin:2px 0; }}
.dot {{ display:inline-block; width:8px; height:8px; border-radius:50%; margin-right:6px; }}
.dot.on {{ background:var(--on); }} .dot.off {{ background:var(--off); }}
details {{ margin-top:8px; }} table {{ border-collapse:collapse; font-size:13px; }} td, th {{ padding:2px 12px 2px 0; text-align:right; }}
a {{ color:var(--series); }}
</style></head>
<body><main>
<h1>Deployment Radar</h1>
<p class="lead muted">A live map of edge and neuromorphic deployment: which MCUs, NPUs and neuromorphic chips people
deploy on, for which applications, with what precision, from which groups, plus vendor news. The radar is being
built. This page shows what has been measured so far (Phase 0, {measured}).</p>

<div class="tiles">
 <div class="tile"><div class="n">{vol.get('backfill_items', 0):,}</div><div class="k">candidate deployment papers, 2015 to 2026, all venues</div></div>
 <div class="tile"><div class="n">{vol.get('arxiv_backfill_items', 0):,}</div><div class="k">candidate deployment preprints on arXiv, same terms, 2015 to 2026</div></div>
 <div class="tile"><div class="n">{f"{cov:.0%}" if cov is not None else "n/a"}</div><div class="k">of fresh arXiv-only deployment preprints carry an institution and country (the map's coverage)</div></div>
 <div class="tile"><div class="n">{feeds.get('with_feed', 0)} of {feeds.get('total', 0)}</div><div class="k">vendor newsrooms publish a news feed</div></div>
</div>

<div class="grid2">
 <div class="panel"><h2>Candidate deployment papers per year, all venues</h2>{_bars(oa, "Candidate deployment papers per year, all venues")}</div>
 <div class="panel"><h2>Candidate deployment preprints per year, arXiv</h2>{_bars(arx, "Candidate deployment preprints per year, arXiv")}</div>
</div>
<details><summary class="muted">Show the numbers</summary>
<table><thead><tr><th>Year</th><th>arXiv</th><th>All venues</th></tr></thead><tbody>{rows}</tbody></table></details>
<p class="muted">Candidates match a deployment term and a neural-network term in the title or abstract. They are not yet
tagged, so these counts include papers that will turn out to be off topic. 2026 is year to date.</p>

<div class="panel" style="margin-top:12px"><h2>Vendor newsrooms</h2><ul class="vendors">{vendors}</ul></div>

<p class="muted" style="margin-top:24px">Source and progress: <a href="https://github.com/7abushahla/DeploymentRadar">github.com/7abushahla/DeploymentRadar</a></p>
</main></body></html>
"""


def main() -> None:
    from pipeline.config import REPO_ROOT
    from pipeline.measure.common import RESULTS

    out = REPO_ROOT / "docs" / "index.html"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(render_page(RESULTS))
    print(out)


if __name__ == "__main__":
    main()
