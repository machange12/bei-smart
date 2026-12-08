"""AgriPulse home page: pick your crop and market, get one plain answer, then go do the task."""

import sys
from pathlib import Path

import pandas as pd
import streamlit as st

APP_DIR = Path(__file__).resolve().parent
DATA_DIR = APP_DIR / "data"

if str(APP_DIR) not in sys.path:
    sys.path.insert(0, str(APP_DIR))

from src.ui import SERIES_KEY, inject_css, latest_prices, render_hero, sidebar_brand, sidebar_footer, t  # noqa: E402
from src.units import crop_name, fmt_price, month_year, pricetype_name  # noqa: E402

st.set_page_config(page_title="AgriPulse", page_icon="🌾", layout="wide")
inject_css()
sidebar_brand()

LANG = t("en", "sw")
CONF_SW = {"high": "juu", "medium": "wastani", "low": "chini"}


@st.cache_data
def load_forecasts() -> pd.DataFrame:
    """One row per series and month: the CSV repeats each month once per horizon (3/6/12)."""
    f = pd.read_csv(DATA_DIR / "production_forecasts.csv", parse_dates=["forecast_date"])
    return f.sort_values("horizon_months").drop_duplicates(SERIES_KEY + ["forecast_date"]).sort_values("forecast_date")


@st.cache_data
def load_anomalies() -> pd.DataFrame:
    return pd.read_csv(DATA_DIR / "price_anomalies.csv", parse_dates=["latest_date"])


forecasts = load_forecasts()
anomalies = load_anomalies()

render_hero()

# --- Your crop, your market: one sentence answer. Choice lives in the URL so a bookmark/shared link keeps it. ---
st.subheader(t("Your crop today", "Zao lako leo"))
crops = sorted(forecasts["commodity"].unique())
qp = st.query_params
c1, c2 = st.columns(2)
crop = c1.selectbox(t("Crop", "Zao"), crops, index=crops.index(qp.get("crop", "Maize")) if qp.get("crop", "Maize") in crops else 0,
                    format_func=lambda c: crop_name(c, LANG))
markets = sorted(forecasts.loc[forecasts["commodity"] == crop, "market"].unique())
want = qp.get("market", "Eldoret")
market = c2.selectbox(t("Market", "Soko"), markets, index=markets.index(want) if want in markets else 0)
st.query_params.update(crop=crop, market=market)
st.session_state.update(my_crop=crop, my_market=market)  # Fair price and Sell start here

series = forecasts[(forecasts["commodity"] == crop) & (forecasts["market"] == market)]
# Farmers sell wholesale; fall back to retail where that's the only price we track.
pricetype = "Wholesale" if (series["pricetype"] == "Wholesale").any() else series["pricetype"].iloc[0]
series = series[series["pricetype"] == pricetype]
key = (crop, market, pricetype)
last = latest_prices().set_index(SERIES_KEY)
status_row = anomalies.set_index(SERIES_KEY)

if key not in last.index:
    st.info(t("No recent price for this market yet.", "Bado hakuna bei ya karibuni kwa soko hili."))
else:
    price, as_of = last.loc[key, "price_per_kg"], last.loc[key, "date"]
    name, kind, shown = crop_name(crop, LANG), pricetype_name(pricetype, LANG).lower(), fmt_price(price, crop, LANG)
    lines = [t(f"**{name} in {market}** ({kind}): **{shown}**, {month_year(as_of)} price.",
               f"**{name}, {market}** ({kind}): **{shown}**, bei ya {month_year(as_of, 'sw')}.")]

    # Expected direction ~3 months out, from forecasts still in the future.
    future = series[series["forecast_date"] > pd.Timestamp.today()]
    change, conf = 0.0, "low"
    if not future.empty:
        target = future.iloc[min(2, len(future) - 1)]
        change, conf = (target["forecast_price_kes"] / price - 1) * 100, target["confidence"]
        span = (target["forecast_date"].year - as_of.year) * 12 + target["forecast_date"].month - as_of.month
        conf_txt = t(f"{conf} confidence", f"uhakika: {CONF_SW.get(conf, conf)}")
        # the last price can be months old, so say how far the change spans
        when = month_year(target["forecast_date"], LANG) + t(f", {span} months after that price", f", miezi {span} baada ya bei hiyo")
        if change >= 3:
            lines.append(t(f"Expected to rise about {change:.0f}% by {when} ({conf_txt}).",
                           f"Inatarajiwa kupanda takriban {change:.0f}% kufikia {when} ({conf_txt})."))
        elif change <= -3:
            lines.append(t(f"Expected to fall about {-change:.0f}% by {when} ({conf_txt}).",
                           f"Inatarajiwa kushuka takriban {-change:.0f}% kufikia {when} ({conf_txt})."))
        else:
            lines.append(t(f"Expected to stay about the same until {when} ({conf_txt}).",
                           f"Inatarajiwa kubaki karibu sawa hadi {when} ({conf_txt})."))

    status = status_row.loc[key, "status"] if key in status_row.index else None
    if status == "SPIKE":
        lines.append(t("Right now the price is **unusually high** for this market.",
                       "Kwa sasa bei iko **juu isivyo kawaida** kwa soko hili."))
        advice = t("sell now: high prices like this usually don't last.",
                   "uza sasa: bei za juu kama hizi kwa kawaida hazidumu.")
    elif status == "CRASH":
        lines.append(t("Right now the price is **unusually low** for this market.",
                       "Kwa sasa bei iko **chini isivyo kawaida** kwa soko hili."))
        advice = t("wait if you can: prices are unusually low.", "subiri ukiweza: bei iko chini isivyo kawaida.")
    elif change >= 5 and conf in ("high", "medium"):
        advice = t("wait if you can store it safely: prices are expected to rise.",
                   "subiri kama unaweza kuhifadhi salama: bei inatarajiwa kupanda.")
    elif change <= -5 and conf in ("high", "medium"):
        advice = t("sell now: prices are expected to fall.", "uza sasa: bei inatarajiwa kushuka.")
    else:
        advice = t("no strong signal either way, sell when it suits you.",
                   "hakuna ishara kubwa, uza wakati unaokufaa.")
    lines.append(t(f"**Advice:** {advice}", f"**Ushauri:** {advice}"))

    with st.container(border=True, key="card_answer"):
        st.markdown(" ".join(lines))
        st.caption(t("Forecasts show the expected direction, not sudden spikes: no model sees droughts or "
                     "policy shocks coming. Sign up for alerts to hear when prices jump.",
                     "Utabiri unaonyesha mwelekeo unaotarajiwa, si kupanda ghafla: hakuna modeli inayoona "
                     "ukame au mabadiliko ya sera mapema. Jiandikishe kupata tahadhari bei zinapopanda."))

st.subheader(t("What do you want to do?", "Unataka kufanya nini?"))
links = [("pages/3_Fair_Price.py", t("⚖️ Is this a fair price?", "⚖️ Je, bei hii ni ya haki?")),
         ("pages/6_Sell.py", t("🚚 Where to sell for the most", "🚚 Wapi pa kuuza kwa bei bora")),
         ("pages/2_Alerts.py", t("🔔 Get price alerts by SMS", "🔔 Pata tahadhari za bei kwa SMS"))]
for col, (page, label) in zip(st.columns(len(links)), links):
    col.page_link(page, label=label, width="stretch")
st.page_link("pages/7_About.py", label=t("About AgriPulse & how accurate it is →", "Kuhusu AgriPulse na usahihi wake →"), width="stretch")

sidebar_footer()
