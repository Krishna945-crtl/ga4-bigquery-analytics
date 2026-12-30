# 📊 build_dashboard.py — results/*.csv nunchi docs/index.html dashboard tayaru cheyyadam
# Pipeline run ayyaka: python dashboard/build_dashboard.py  → GitHub Pages lo live dashboard update avutundi
import argparse
import csv
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TEMPLATE = Path(__file__).with_name("template.html")


def _rows(results, name):
    with open(results / name, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def _num(x, cast=float):
    # empty cell ante "value ledu" — 0 kaadu, so None pettali
    return None if x in ("", None) else cast(x)


def _readme_facts(readme):
    # distinct sessions / conversion profile nunchi vastayi, CSVs lo levu → README Results block nunchi teesukuntam
    facts = {"sessions": None, "conversion": None, "last_run": None}
    if not readme.exists():
        return facts
    text = readme.read_text(encoding="utf-8")
    if m := re.search(r"\| Sessions \| ([\d,]+) \|", text):
        facts["sessions"] = int(m.group(1).replace(",", ""))
    if m := re.search(r"\| Session conversion rate \| ([\d.]+)% \|", text):
        facts["conversion"] = float(m.group(1))
    if m := re.search(r"_Last run: ([^·_]+?) ·", text):
        facts["last_run"] = m.group(1).strip()
    return facts


def _hidden(src):
    return any(tag in f"{src['source']} {src['medium']}" for tag in ("<Other>", "data deleted"))


def collect(results, readme):
    daily = [{"day": r["day"], "users": int(r["users"]), "sessions": int(r["sessions"]),
              "purchases": int(r["purchases"]), "revenue_usd": float(r["revenue_usd"]),
              "purchase_sessions": int(r["purchase_sessions"])}
             for r in _rows(results, "mart_daily_kpis.csv")]
    rolling = [{"day": r["day"], "users": int(r["users"]), "revenue_usd": float(r["revenue_usd"]),
                "users_7d_avg": float(r["users_7d_avg"]), "revenue_7d_avg": float(r["revenue_7d_avg"]),
                "users_wow_pct": _num(r["users_wow_pct"])}
               for r in _rows(results, "mart_rolling_trends.csv")]
    inr = [{"day": r["day"], "purchases": int(r["purchases"]), "revenue_usd": float(r["revenue_usd"]),
            "usd_inr": float(r["usd_inr"]), "rate_carried_forward": r["rate_carried_forward"] == "True",
            "revenue_inr": float(r["revenue_inr"])}
           for r in _rows(results, "mart_revenue_inr.csv")]
    funnel = sorted(({"step_order": int(r["step_order"]), "step": r["step"], "users": int(r["users"]),
                      "pct_of_first_step": float(r["pct_of_first_step"]),
                      "pct_of_previous_step": _num(r["pct_of_previous_step"])}
                     for r in _rows(results, "mart_funnel.csv")), key=lambda r: r["step_order"])
    sources = [{"source": r["source"], "medium": r["medium"], "users": int(r["users"]), "buyers": int(r["buyers"]),
                "revenue_usd": float(r["revenue_usd"]), "buyer_rate_pct": float(r["buyer_rate_pct"])}
               for r in _rows(results, "mart_traffic_sources.csv")]
    # category khali ga unte adi obfuscation placeholder — dropdown lo choopinchakudadu
    products = [{"category": r["category"], "product": r["product"], "total_units": int(r["total_units"]),
                 "total_revenue_usd": float(r["total_revenue_usd"]), "rank_in_category": int(r["rank_in_category"])}
                for r in _rows(results, "mart_top_products.csv") if r["category"].strip() and r["product"].strip()]
    quality = _rows(results, "data_quality.csv")

    # 3 lists okate days cover cheyyali, lekapothe date filter lo charts mismatch avutayi
    assert [d["day"] for d in daily] == [r["day"] for r in rolling] == [r["day"] for r in inr], "marts cover different days"

    facts = _readme_facts(readme)
    sessions_daily = sum(d["sessions"] for d in daily)
    conv_daily = 100 * sum(d["purchase_sessions"] for d in daily) / sessions_daily

    # insights — numbers anni data nunchi, hard-code cheyyakunda
    worst = min((s for s in funnel if s["pct_of_previous_step"] is not None), key=lambda s: s["pct_of_previous_step"])
    by_key = {(s["source"], s["medium"]): s for s in sources}
    store = by_key.get(("shop.googlemerchandisestore.com", "referral"))
    organic = by_key.get(("google", "organic"))
    hidden_rows = sum(_hidden(s) for s in sources)
    prev = next(s for s in funnel if s["step_order"] == worst["step_order"] - 1)
    insights = [{"title": f"Biggest leak: {prev['step']} → {worst['step']}",
                 "text": f"Only {worst['pct_of_previous_step']:.1f}% of users who reach {prev['step'].lower()} move on to "
                         f"{worst['step'].lower()}. Improving this step would move the most users."}]
    if store and organic:
        insights.append({"title": "The store's own referral links bring the best buyers",
                         "text": f"Users first acquired from shop.googlemerchandisestore.com buy at {store['buyer_rate_pct']:.1f}%, "
                                 f"versus {organic['buyer_rate_pct']:.1f}% for Google organic, even though organic brings "
                                 f"{organic['users'] / store['users']:.0f}x more users."})
    insights += [{"title": "The catalog has a category mapping problem",
                  "text": "The same sweatshirt sits under Apparel in one colour and Uncategorized Items in others, "
                          "so category-level reports undercount Apparel."},
                 {"title": "Channel numbers are directional",
                  "text": f"{hidden_rows} of the {len(sources)} channel rows have their source or medium hidden by Google's "
                          "obfuscation (<Other> or data deleted), so channel comparisons show direction, not exact shares."}]

    return {
        "meta": {"last_run": facts["last_run"] or "see README"},
        "totals": {"days": len(daily),
                   "sessions_distinct": facts["sessions"] or sessions_daily,
                   "conversion_distinct_pct": facts["conversion"] if facts["conversion"] is not None else conv_daily,
                   "checks": len(quality), "marts": 6},
        "daily": daily, "rolling": rolling, "inr": inr, "funnel": funnel,
        "sources": sources, "products": products, "quality": quality, "insights": insights,
    }


def build(results=ROOT / "results", readme=ROOT / "README.md", out=ROOT / "docs" / "index.html"):
    data = collect(Path(results), Path(readme))
    # "</" ni escape chestam — CSV lo "</script>" laanti text unna page break avvakudadu
    payload = json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    html = TEMPLATE.read_text(encoding="utf-8").replace("/*__DATA__*/null", payload)
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(html, encoding="utf-8")
    return out, data


def main():
    ap = argparse.ArgumentParser(description="Build the static GA4 dashboard from results/*.csv")
    ap.add_argument("--results", default=ROOT / "results")
    ap.add_argument("--readme", default=ROOT / "README.md")
    ap.add_argument("--out", default=ROOT / "docs" / "index.html")
    a = ap.parse_args()
    out, data = build(a.results, a.readme, a.out)
    print(f"✅ Dashboard written to {out} ({len(data['daily'])} days, {len(data['products'])} products)")


if __name__ == "__main__":
    main()
