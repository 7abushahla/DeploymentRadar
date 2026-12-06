import re
from html.parser import HTMLParser
from pathlib import Path

SITE = Path(__file__).resolve().parent.parent / "site"


class _Collect(HTMLParser):
    def __init__(self):
        super().__init__()
        self.ids, self.refs = set(), []

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if "id" in a:
            self.ids.add(a["id"])
        for k in ("src", "href"):
            if a.get(k):
                self.refs.append(a[k])


def _parse(name):
    p = _Collect()
    p.feed((SITE / name).read_text())
    return p


def test_home_has_all_panels():
    ids = _parse("index.html").ids
    assert {f"panel-{i}" for i in range(1, 14)} <= ids and "filters" in ids


def test_no_external_requests():
    for page in SITE.glob("*.html"):
        for ref in _parse(page.name).refs:
            assert not re.match(r"^(https?:)?//", ref) or "github.com/7abushahla/DeploymentRadar" in ref, (page.name, ref)


def test_scripts_never_use_innerhtml_with_data():
    for js in (SITE / "assets").glob("*.js"):
        for line in js.read_text().splitlines():
            assert "innerHTML" not in line or re.search(r"innerHTML\s*=\s*(''|\"\")", line), (js.name, line)


def test_feed_and_paper_pages_exist():
    for name in ("papers.html", "paper.html"):
        assert (SITE / name).exists()
    assert "feed" in _parse("papers.html").ids and "paper" in _parse("paper.html").ids


def test_correct_link_targets_issue_form():
    js = (SITE / "assets" / "paper.js").read_text()
    assert "issues/new?template=correct-tag.yml" in js
