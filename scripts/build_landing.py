"""Write this month's staple prices into the static landing page (docs/index.html).

Reads app/data/price_anomalies.csv (latest price per commodity/market + normal range) and
replaces everything between <!-- PRICES:START --> and <!-- PRICES:END --> with a small
bilingual table: median wholesale price across markets, per 90 kg bag (per head for goats),
and the status in words. Run after rebuild_anomalies.py.  `--demo` runs the self-check.
"""

from __future__ import annotations

import html
import pathlib
import re
import sys

import pandas as pd

ROOT = pathlib.Path(__file__).resolve().parents[1]
ANOMALIES = ROOT / "app" / "data" / "price_anomalies.csv"
PAGE = ROOT / "docs" / "index.html"
FRESH_MONTHS = 2  # same window as send_alerts.FRESH_MONTHS
BAG_KG = 90

# (commodity in the CSV, price type, Kiswahili, English, unit multiplier, unit sw, unit en)
STAPLES = [
    ("Maize", "Wholesale", "Mahindi", "Maize", BAG_KG, "gunia 90 kg", "90 kg bag"),
    ("Beans rosecoco", "Wholesale", "Maharagwe (rosecoco)", "Beans (rosecoco)", BAG_KG, "gunia 90 kg", "90 kg bag"),
    ("Sorghum", "Wholesale", "Mtama", "Sorghum", BAG_KG, "gunia 90 kg", "90 kg bag"),
    ("Finger millet", "Wholesale", "Wimbi", "Finger millet", BAG_KG, "gunia 90 kg", "90 kg bag"),
    ("Green grams", "Wholesale", "Ndengu", "Green grams", BAG_KG, "gunia 90 kg", "90 kg bag"),
    ("Goats", "Retail", "Mbuzi", "Goats", 1, "kichwa", "head"),
]
STATUS = {"SPIKE": ("Juu ya kawaida", "Above normal"), "CRASH": ("Chini ya kawaida", "Below normal"),
          "NORMAL": ("Kawaida", "Normal")}
START, END = "<!-- PRICES:START -->", "<!-- PRICES:END -->"


def bi(sw: str, en: str, tag: str = "span", attrs: str = "") -> str:
    """Element that the page's language toggle switches (Kiswahili shown by default)."""
    sw, en = html.escape(sw), html.escape(en)
    return f'<{tag}{attrs} data-sw="{sw}" data-en="{en}">{sw}</{tag}>'


def rows(anomalies: pd.DataFrame) -> tuple[list[dict], pd.Timestamp]:
    a = anomalies.copy()
    a["latest_date"] = pd.to_datetime(a["latest_date"])
    a = a[a["latest_date"] >= a["latest_date"].max() - pd.DateOffset(months=FRESH_MONTHS)]
    out = []
    for commodity, ptype, sw, en, mult, usw, uen in STAPLES:
        g = a[(a["commodity"] == commodity) & (a["pricetype"] == ptype)]
        if g.empty:
            continue
        counts = g["status"].value_counts()
        status = counts.idxmax()  # what most markets say
        out.append({"sw": sw, "en": en, "price": g["latest_price"].median() * mult, "usw": usw, "uen": uen,
                    "status": status, "n": len(g), "odd": int((g["status"] != "NORMAL").sum()),
                    "month": g["latest_date"].max()})
    month = max((r["month"] for r in out), default=a["latest_date"].max())
    return out, month


def table(out: list[dict], month: pd.Timestamp) -> str:
    if not out:
        return f'{START}\n<p class="mut">{bi("Bei zitakuja na taarifa ya mwezi ujao.", "Prices come with the next monthly update.")}</p>\n{END}'
    body = []
    for r in out:
        ssw, sen = STATUS[r["status"]]
        if r["odd"] and r["status"] == "NORMAL":
            ssw += f" ({r['odd']} kati ya {r['n']} masoko si kawaida)"
            sen += f" ({r['odd']} of {r['n']} markets unusual)"
        else:
            ssw += f" (masoko {r['n']})"
            sen += f" ({r['n']} markets)"
        body.append(f"<tr><td>{bi(r['sw'], r['en'], 'b')}<br>{bi('kwa ' + r['usw'], 'per ' + r['uen'], 'small')}</td>"
                    f'<td class="n">KES {r["price"]:,.0f}</td><td>{bi(ssw, sen)}</td></tr>')
    head = (f"<tr><th>{bi('Zao', 'Crop')}</th><th class=\"n\">{bi('Bei ya wastani', 'Typical price')}</th>"
            f"<th>{bi('Hali', 'Status')}</th></tr>")
    note = bi(f"Bei za jumla (mbuzi: rejareja), wastani wa masoko ya Kenya, hadi {month:%m/%Y}. Sasisho: kila tarehe 5.",
              f"Wholesale prices (goats: retail), median across Kenyan markets, to {month:%b %Y}. Updated on the 5th of each month.",
              "small")
    return f'{START}\n<table>{head}\n' + "\n".join(body) + f'</table>\n<p class="mut">{note}</p>\n{END}'


def fill(page: str, block: str) -> str:
    assert START in page and END in page, "price markers missing from docs/index.html"
    return re.sub(re.escape(START) + ".*?" + re.escape(END), lambda _: block, page, flags=re.S)


def demo() -> None:
    a = pd.DataFrame({
        "commodity": ["Maize", "Maize", "Maize", "Goats", "Maize", "Sorghum"],
        "market": ["Eldoret", "Kitale", "Embu", "Garissa", "Old", "Embu"],
        "pricetype": ["Wholesale", "Wholesale", "Wholesale", "Retail", "Wholesale", "Retail"],
        "latest_date": ["2026-10-01", "2026-10-01", "2026-09-01", "2026-09-01", "2025-01-01", "2026-10-01"],
        "latest_price": [40.0, 50.0, 60.0, 6500.0, 999.0, 70.0],
        "status": ["NORMAL", "SPIKE", "NORMAL", "CRASH", "SPIKE", "NORMAL"],
    })
    out, month = rows(a)
    assert [r["en"] for r in out] == ["Maize", "Goats"], out  # stale row and retail sorghum dropped
    assert out[0]["price"] == 50.0 * BAG_KG and out[0]["n"] == 3 and out[0]["odd"] == 1
    assert out[1]["price"] == 6500 and out[1]["status"] == "CRASH"
    block = table(out, month)
    assert "KES 4,500" in block and "KES 6,500" in block and "Oct 2026" in block and "1 of 3 markets unusual" in block
    page = fill(f"<p>a</p>{START}old{END}<p>b</p>", block)
    assert page.startswith("<p>a</p>") and page.endswith("<p>b</p>") and "old" not in page
    assert fill(page, block) == page  # idempotent
    assert "No prices" not in table([], month) and "next monthly update" in table([], month)
    print("build_landing demo ok")


def main() -> None:
    if "--demo" in sys.argv:
        return demo()
    out, month = rows(pd.read_csv(ANOMALIES))
    PAGE.write_text(fill(PAGE.read_text(encoding="utf-8"), table(out, month)), encoding="utf-8", newline="\n")
    print(f"docs/index.html: {len(out)} staples, data to {month:%b %Y}")


if __name__ == "__main__":
    main()
