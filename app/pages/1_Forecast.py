"""Forecast page: historical prices + forecast with confidence band.

Selection cascades Region -> Market -> Commodity -> Price type -> Horizon,
each filtered to what the previous choice actually has, so no combination
in the sidebar can ever resolve to an empty result.
"""

import json
import re
import sys
from urllib.parse import urlencode
from pathlib import Path

import pandas as pd
import streamlit as st

APP_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = APP_DIR / "data"

if str(APP_DIR) not in sys.path:
    sys.path.insert(0, str(APP_DIR))

from src.units import unit_label  # noqa: E402
from src.ui import (  # noqa: E402
    confidence_badge,
    forecast_chart,
    inject_css,
    model_provenance_caption,
    month_year,
    sidebar_brand,
    sidebar_footer,
    t,
)

st.set_page_config(page_title="Forecast | AgriPulse", page_icon="📈", layout="wide")
inject_css()
sidebar_brand()


@st.cache_data
def load_forecasts() -> pd.DataFrame:
    return pd.read_csv(DATA_DIR / "production_forecasts.csv", parse_dates=["forecast_date"])


@st.cache_data
def load_historical() -> pd.DataFrame:
    return pd.read_csv(DATA_DIR / "bei_smart_forecasting_chained.csv", parse_dates=["date"])


@st.cache_data
def load_routing() -> dict:
    return json.loads((DATA_DIR / "model_routing.json").read_text())


@st.cache_data(ttl="6h")
def load_weekly() -> pd.DataFrame:
    try:
        return pd.read_csv(DATA_DIR / "kamis_weekly.csv", parse_dates=["week"])
    except (OSError, ValueError):  # optional file: the line below just hides
        return pd.DataFrame(columns=["commodity", "market", "pricetype", "week", "price", "days"])


forecasts_all = load_forecasts()
historical = load_historical()
routing = load_routing()

# The data layer can carry series up to 36 months stale (with confidence
# capped accordingly -- see model_routing.json), but this page only offers
# genuinely current series so a user never has to second-guess freshness.
if "months_stale" in forecasts_all.columns:
    forecasts = forecasts_all[forecasts_all["months_stale"] <= 6]
else:
    forecasts = forecasts_all

st.subheader(t("Price Forecast", "Utabiri wa Bei"))


def seed_from_url(key: str, options: list, param: str) -> None:
    """Keep the widget's current value if still valid; otherwise take the URL
    value when it's a valid option at this cascade level, else the first option.
    A bad or stale shared link therefore degrades to defaults, never crashes."""
    if st.session_state.get(key) not in options:
        wanted = st.query_params.get(param)
        st.session_state[key] = next((o for o in options if str(o) == wanted), options[0])


# Selectors sit in the page, not the sidebar: on a phone the sidebar starts closed
# and visitors never found them. What you grow or buy comes first, then where.
pick_cols = st.columns([3, 3, 2, 2])
scoped = forecasts

commodities = sorted(scoped["commodity"].unique())
seed_from_url("fc_commodity", commodities, "commodity")
commodity = pick_cols[0].selectbox(t("Commodity", "Bidhaa"), commodities, key="fc_commodity")
scoped = scoped[scoped["commodity"] == commodity]

markets = sorted(scoped["market"].unique())
seed_from_url("fc_market", markets, "market")
region_of = scoped.drop_duplicates("market").set_index("market")["region"].to_dict() if "region" in scoped else {}
market = pick_cols[1].selectbox(
    t("Market", "Soko"), markets, key="fc_market",
    format_func=lambda mk: f"{mk} ({region_of[mk]})" if region_of.get(mk) else mk,
)
scoped = scoped[scoped["market"] == market]

pricetypes = sorted(scoped["pricetype"].unique())
seed_from_url("fc_pricetype", pricetypes, "pricetype")
pricetype = pick_cols[2].selectbox(
    t("Price type", "Aina ya bei"), pricetypes, key="fc_pricetype",
    help=t("Wholesale = bulk price traders pay; Retail = what shoppers pay.",
           "Jumla = bei ya wafanyabiashara; Rejareja = bei ya mnunuzi wa kawaida."),
)
scoped = scoped[scoped["pricetype"] == pricetype]

horizons = [int(h) for h in sorted(scoped["horizon_months"].unique())]
seed_from_url("fc_horizon", horizons, "horizon")
horizon = pick_cols[3].radio(t("Months ahead", "Miezi ijayo"), horizons, horizontal=True, key="fc_horizon")

# Mirror the selection into the URL so the address bar is a shareable link.
link_params = {"commodity": commodity, "market": market, "pricetype": pricetype, "horizon": horizon}
st.query_params.from_dict({**{k: str(v) for k, v in link_params.items()}, "lang": st.session_state.lang})

subset = scoped[scoped["horizon_months"] == horizon].sort_values("forecast_date")

if subset.empty:
    st.warning(t("No forecast available for this combination.", "Hakuna utabiri kwa chaguo hili."))
    st.stop()

# Confidence: prefer routing.json, fall back to the CSV's own columns --
# mirrors the API's /forecast reconciliation logic exactly.
key = f"{commodity}|{market}|{pricetype}"
route = routing.get(key)
if route is not None:
    confidence = route["confidence"]
    test_mape = route["test_mape"]
else:
    confidence = subset["confidence"].iloc[0]
    test_mape = subset["test_mape"].iloc[0]

strategy = subset["strategy"].iloc[0]

hist_subset = historical[
    (historical["commodity"] == commodity)
    & (historical["market"] == market)
    & (historical["pricetype"] == pricetype)
].sort_values("date")

last_observed = hist_subset["date"].max()
last_observed_str = month_year(last_observed) if pd.notna(last_observed) else None

metric_cols = st.columns(3)
forecast_at_horizon = subset.iloc[-1]
current_price = hist_subset["price_per_kg"].iloc[-1] if not hist_subset.empty else None
delta = None
if current_price is not None:
    delta = f"{forecast_at_horizon['forecast_price_kes'] - current_price:+,.0f} KES"

metric_cols[0].metric(
    t(f"Forecast in {horizon} months", f"Utabiri baada ya miezi {horizon}"),
    f"KES {forecast_at_horizon['forecast_price_kes']:,.0f}/{unit_label(commodity)}",
    delta=delta,
)
with metric_cols[1]:
    st.markdown(t("**Confidence**", "**Uhakika**"))
    confidence_badge(confidence)
metric_cols[2].metric(
    t("Typical error", "Kosa la kawaida"),
    f"±{test_mape:.1f}%",
    help=t("The average gap between forecast and actual price on 12 months the model never saw. "
           "The shaded band on the chart is the range 8 in 10 actual prices fell inside.",
           "Tofauti ya wastani kati ya utabiri na bei halisi kwa miezi 12 ambayo modeli haikuiona. "
           "Kivuli kwenye chati ni wigo ambao bei 8 kati ya 10 ziliangukia."),
)

model_provenance_caption(strategy, test_mape, last_observed_str)

# Numbers first; the chart (and the Plotly bundle it pulls into the browser) only on request.
if st.toggle(t("Show price chart", "Onyesha chati ya bei"), key="fc_chart"):
    st.plotly_chart(forecast_chart(hist_subset, subset), width="stretch")

# Newest weekly reading, when KAMIS has one from the latest month onwards.
weekly = load_weekly()
weekly = weekly[(weekly["commodity"] == commodity) & (weekly["market"] == market)
                & (weekly["pricetype"] == pricetype)].sort_values("week")
if not weekly.empty and current_price and weekly["week"].iloc[-1] >= last_observed:
    wk = weekly.iloc[-1]
    change = (wk["price"] / current_price - 1) * 100
    st.caption(t(
        f"🗓️ Latest week (from {wk['week']:%d %b %Y}): KES {wk['price']:,.0f}/{unit_label(commodity)}, "
        f"{change:+.0f}% against the {last_observed_str} monthly price · "
        f"KAMIS daily reports, {int(wk['days'])} day{'s' if wk['days'] != 1 else ''}",
        f"🗓️ Wiki ya karibuni (kuanzia {wk['week']:%d/%m/%Y}): KES {wk['price']:,.0f}/{unit_label(commodity)}, "
        f"{change:+.0f}% ukilinganisha na bei ya mwezi {last_observed_str} · "
        f"ripoti za kila siku za KAMIS, siku {int(wk['days'])}",
    ))

export = pd.concat(
    [
        hist_subset[["date", "price_per_kg"]]
        .rename(columns={"price_per_kg": "actual_price_kes"})
        .assign(row_type="history"),
        subset[["forecast_date", "forecast_price_kes", "forecast_lower", "forecast_upper"]]
        .rename(columns={"forecast_date": "date"})
        .assign(row_type="forecast"),
    ]
).assign(commodity=commodity, market=market, pricetype=pricetype, horizon_months=horizon)
slug = re.sub(r"[^a-z0-9]+", "_", f"{commodity} {market} {pricetype} {horizon}m".lower()).strip("_")
dl_col, link_col = st.columns(2)
dl_col.download_button(
    t("⬇️ Download this forecast (CSV)", "⬇️ Pakua utabiri huu (CSV)"),
    export.to_csv(index=False),
    file_name=f"agripulse_forecast_{slug}.csv",
    mime="text/csv",
)
with link_col:
    query = "?" + urlencode(st.query_params.to_dict())
    base = (st.context.url or "").split("?")[0]
    st.caption(t("🔗 Copy link to this forecast", "🔗 Nakili kiungo cha utabiri huu"))
    st.code(base + query, language=None, wrap_lines=True)

sidebar_footer()
