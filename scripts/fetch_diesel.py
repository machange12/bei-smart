"""Record this month's Nairobi diesel pump price from EPRA, for the Sell page's transport default.

    python scripts/fetch_diesel.py          # fetch and upsert this month's row
    python scripts/fetch_diesel.py --demo   # self-check, no network

EPRA's pump-prices page carries a "FUEL PRICE INDEX" ticker ("Nairobi AGO 227.76";
AGO = diesel). It has no date on it: prices run from the 15th to the 14th, so the row is
stamped with the month it was fetched. One row per month; re-running replaces it.
"""
from __future__ import annotations

import argparse
import datetime as dt
import pathlib
import re
import sys

import pandas as pd

ROOT = pathlib.Path(__file__).resolve().parents[1]
OUT = ROOT / "app" / "data" / "diesel_pump.csv"
URL = "https://www.epra.go.ke/pump-prices"


def parse(html: str) -> float:
    text = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html))
    m = re.search(r"Nairobi AGO ([\d,]+\.?\d*)", text)
    if not m:
        raise ValueError("Nairobi AGO price not found on the EPRA page (layout changed?)")
    price = float(m.group(1).replace(",", ""))
    if not 50 <= price <= 1000:  # KES per litre; anything else is a parsing accident
        raise ValueError(f"implausible diesel price {price}")
    return price


def upsert(table: pd.DataFrame, month: str, price: float) -> pd.DataFrame:
    row = pd.DataFrame({"month": [month], "diesel_nairobi_ksh_l": [price]})
    return pd.concat([table[table["month"] != month], row]).sort_values("month").reset_index(drop=True)


def main() -> int:
    import requests
    r = requests.get(URL, timeout=60, headers={"User-Agent": "Mozilla/5.0"})
    r.raise_for_status()
    price = parse(r.text)
    month = dt.date.today().strftime("%Y-%m-01")
    old = pd.read_csv(OUT, dtype={"month": str}) if OUT.exists() else pd.DataFrame(columns=["month", "diesel_nairobi_ksh_l"])
    upsert(old, month, price).to_csv(OUT, index=False)
    print(f"[diesel] {month}: Nairobi diesel KES {price}/L -> {OUT.relative_to(ROOT)}")
    return 0


def demo() -> None:
    page = "<div>FUEL PRICE INDEX Mombasa AGO 224.61 &#9632; Nairobi PMS 226.96</div><span>Nairobi AGO</span> 227.76 &#9632;"
    assert parse(page) == 227.76
    for bad in ("<p>no prices</p>", "Nairobi AGO 9.5"):
        try:
            parse(bad)
            raise AssertionError(bad)
        except ValueError:
            pass
    t = upsert(pd.DataFrame({"month": ["2026-11-01"], "diesel_nairobi_ksh_l": [220.0]}), "2026-12-01", 227.76)
    t = upsert(t, "2026-12-01", 228.0)  # same month again replaces, never duplicates
    assert t["month"].tolist() == ["2026-11-01", "2026-12-01"] and t["diesel_nairobi_ksh_l"].iloc[-1] == 228.0
    print("diesel demo ok")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--demo", action="store_true")
    if ap.parse_args().demo:
        demo()
    else:
        sys.exit(main())
