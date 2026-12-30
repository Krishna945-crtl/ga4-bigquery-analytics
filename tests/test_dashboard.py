# 🧪 test_dashboard.py — dashboard build results/*.csv tho match avutunda ani check
import csv
import json
import re
from pathlib import Path

from dashboard.build_dashboard import build

ROOT = Path(__file__).resolve().parents[1]


def _data(html):
    return json.loads(re.search(r"const DATA = (\{.*?\});\n", html, re.S).group(1))


def test_dashboard_numbers_match_results(tmp_path):
    out, data = build(out=tmp_path / "index.html")
    html = out.read_text(encoding="utf-8")
    assert "/*__DATA__*/" not in html
    assert _data(html)["totals"] == data["totals"]

    with open(ROOT / "results" / "mart_daily_kpis.csv", newline="", encoding="utf-8") as f:
        daily = list(csv.DictReader(f))
    assert len(data["daily"]) == len(daily)
    assert round(sum(d["revenue_usd"] for d in data["daily"])) == round(sum(float(r["revenue_usd"]) for r in daily))
    assert [s["step_order"] for s in data["funnel"]] == sorted(s["step_order"] for s in data["funnel"])
    # obfuscation placeholder category dropdown lo raakudadu
    assert all(p["category"].strip() for p in data["products"])


def test_script_tags_in_data_cannot_break_page(tmp_path):
    results = tmp_path / "results"
    results.mkdir()
    for f in (ROOT / "results").glob("*.csv"):
        (results / f.name).write_text(f.read_text(encoding="utf-8"), encoding="utf-8")
    top = results / "mart_top_products.csv"
    top.write_text(top.read_text(encoding="utf-8") + "Apparel,</script><b>x</b>,1,1.0,99\n", encoding="utf-8")
    out, _ = build(results=results, out=tmp_path / "index.html")
    html = out.read_text(encoding="utf-8")
    assert html.count("</script>") == 1
