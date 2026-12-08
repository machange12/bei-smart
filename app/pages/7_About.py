"""About & accuracy: what AgriPulse covers, how accurate it is, and what's coming next."""

import sys
from pathlib import Path

import pandas as pd
import streamlit as st

APP_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = APP_DIR / "data"

if str(APP_DIR) not in sys.path:
    sys.path.insert(0, str(APP_DIR))

from src.ui import SERIES_KEY, inject_css, sidebar_brand, sidebar_footer, t  # noqa: E402

st.set_page_config(page_title="About | AgriPulse", page_icon="ℹ️", layout="wide")
inject_css()
sidebar_brand()


@st.cache_data
def load() -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    watchlist = DATA_DIR / "watchlist.csv"
    return (pd.read_csv(DATA_DIR / "production_forecasts.csv"),
            pd.read_csv(DATA_DIR / "price_anomalies.csv"),
            pd.read_csv(DATA_DIR / "validation_archive.csv"),
            pd.read_csv(watchlist) if watchlist.exists() else pd.DataFrame())


forecasts, anomalies, validation_archive, watchlist = load()

st.subheader(t("About & accuracy", "Kuhusu na usahihi"))

live_series = forecasts
if "months_stale" in forecasts.columns:
    live_series = forecasts[forecasts["months_stale"] <= 6]
live_series = live_series.drop_duplicates(SERIES_KEY)

# Median error: the discontinued-series validation archive when it has rows (checked against
# real outcomes); it ships header-only today, so the figure is the live series' own test MAPE.
if not validation_archive.empty:
    median_forecast_error = validation_archive["error_pct"].median()
    error_source = t("measured on discontinued series kept to check the method against real outcomes",
                     "imepimwa kwenye mfululizo uliositishwa uliohifadhiwa kukagua mbinu dhidi ya bei halisi")
else:
    median_forecast_error = live_series["test_mape"].median()
    error_source = t("the median gap between forecast and actual price on 12 held-out months (test MAPE), "
                     "across all live series",
                     "tofauti ya wastani (median) kati ya utabiri na bei halisi kwenye miezi 12 iliyotengwa "
                     "(test MAPE), kwa mfululizo wote hai")

c1, c2, c3, c4 = st.columns(4)
c1.metric(t("Prices forecast", "Bei zinazotabiriwa"), f"{len(live_series):,}")
c2.metric(t("Typical forecast error", "Kosa la kawaida la utabiri"), f"{median_forecast_error:.1f}%")
c3.metric(t("Markets covered", "Masoko"), f"{live_series['market'].nunique():,}")
c4.metric(t("Active price alerts", "Tahadhari za bei"), f"{int((anomalies['status'] != 'NORMAL').sum()):,}",
          help=t("Spikes (unusually high) plus crashes (unusually low)",
                 "Kupanda ghafla (juu isivyo kawaida) pamoja na kuporomoka (chini isivyo kawaida)"))
st.caption(t(f"Typical forecast error is {error_source}.", f"Kosa la kawaida la utabiri ni {error_source}."))

st.divider()
st.markdown(t(
    "AgriPulse forecasts retail and wholesale food prices across Kenya's markets, flags unusual price "
    "spikes and crashes as they happen, and classifies whether a given price is cheap, average, or "
    "expensive relative to local norms. It draws on FEWS NET, WFP, KAMIS, KNBS and climate data to serve "
    "farmers, traders, buyers and policy analysts who need to know where prices are heading.",
    "AgriPulse inatabiri bei za rejareja na jumla za chakula katika masoko ya Kenya, inaonyesha bei "
    "zinapopanda au kushuka isivyo kawaida, na inaeleza kama bei fulani ni nafuu, ya wastani au ghali "
    "ukilinganisha na kawaida ya eneo hilo. Inatumia data ya FEWS NET, WFP, KAMIS, KNBS na hali ya hewa "
    "kuwasaidia wakulima, wafanyabiashara, wanunuzi na wachambuzi wa sera kujua bei zinakoelekea."))
st.caption(t("Forecasts show the expected direction of prices. They do not predict sudden spikes: "
             "a backtest showed spikes come from shocks the models can't see ahead.",
             "Utabiri unaonyesha mwelekeo unaotarajiwa wa bei. Hautabiri kupanda ghafla: majaribio "
             "yalionyesha kupanda ghafla hutokana na mishtuko ambayo modeli haziwezi kuona mapema."))

st.divider()
st.subheader(t("Regional coverage", "Maeneo yanayohudumiwa"))
if "region" in live_series.columns:
    region, markets, n, err = (t("Region", "Eneo"), t("Markets", "Masoko"), t("Series", "Mfululizo"),
                               t("Median error (%)", "Kosa la wastani (%)"))
    coverage = (
        live_series.groupby("region")
        .agg(markets=("market", "nunique"), series=("commodity", "count"), median_error=("test_mape", "median"))
        .reset_index()
        .rename(columns={"region": region, "markets": markets, "series": n, "median_error": err})
        .sort_values(n, ascending=False)
    )
    coverage[err] = coverage[err].round(1)
    st.dataframe(coverage, width="stretch", hide_index=True)
else:
    st.caption(t("Regional breakdown unavailable: no region column in the forecast export.",
                 "Mgawanyo wa maeneo haupatikani: hakuna safu ya eneo kwenye data ya utabiri."))

# --- Coming soon (was its own page) ---
st.divider()
st.subheader(t("Coming soon", "Inakuja hivi karibuni"))
st.info(t(
    "We only forecast a series with at least **36 months** of prices and **fewer than 25% of months "
    "missing**. The series below are still reporting every month and will pass both rules within a year. "
    "When one passes, the monthly refresh models it, and it goes live if its error on 12 held-out months "
    "is 25% or less.",
    "Tunatabiri mfululizo wenye angalau **miezi 36** ya bei na **chini ya 25% ya miezi iliyokosekana**. "
    "Mifululizo iliyo hapa chini bado inaripoti kila mwezi na itatimiza masharti yote ndani ya mwaka mmoja. "
    "Ukitimiza, usasishaji wa kila mwezi huutengenezea modeli, na huanza kutumika kama kosa lake kwenye "
    "miezi 12 iliyotengwa ni 25% au chini."))
if watchlist.empty:
    st.success(t("Nothing is waiting: every series still reporting has already passed the data rules.",
                 "Hakuna kinachosubiri: kila mfululizo unaoripoti tayari umetimiza masharti ya data."))
else:
    st.caption(t(f"{len(watchlist):,} series waiting, {int((watchlist['months_to_go'] <= 3).sum()):,} "
                 f"ready within 3 months, across {watchlist['market'].nunique():,} markets.",
                 f"Mifululizo {len(watchlist):,} inasubiri, {int((watchlist['months_to_go'] <= 3).sum()):,} "
                 f"itakuwa tayari ndani ya miezi 3, katika masoko {watchlist['market'].nunique():,}."))
    st.dataframe(
        watchlist[["commodity", "market", "pricetype", "region", "months_to_go", "eligible_from"]],
        hide_index=True, width="stretch",
        column_config={
            "commodity": t("Commodity", "Bidhaa"),
            "market": t("Market", "Soko"),
            "pricetype": t("Price type", "Aina ya bei"),
            "region": t("Region", "Eneo"),
            "months_to_go": st.column_config.ProgressColumn(
                t("Months to go", "Miezi iliyobaki"), min_value=0, max_value=12, format="%d"),
            "eligible_from": t("Eligible from", "Itastahili kuanzia"),
        },
    )
    st.caption(t("Months to go assumes the series keeps reporting every month. A missed month pushes it back.",
                 "Miezi iliyobaki inadhani mfululizo unaendelea kuripoti kila mwezi. Mwezi ukikosekana unarudishwa nyuma."))

sidebar_footer()
