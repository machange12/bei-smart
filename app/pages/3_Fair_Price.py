"""Is this a fair price? A buyer's offer against the recent normal range in that market."""

import sys
from pathlib import Path

import pandas as pd
import streamlit as st

APP_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = APP_DIR / "data"

if str(APP_DIR) not in sys.path:
    sys.path.insert(0, str(APP_DIR))

from src.ui import inject_css, sidebar_brand, sidebar_footer, t  # noqa: E402
from src.units import PER_HEAD, bag_kg, crop_group, crop_name, fmt_price, month_year  # noqa: E402

st.set_page_config(page_title="Fair price | AgriPulse", page_icon="⚖️", layout="wide")
inject_css()
sidebar_brand()
lang = t("en", "sw")


@st.cache_data(ttl="6h")
def load() -> pd.DataFrame:
    df = pd.read_csv(DATA_DIR / "price_anomalies.csv", parse_dates=["latest_date"])
    df = df[df["pricetype"].isin(["Wholesale", "Retail"])]
    return df.assign(crop=df["commodity"].map(crop_group))


df = load()
st.title(t("Is this a fair price?", "Je, bei hii ni ya haki?"))
st.markdown(t("Tell us what a buyer is offering. We compare it with recent prices in that market.",
              "Tuambie bei unayopewa na mnunuzi. Tunailinganisha na bei za hivi karibuni katika soko hilo."))

crops = sorted(df["crop"].unique(), key=lambda c: crop_name(c, lang))
c1, c2 = st.columns(2)
mine = crop_group(st.session_state.get("my_crop", "Maize"))  # Home's choice, if any
crop = c1.selectbox(t("Crop", "Zao"), crops, index=crops.index(mine) if mine in crops else 0,
                    format_func=lambda c: crop_name(c, lang))
rows = df[df["crop"] == crop]
markets = sorted(rows["market"].unique())
here = st.session_state.get("my_market")
market = c2.selectbox(t("Market", "Soko"), markets, index=markets.index(here) if here in markets else 0)
rows = rows[rows["market"] == market]

varieties = sorted(rows["commodity"].unique())
commodity = varieties[0]
if len(varieties) > 1:
    commodity = st.selectbox(t("Type", "Aina"), varieties, format_func=lambda c: crop_name(c, lang))
rows = rows[rows["commodity"] == commodity]

SOLD_AS = {"Wholesale": t("Wholesale (to a trader, in bulk)", "Jumla (kwa mfanyabiashara, kwa wingi)"),
           "Retail": t("Retail (to shoppers at the market)", "Rejareja (kwa wanunuzi sokoni)")}
types = [p for p in SOLD_AS if p in set(rows["pricetype"])]
pricetype = st.radio(t("How are you selling?", "Unauzaje?"), types, format_func=SOLD_AS.get, horizontal=True)
row = rows[rows["pricetype"] == pricetype].iloc[0]

bag = bag_kg(commodity)
if commodity in PER_HEAD:
    mult, unit = 1, t("per animal", "kwa kichwa")
elif bag and st.radio(t("The price is", "Bei ni"), ["bag", "kg"], horizontal=True,
                      format_func={"bag": t(f"Per {bag} kg bag", f"Kwa gunia la kilo {bag}"),
                                   "kg": t("Per kg", "Kwa kilo")}.get) == "bag":
    mult, unit = bag, t(f"per {bag} kg bag", f"kwa gunia la kilo {bag}")
else:
    mult, unit = 1, t("per kg", "kwa kilo")

offered = st.number_input(t(f"Price offered (KES {unit})", f"Bei unayopewa (KES {unit})"),
                          min_value=0, value=None, step=50 if mult > 1 else 1, key=f"offer_{mult}",
                          placeholder=t("Type the price", "Andika bei"))

low, high = row["normal_low"] * mult, row["normal_high"] * mult
if offered:
    if offered < low:
        st.error("### " + t(f"Below normal — ask for at least KES {low:,.0f} {unit}",
                            f"Chini ya kawaida — omba angalau KES {low:,.0f} {unit}"))
    elif offered > high:
        st.success("### " + t("Above normal — good price to sell", "Juu ya kawaida — bei nzuri ya kuuza"))
    else:
        st.info("### " + t("Fair — this is a normal price", "Ya haki — hii ni bei ya kawaida"))

st.markdown(
    f"#### {t('Recent price in', 'Bei ya hivi karibuni')} {market}: {fmt_price(row['latest_price'], commodity, lang)}\n\n"
    f"#### {t('Normal price', 'Bei ya kawaida')}: KES {low:,.0f} – {high:,.0f} {unit}"
)
st.caption(t(f"Prices from {month_year(row['latest_date'])}. A guide only — prices change week to week.",
             f"Bei za {month_year(row['latest_date'], 'sw')}. Ni mwongozo tu — bei hubadilika kila wiki."))

sidebar_footer()
