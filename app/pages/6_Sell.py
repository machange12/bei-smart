"""Where to sell: wholesale prices in other markets, net of an adjustable transport cost."""

import sys
from pathlib import Path

import pandas as pd
import streamlit as st

APP_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = APP_DIR / "data"

if str(APP_DIR) not in sys.path:
    sys.path.insert(0, str(APP_DIR))

from src.sell import FUEL_SHARE, VEHICLES, diesel_rate, latest_diesel, live_wholesale, market_coords, options  # noqa: E402
from src.ui import inject_css, sidebar_brand, sidebar_footer, t  # noqa: E402
from src.units import bag_kg, crop_name, fmt_price, month_year  # noqa: E402

st.set_page_config(page_title="Where to sell | AgriPulse", page_icon="🚚", layout="wide")
inject_css()
sidebar_brand()
lang = t("en", "sw")


@st.cache_data(ttl="6h")
def load() -> tuple[pd.DataFrame, pd.DataFrame]:
    history = pd.read_csv(
        DATA_DIR / "bei_smart_forecasting_chained.csv", parse_dates=["date"],
        usecols=["commodity", "market", "pricetype", "date", "price_per_kg", "admin1", "latitude", "longitude"],
    )
    coords = market_coords(history)
    prices = live_wholesale(history)
    return prices[prices["market"].isin(coords["market"])], coords


prices, coords = load()
st.subheader(t("Where to sell", "Wapi pa kuuza"))

counts = prices.groupby("commodity")["market"].nunique()
commodities = sorted(counts[counts >= 2].index, key=lambda c: crop_name(c, lang))
if not commodities:
    st.info(t("No crop has current wholesale prices in two or more markets right now.",
              "Hakuna zao lenye bei za jumla za sasa katika masoko mawili au zaidi kwa sasa."))
    st.stop()

c1, c2 = st.columns(2)
commodity = c1.selectbox(t("Crop", "Zao"), commodities, format_func=lambda c: crop_name(c, lang),
                         index=commodities.index(st.session_state.get("my_crop", "Maize"))
                         if st.session_state.get("my_crop", "Maize") in commodities
                         else commodities.index("Maize") if "Maize" in commodities else 0)
here = prices[prices["commodity"] == commodity]
markets = sorted(here["market"])
mine = st.session_state.get("my_market")
origin = c2.selectbox(t("Your nearest market", "Soko lililo karibu nawe"), markets,
                      index=markets.index(mine) if mine in markets else 0)

# Bagged crops are counted in bags, everything else in kg; sell.py works per kg throughout.
bag = bag_kg(commodity)
unit_kg = bag or 1
unit = t(f"{bag} kg bag", f"gunia la kilo {bag}") if bag else t("kg", "kilo")
vehicle = st.segmented_control(
    t("Vehicle", "Gari"), ["lorry", "canter"], default="lorry", key="vehicle",
    format_func=lambda v: t("Lorry (about 10 t)", "Lori (takriban tani 10)") if v == "lorry"
    else t("Canter / pickup (about 3 t)", "Canter / pick-up (takriban tani 3)"),
) or "lorry"
c3, c4 = st.columns(2)
qty = c3.number_input(t(f"How much to sell ({'bags' if bag else 'kg'})", f"Kiasi cha kuuza ({'magunia' if bag else 'kilo'})"),
                      min_value=1, value=10 if bag else 900, step=1 if bag else 90, key=f"qty_{unit_kg}")
diesel = latest_diesel()
litres, payload = VEHICLES[vehicle]
rate = diesel_rate(None if diesel is None else diesel["diesel_nairobi_ksh_l"], vehicle)
fuel_note = ("" if diesel is None else
             t(f" Worked out from diesel at KES {diesel['diesel_nairobi_ksh_l']:,.0f}/L (Nairobi, "
               f"{month_year(diesel['month'])}, EPRA): about {litres} L per 100 km carrying {payload:,} kg, "
               f"coming back half-loaded, with fuel about {FUEL_SHARE:.0%} of the trip cost.",
               f" Imekokotolewa kutoka bei ya dizeli KES {diesel['diesel_nairobi_ksh_l']:,.0f} kwa lita (Nairobi, "
               f"{month_year(diesel['month'], 'sw')}, EPRA): takriban lita {litres} kila km 100 ikibeba kilo "
               f"{payload:,}, ikirudi na nusu mzigo, na mafuta yakiwa takriban {FUEL_SHARE:.0%} ya gharama ya safari."))
per_unit = c4.number_input(
    t(f"Transport cost (KES per {unit} for every 100 km)", f"Gharama ya usafiri (KES kwa {unit} kila km 100)"),
    min_value=0 if bag else 0.0, value=round(rate * unit_kg) if bag else round(rate, 2),
    step=10 if bag else 0.1, key=f"rate_{unit_kg}_{vehicle}",
    help=t("An estimate, not a quote; use more for rough roads. Change it if you have a transporter's price.",
           "Makadirio tu, si bei kamili; weka zaidi kwa barabara mbaya. Badilisha ukiwa na bei ya msafirishaji.")
    + fuel_note,
)
kg = qty * unit_kg

ranked = options(here, coords, origin, per_unit / unit_kg)
local = ranked[ranked["market"] == origin].iloc[0]
best = ranked.iloc[0]

st.markdown(f"**{t('Price in', 'Bei')} {origin}:** {fmt_price(local['price_per_kg'], commodity, lang)} "
            f"· {t('wholesale', 'jumla')}, {month_year(local['date'], lang)}")
if best["market"] == origin:
    st.success(t(f"Sell in {origin}: no other market pays enough to cover transport at this rate.",
                 f"Uza {origin}: hakuna soko lingine linalolipa vya kutosha kugharamia usafiri kwa kiwango hiki."))
else:
    st.success(t(f"Best: {best['market']} ({best['km']:,.0f} km) — about KES {best['net_gain'] * kg:,.0f} "
                 f"more for your load after transport.",
                 f"Bora: {best['market']} (km {best['km']:,.0f}) — takriban KES {best['net_gain'] * kg:,.0f} "
                 f"zaidi kwa mzigo wako baada ya usafiri."))

st.caption(t(f"Top markets, price per {unit}", f"Masoko bora, bei kwa {unit}"))
for col, (_, r) in zip(st.columns(3), ranked.head(3).iterrows()):
    col.metric(
        f"{r['market']} · {r['km']:,.0f} km",
        f"KES {r['price_per_kg'] * unit_kg:,.0f}",
        t(f"{r['net_gain'] * unit_kg:+,.0f} after transport",
          f"{r['net_gain'] * unit_kg:+,.0f} baada ya usafiri"),
        help=f"KES {r['price_per_kg']:,.0f}/kg",
    )

with st.expander(t("All markets", "Masoko yote")):
    table = ranked.assign(
        market=ranked["market"] + ranked["approx"].map({True: " ~", False: ""}),
        date=ranked["date"].map(lambda d: month_year(d, lang)),
        price=ranked["price_per_kg"] * unit_kg,
        transport=ranked["transport"] * unit_kg,
        gain=ranked["net_gain"] * unit_kg,
        total=ranked["net_gain"] * kg,
    )[["market", "price", "price_per_kg", "date", "km", "transport", "gain", "total"]]
    st.dataframe(
        table, width="stretch", hide_index=True,
        column_config={
            "market": t("Market", "Soko"),
            "price": st.column_config.NumberColumn(t(f"Price (KES / {unit})", f"Bei (KES / {unit})"), format="%,.0f"),
            "price_per_kg": st.column_config.NumberColumn(t("Price (KES/kg)", "Bei (KES kwa kilo)"), format="%,.0f"),
            "date": t("Price as of", "Bei ya"),
            "km": st.column_config.NumberColumn(t("Distance (km)", "Umbali (km)"), format="%,.0f"),
            "transport": st.column_config.NumberColumn(t(f"Transport (KES / {unit})", f"Usafiri (KES / {unit})"),
                                                       format="%,.0f"),
            "gain": st.column_config.NumberColumn(t(f"Extra vs selling locally (KES / {unit})",
                                                    f"Ziada ukilinganisha na kuuza hapa (KES / {unit})"),
                                                  format="%+,.0f"),
            "total": st.column_config.NumberColumn(t("Extra on your load (KES)", "Ziada kwa mzigo wako (KES)"),
                                                   format="%+,.0f"),
        },
    )
st.caption(t(
    "Prices are the latest monthly wholesale prices, not offers: confirm with a buyer before you load. "
    "Distance is the straight line x 1.3. Markets marked ~ are placed at the centre of their county, so their "
    "distances can be off by tens of km. Transport is your estimate; it leaves out cess, loading and losses.",
    "Bei ni za jumla za mwezi uliopita, si ofa: thibitisha na mnunuzi kabla ya kupakia. Umbali ni mstari "
    "ulionyooka x 1.3. Masoko yenye ~ yamewekwa katikati ya kaunti yao, hivyo umbali unaweza kukosea kwa km "
    "kadhaa. Usafiri ni makadirio yako; haujumuishi ushuru (cess), upakiaji wala hasara njiani.",
))

sidebar_footer()
