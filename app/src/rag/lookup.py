"""Deterministic dataframe lookups for AgriPulse RAG.

No LLM calls and no embeddings live in this module. Every number returned
here comes straight from a CSV/JSON filter. Forecast rows for different
markets are near-identical in text ("Maize, Nairobi, Wholesale, 24.62 KES/kg"
vs "Maize, Nakuru, Wholesale, 22.10 KES/kg") and embed too similarly for
vector search to reliably pick the right one — so entity extraction plus
exact dataframe filtering is the only path to a numeric answer.
"""

from __future__ import annotations

import re
from pathlib import Path

import pandas as pd
from rapidfuzz import fuzz

DATA_DIR = Path(__file__).resolve().parent.parent.parent / "data"

FUZZY_THRESHOLD = 85

# ---------------------------------------------------------------------------
# Static vocabularies
# ---------------------------------------------------------------------------

SWAHILI_COMMODITY_MAP = {
    "mahindi": "Maize",
    # generic Swahili "beans" -- routes to the larger of the two covered
    # bean series since plain "Beans" no longer exists post-rebuild.
    "maharagwe": "Beans (mixed)",
    "mtama": "Sorghum",
    "unga": "Maize meal",
    "viazi": "Potatoes (Irish)",  # exact name as monitored in alerts/volatility
    "mbuzi": "Goats",  # priced per animal (src/units.py)
    "mkate": "Bread",
}

# Major Kenyan counties/towns that this system does NOT cover. Listing them
# explicitly means a real, well-known place (Kiambu) is reported as "not
# covered" rather than silently fuzzy-matching to some unrelated market that
# happens to share a few letters.
#
# Updated after the FEWS-primary rebuild: Baringo, Bomet, Busia, Garissa,
# Kajiado, Kiambu, Kilifi, Laikipia, Lamu, Migori, Narok, Nyeri, Samburu,
# Siaya, Taita Taveta, Tharaka Nithi and Turkana moved to COVERED_MARKETS
# and were removed from this list. The remainder are still genuinely
# uncovered by exact market name, even where a same-county town (e.g.
# Butere/Mumias in Kakamega County) is now covered.
KNOWN_UNCOVERED_MARKETS = [
    "Kakamega", "Bungoma", "Machakos", "Kericho", "Kisii", "Murang'a",
    "Embu", "Homa Bay", "Kwale", "Nyandarua", "Kirinyaga",
    "West Pokot", "Trans Nzoia", "Nandi", "Vihiga",
]

# Colloquial short forms that fuzzy matching alone can't bridge -- e.g.
# "nakuru" vs "Nakuru Town" scores 71 (below the 85 threshold), so a plain
# fuzzy match would incorrectly report Nakuru as uncovered even though
# it is. Checked as a direct word match before fuzzy matching runs.
MARKET_ALIASES = {
    "nakuru": "Nakuru Town",
    "machakos": "Machakos Town",
    "embu": "Embu-Mbeere",
}

# A handful of well-known commodities this system does not model. Not
# exhaustive -- just enough that "rice" resolves to a name we can report as
# uncovered, rather than falling through as an unrecognised token.
KNOWN_UNCOVERED_COMMODITIES = ["Rice", "Potatoes", "Wheat flour", "Sugar", "Milk"]

_PRICETYPE_KEYWORDS = {
    "wholesale": "Wholesale",
    "jumla": "Wholesale",
    "retail": "Retail",
    "reja": "Retail",  # matches "reja" and "reja-reja"
}

_WORD_RE = re.compile(r"[A-Za-z']+")


# ---------------------------------------------------------------------------
# Data loading (once, at import time)
# ---------------------------------------------------------------------------


def _load():
    forecasts = pd.read_csv(
        DATA_DIR / "production_forecasts.csv", parse_dates=["forecast_date"]
    )
    anomalies = pd.read_csv(DATA_DIR / "price_anomalies.csv", parse_dates=["latest_date"])
    volatility = pd.read_csv(DATA_DIR / "market_volatility.csv")
    model_metrics = pd.read_csv(DATA_DIR / "model_metrics.csv")
    historical_full = pd.read_csv(
        DATA_DIR / "bei_smart_forecasting_chained.csv", parse_dates=["date"]
    )
    market_region_map = (
        historical_full.dropna(subset=["admin1"])
        .drop_duplicates(subset=["market"])
        .set_index("market")["admin1"]
        .to_dict()
    )
    return forecasts, anomalies, volatility, model_metrics, historical_full, market_region_map


FORECASTS, ANOMALIES, VOLATILITY, MODEL_METRICS, HISTORICAL, MARKET_REGION_MAP = _load()
HISTORICAL_MAX_DATE = HISTORICAL["date"].max()

COVERED_MARKETS = sorted(FORECASTS["market"].unique().tolist())
COVERED_COMMODITIES = sorted(FORECASTS["commodity"].unique().tolist())

# Anomaly/volatility monitoring covers a broader set of markets than the
# deployed-forecast set above -- e.g. Kawangware has an active price alert
# but no forecast model. Alert-related lookups must be checked against this
# wider set, not COVERED_MARKETS, or a genuine alert gets reported as an
# unrecognised market.
ALERT_MARKETS = sorted(set(ANOMALIES["market"].unique()) | set(VOLATILITY["market"].unique()))
ALERT_COMMODITIES = sorted(set(ANOMALIES["commodity"].unique()) | set(VOLATILITY["commodity"].unique()))

_ALL_MARKET_CHOICES = sorted(set(COVERED_MARKETS) | set(ALERT_MARKETS) | set(KNOWN_UNCOVERED_MARKETS))
_ALL_COMMODITY_CHOICES = sorted(
    set(COVERED_COMMODITIES) | set(ALERT_COMMODITIES) | set(KNOWN_UNCOVERED_COMMODITIES)
)

# Unreliable series: present in model_metrics.csv but failed the 25% MAPE
# reliability threshold, so they are not served as live forecasts.
_UNRELIABLE = MODEL_METRICS[MODEL_METRICS["reliable"] == False]  # noqa: E712


# ---------------------------------------------------------------------------
# Fuzzy matching helpers
# ---------------------------------------------------------------------------


def _windows(text: str, max_len: int = 3) -> list[str]:
    """3-, 2- and 1-word sliding windows over the words in `text`, longest
    first. Longest-first ordering matters: "maize meal" and "Maize" can
    both score a tied 100 against their respective choices, and checking
    the more specific multi-word phrase first means the tie-break below
    (strict `>`) keeps the more specific match instead of the shorter one."""
    words = _WORD_RE.findall(text)
    out = []
    for size in range(max_len, 0, -1):
        for i in range(len(words) - size + 1):
            out.append(" ".join(words[i : i + size]))
    return out


# Common domain words that must never themselves be scored as entity
# candidates, however high they happen to rank against some real market or
# commodity name. Found via a real bug: "price" scores 88.9 against "Rice"
# with plain fuzz.ratio -- comfortably over the 85 threshold -- so almost
# any question ("what is the price forecast?") silently misread as a
# question about rice. These are structural words in this domain, not
# something a question would ever be *naming* as the entity itself.
_STOPWORDS = {
    "price", "prices", "priced", "pricing", "cost", "costs", "costing",
    "market", "markets", "forecast", "forecasts",
    # "what" scores 88.9 against "Wheat", so every "what ..." question used to be about wheat
    "what", "whats", "that",
}


def _best_fuzzy_match(text: str, choices: list[str], threshold: int = FUZZY_THRESHOLD):
    """Return (matched_choice, score) for the best window-vs-choice match, or (None, 0)."""
    best_choice, best_score = None, 0
    for window in _windows(text):
        if window.lower() in _STOPWORDS:
            continue
        for choice in choices:
            score = fuzz.ratio(window.lower(), choice.lower())
            if score > best_score:
                best_score, best_choice = score, choice
    if best_score >= threshold:
        return best_choice, best_score
    return None, best_score


# ---------------------------------------------------------------------------
# Entity extraction
# ---------------------------------------------------------------------------


def _extract_commodity(question: str) -> str | None:
    lower = question.lower()
    for word in _WORD_RE.findall(lower):
        if word in SWAHILI_COMMODITY_MAP:
            return SWAHILI_COMMODITY_MAP[word]
    match, _ = _best_fuzzy_match(question, _ALL_COMMODITY_CHOICES)
    return match


def _extract_market(question: str) -> str | None:
    # Aliases are added as extra fuzzy-matchable choices (not just an exact
    # word check) so a typo on the colloquial form -- "Nakru" for Nakuru --
    # still resolves, the same way typos on official names do.
    match, _ = _best_fuzzy_match(question, _ALL_MARKET_CHOICES + list(MARKET_ALIASES.keys()))
    if match is not None:
        return MARKET_ALIASES.get(match.lower(), match)
    return None


def _extract_pricetype(question: str) -> str | None:
    lower = question.lower()
    for keyword, canonical in _PRICETYPE_KEYWORDS.items():
        if keyword in lower:
            return canonical
    return None


def _extract_horizon(question: str) -> int:
    lower = question.lower()
    if "miezi sita" in lower or "six month" in lower or "6 month" in lower:
        return 6
    if "mwaka ujao" in lower or "next year" in lower or re.search(r"\b12\s*month", lower):
        return 12
    if "mwezi ujao" in lower or "next month" in lower or re.search(r"\b3\s*month", lower):
        return 3
    if re.search(r"\byear\b|\bmwaka\b", lower):
        return 12
    return 3


MONTH_NAMES_EN = {
    1: "january", 2: "february", 3: "march", 4: "april", 5: "may", 6: "june",
    7: "july", 8: "august", 9: "september", 10: "october", 11: "november", 12: "december",
}
MONTH_NAMES_SW = {
    1: "januari", 2: "februari", 3: "machi", 4: "aprili", 5: "mei", 6: "juni",
    7: "julai", 8: "agosti", 9: "septemba", 10: "oktoba", 11: "novemba", 12: "desemba",
}
MONTH_LOOKUP = {name: num for num, name in MONTH_NAMES_EN.items()}
MONTH_LOOKUP.update({name: num for num, name in MONTH_NAMES_SW.items()})


def _extract_period(question: str) -> dict:
    """Pull an explicit past period (year and/or month) out of a history
    question. Returns {"year": int|None, "month": int|None}. "Last year" /
    "mwaka jana" and "last month" / "mwezi jana" are resolved relative to
    the most recent date actually in the historical data, not wall-clock
    'today', so they stay meaningful regardless of when this runs."""
    lower = question.lower()
    year, month = None, None

    year_match = re.search(r"\b(1[5-9]\d{2}|20\d{2})\b", lower)
    if year_match:
        year = int(year_match.group(1))

    for name, num in MONTH_LOOKUP.items():
        if name in lower:
            month = num
            break

    if year is None:
        if "last year" in lower or "mwaka jana" in lower or "mwaka uliopita" in lower:
            year = HISTORICAL_MAX_DATE.year - 1
        elif "this year" in lower or "mwaka huu" in lower:
            year = HISTORICAL_MAX_DATE.year

    if month is None and year is None:
        if "last month" in lower or "mwezi jana" in lower or "mwezi uliopita" in lower:
            last_month_date = HISTORICAL_MAX_DATE - pd.DateOffset(months=1)
            year, month = last_month_date.year, last_month_date.month

    return {"year": year, "month": month}


def extract_entities(question: str) -> dict:
    """Pull commodity, market, pricetype, horizon and (for past-price
    questions) an explicit period out of free text.

    Values are the best fuzzy-matched canonical names (which may or may not
    be *covered* -- that classification happens in get_forecast) or None
    when nothing clears the match threshold.
    """
    return {
        "commodity": _extract_commodity(question),
        "market": _extract_market(question),
        "pricetype": _extract_pricetype(question),
        "horizon_months": _extract_horizon(question),
        "period": _extract_period(question),
    }


# ---------------------------------------------------------------------------
# Forecast lookup
# ---------------------------------------------------------------------------


def _available() -> dict:
    return {"commodities": COVERED_COMMODITIES, "markets": COVERED_MARKETS}


def _alert_available() -> dict:
    return {"commodities": ALERT_COMMODITIES, "markets": ALERT_MARKETS}


def _combos_for_market(market: str) -> list[tuple[str, str]]:
    sub = FORECASTS[FORECASTS["market"] == market][["commodity", "pricetype"]]
    return sorted(set(map(tuple, sub.values.tolist())))


def _combos_for_commodity(commodity: str) -> list[tuple[str, str]]:
    sub = FORECASTS[FORECASTS["commodity"] == commodity][["market", "pricetype"]]
    return sorted(set(map(tuple, sub.values.tolist())))


def _pricetypes_for(commodity: str, market: str) -> list[str]:
    sub = FORECASTS[(FORECASTS["commodity"] == commodity) & (FORECASTS["market"] == market)]
    return sorted(sub["pricetype"].unique().tolist())


def _unreliable_row(commodity: str, market: str, pricetype: str | None):
    sub = _UNRELIABLE[(_UNRELIABLE["commodity"] == commodity) & (_UNRELIABLE["market"] == market)]
    if pricetype:
        exact = sub[sub["pricetype"] == pricetype]
        if not exact.empty:
            return exact.iloc[0]
    if not sub.empty:
        return sub.iloc[0]
    return None


def get_forecast(entities: dict) -> dict:
    """Resolve a forecast request to exactly one of five statuses.

    Statuses: found, no_market, no_commodity, no_combination, unreliable.
    Every branch includes `available` (covered commodities/markets) and an
    `alternatives` list so a caller never has to guess what else to try.
    """
    commodity = entities.get("commodity")
    market = entities.get("market")
    pricetype = entities.get("pricetype")
    horizon_months = entities.get("horizon_months") or 3

    available = _available()

    if not market or market not in COVERED_MARKETS:
        known_place = bool(market) and market in KNOWN_UNCOVERED_MARKETS
        return {
            "status": "no_market",
            "message": (
                f"{market} is a real place but is not one of the markets this system covers."
                if known_place
                else f"'{market or 'that market'}' was not recognised as a covered market."
            ),
            "requested": {"commodity": commodity, "market": market, "pricetype": pricetype},
            "alternatives": COVERED_MARKETS,
            "available": available,
        }

    if not commodity or commodity not in COVERED_COMMODITIES:
        return {
            "status": "no_commodity",
            "message": f"'{commodity or 'that commodity'}' is not one of the commodities modelled here.",
            "requested": {"commodity": commodity, "market": market, "pricetype": pricetype},
            "alternatives": COVERED_COMMODITIES,
            "available": available,
        }

    combos = _pricetypes_for(commodity, market)
    if not combos:
        # The chain splits varieties ("Maize" -> "Maize (white)"); fall back to
        # the variety this market tracks. The answer names it, so nothing is hidden.
        variant = next((c for c in COVERED_COMMODITIES
                        if c.startswith(commodity + " (") and _pricetypes_for(c, market)), None)
        if variant:
            commodity, combos = variant, _pricetypes_for(variant, market)
    if pricetype is None:
        # Not specified by the question: default to whichever pricetype
        # this series is actually tracked as.
        resolved_pricetype = combos[0] if combos else None
    elif pricetype in combos:
        resolved_pricetype = pricetype
    else:
        # Explicitly asked for a pricetype this series does not have --
        # this must fall through to no_combination, never silently swap in
        # the pricetype that *is* available.
        resolved_pricetype = None

    if resolved_pricetype and resolved_pricetype in combos:
        rows = FORECASTS[
            (FORECASTS["commodity"] == commodity)
            & (FORECASTS["market"] == market)
            & (FORECASTS["pricetype"] == resolved_pricetype)
            & (FORECASTS["horizon_months"] == horizon_months)
        ]
        if not rows.empty:
            row = rows.iloc[0]
            return {
                "status": "found",
                "commodity": commodity,
                "market": market,
                "region": row["region"],
                "pricetype": resolved_pricetype,
                "pricetype_assumed": pricetype is None,
                "horizon_months": int(row["horizon_months"]),
                "forecast_price_kes": float(row["forecast_price_kes"]),
                "forecast_lower": float(row["forecast_lower"]),
                "forecast_upper": float(row["forecast_upper"]),
                "test_mape": float(row["test_mape"]),
                "confidence": row["confidence"],
                "strategy": row["strategy"],
                "available": available,
            }

    unreliable = _unreliable_row(commodity, market, pricetype)
    if unreliable is not None:
        return {
            "status": "unreliable",
            "message": (
                f"{commodity} in {market} ({unreliable['pricetype']}) was tested but its "
                f"error rate of {unreliable['mape']:.1f}% exceeds the 25% reliability "
                "threshold, so it is not served as a live forecast."
            ),
            "commodity": commodity,
            "market": market,
            "pricetype": unreliable["pricetype"],
            "test_mape": float(unreliable["mape"]),
            "requested": {"commodity": commodity, "market": market, "pricetype": pricetype},
            "alternatives": combos,
            "available": available,
        }

    if combos:
        return {
            "status": "no_combination",
            "message": (
                f"{commodity} in {market} is tracked as {', '.join(combos)}, not "
                f"{pricetype or 'that price type'}."
            ),
            "requested": {"commodity": commodity, "market": market, "pricetype": pricetype},
            "alternatives": combos,
            "available": available,
        }

    return {
        "status": "no_combination",
        "message": f"{commodity} is not tracked in {market} at all.",
        "requested": {"commodity": commodity, "market": market, "pricetype": pricetype},
        "alternatives": {
            "markets_for_commodity": [m for m, _ in _combos_for_commodity(commodity)],
            "commodities_for_market": [c for c, _ in _combos_for_market(market)],
        },
        "available": available,
    }


# ---------------------------------------------------------------------------
# Anomaly / volatility lookups
# ---------------------------------------------------------------------------


def get_anomaly(entities: dict) -> dict:
    commodity = entities.get("commodity")
    market = entities.get("market")
    pricetype = entities.get("pricetype")

    # Checked against ALERT_MARKETS/ALERT_COMMODITIES, not the narrower
    # forecast-deployed COVERED_* sets -- anomaly monitoring runs on more
    # markets and commodities (e.g. Kawangware, Potatoes (Irish)) than are
    # ever served as live forecasts.
    if not market or market not in ALERT_MARKETS:
        return {"status": "no_market", "available": _alert_available()}
    if not commodity or commodity not in ALERT_COMMODITIES:
        return {"status": "no_commodity", "available": _alert_available()}

    sub = ANOMALIES[(ANOMALIES["commodity"] == commodity) & (ANOMALIES["market"] == market)]
    if pricetype:
        narrowed = sub[sub["pricetype"] == pricetype]
        if not narrowed.empty:
            sub = narrowed

    if sub.empty:
        return {
            "status": "no_combination",
            "message": f"{commodity} in {market} is not in the anomaly-monitored set.",
            "available": _available(),
        }

    row = sub.iloc[0]
    return {
        "status": "found",
        "commodity": commodity,
        "market": market,
        "pricetype": row["pricetype"],
        "latest_price": float(row["latest_price"]),
        "normal_low": float(row["normal_low"]),
        "normal_high": float(row["normal_high"]),
        "anomaly_status": row["status"],
        "deviation_pct": float(row["deviation_pct"]),
    }


def list_alerts(entities: dict, n: int = 3) -> dict:
    """Current spikes and crashes, biggest first, narrowed to the commodity and/or
    market when the question names one. For "which prices are spiking?"."""
    active = ANOMALIES[ANOMALIES["status"] != "NORMAL"]
    for col in ("commodity", "market"):
        if entities.get(col):
            active = active[active[col] == entities[col]]
    active = active.sort_values("deviation_pct", ascending=False)
    return {"status": "found" if len(active) else "none", "total": int(len(active)),
            "rows": active.head(n).to_dict("records")}


def get_volatility(entities: dict) -> dict:
    commodity = entities.get("commodity")
    market = entities.get("market")
    pricetype = entities.get("pricetype")

    if not market or market not in ALERT_MARKETS:
        return {"status": "no_market", "available": _alert_available()}
    if not commodity or commodity not in ALERT_COMMODITIES:
        return {"status": "no_commodity", "available": _alert_available()}

    sub = VOLATILITY[(VOLATILITY["commodity"] == commodity) & (VOLATILITY["market"] == market)]
    if pricetype:
        narrowed = sub[sub["pricetype"] == pricetype]
        if not narrowed.empty:
            sub = narrowed

    if sub.empty:
        return {
            "status": "no_combination",
            "message": f"{commodity} in {market} has no volatility data.",
            "available": _available(),
        }

    row = sub.iloc[0]
    return {
        "status": "found",
        "commodity": commodity,
        "market": market,
        "pricetype": row["pricetype"],
        "current_volatility_pct": float(row["current_volatility_pct"]),
        "median_volatility_pct": float(row["median_volatility_pct"]),
        "trend": row["trend"],
    }


# ---------------------------------------------------------------------------
# Comparison lookup
# ---------------------------------------------------------------------------


def get_price_extreme(
    commodity: str | None,
    region: str | None = None,
    direction: str = "cheapest",
    horizon_months: int = 3,
) -> dict:
    """Return the cheapest (direction='cheapest') or most expensive
    (direction='expensive') market for a commodity, plus the full ranking."""
    if not commodity or commodity not in COVERED_COMMODITIES:
        return {"status": "no_commodity", "available": _available()}

    sub = FORECASTS[
        (FORECASTS["commodity"] == commodity) & (FORECASTS["horizon_months"] == horizon_months)
    ]
    if region:
        sub = sub[sub["region"] == region]

    if sub.empty:
        return {
            "status": "no_combination",
            "message": f"No markets found for {commodity}" + (f" in {region}" if region else ""),
            "available": _available(),
        }

    ascending = direction != "expensive"
    ranked = sub.sort_values("forecast_price_kes", ascending=ascending)[
        ["market", "region", "pricetype", "forecast_price_kes", "confidence", "test_mape"]
    ].to_dict("records")

    extreme = ranked[0]
    return {
        "status": "found",
        "commodity": commodity,
        "direction": direction,
        "extreme_market": extreme["market"],
        "extreme_price_kes": float(extreme["forecast_price_kes"]),
        "extreme_pricetype": extreme["pricetype"],
        "confidence": extreme["confidence"],
        "test_mape": float(extreme["test_mape"]),
        "ranked_markets": ranked,
    }


# ---------------------------------------------------------------------------
# Historical (past) price lookup -- separate from get_forecast, which only
# ever reads production_forecasts.csv (future). This reads the actual
# observed price series in bei_smart_forecasting_chained.csv.
# ---------------------------------------------------------------------------


def get_historical_price(entities: dict) -> dict:
    """Return an actually-observed past price: for an explicit year/month
    if the question named one, otherwise the most recent observation."""
    commodity = entities.get("commodity")
    market = entities.get("market")
    pricetype = entities.get("pricetype")
    period = entities.get("period") or {}
    year, month = period.get("year"), period.get("month")

    available = _available()

    if not market or market not in COVERED_MARKETS:
        return {
            "status": "no_market",
            "requested": {"commodity": commodity, "market": market, "pricetype": pricetype},
            "alternatives": COVERED_MARKETS,
            "available": available,
        }
    if not commodity or commodity not in COVERED_COMMODITIES:
        return {
            "status": "no_commodity",
            "requested": {"commodity": commodity, "market": market, "pricetype": pricetype},
            "alternatives": COVERED_COMMODITIES,
            "available": available,
        }

    sub = HISTORICAL[(HISTORICAL["commodity"] == commodity) & (HISTORICAL["market"] == market)]
    if pricetype:
        narrowed = sub[sub["pricetype"] == pricetype]
        if not narrowed.empty:
            sub = narrowed

    if sub.empty:
        return {
            "status": "no_combination",
            "message": f"{commodity} has no historical price records in {market}.",
            "requested": {"commodity": commodity, "market": market, "pricetype": pricetype},
            "available": available,
        }

    sub = sub.sort_values("date")
    resolved_pricetype = sub["pricetype"].iloc[-1]

    if year is not None:
        filtered = sub[sub["date"].dt.year == year]
        if month is not None:
            filtered = filtered[filtered["date"].dt.month == month]
        if filtered.empty:
            span_start, span_end = sub["date"].min(), sub["date"].max()
            return {
                "status": "no_data_for_period",
                "message": (
                    f"No {commodity} records for {market} in that period. "
                    f"Data covers {span_start.date()} to {span_end.date()}."
                ),
                "requested": {"commodity": commodity, "market": market, "pricetype": pricetype},
                "period": {"year": year, "month": month},
                "available": available,
            }
        row = filtered.iloc[-1]
        is_exact_period = True
    else:
        row = sub.iloc[-1]
        is_exact_period = False

    return {
        "status": "found",
        "commodity": commodity,
        "market": market,
        "pricetype": resolved_pricetype,
        "date": row["date"].date(),
        "price_per_kg": float(row["price_per_kg"]),
        "is_exact_period": is_exact_period,
        "requested_period": {"year": year, "month": month},
    }


# ---------------------------------------------------------------------------
# Seasonality: best (and worst) time of year to sell, from historical data
# ---------------------------------------------------------------------------


def get_seasonality(entities: dict) -> dict:
    """Determine which calendar month historically commands the highest
    (and lowest) average price for a series -- deterministic seasonal
    averaging over the full observed history, not a forecast."""
    commodity = entities.get("commodity")
    market = entities.get("market")
    pricetype = entities.get("pricetype")

    available = _available()

    if not market or market not in COVERED_MARKETS:
        return {
            "status": "no_market",
            "requested": {"commodity": commodity, "market": market, "pricetype": pricetype},
            "alternatives": COVERED_MARKETS,
            "available": available,
        }
    if not commodity or commodity not in COVERED_COMMODITIES:
        return {
            "status": "no_commodity",
            "requested": {"commodity": commodity, "market": market, "pricetype": pricetype},
            "alternatives": COVERED_COMMODITIES,
            "available": available,
        }

    sub = HISTORICAL[(HISTORICAL["commodity"] == commodity) & (HISTORICAL["market"] == market)]
    if pricetype:
        narrowed = sub[sub["pricetype"] == pricetype]
        if not narrowed.empty:
            sub = narrowed

    MIN_MONTHS_FOR_SEASONALITY = 24
    if len(sub) < MIN_MONTHS_FOR_SEASONALITY:
        return {
            "status": "insufficient_history",
            "message": (
                f"{commodity} in {market} has only {len(sub)} months of history -- "
                "not enough to identify a reliable seasonal pattern."
            ),
            "requested": {"commodity": commodity, "market": market, "pricetype": pricetype},
            "available": available,
        }

    sub = sub.copy()
    sub["month"] = sub["date"].dt.month
    monthly_avg = sub.groupby("month")["price_per_kg"].mean().round(2)
    best_month = int(monthly_avg.idxmax())
    worst_month = int(monthly_avg.idxmin())
    resolved_pricetype = sub["pricetype"].iloc[-1]

    return {
        "status": "found",
        "commodity": commodity,
        "market": market,
        "pricetype": resolved_pricetype,
        "best_month": best_month,
        "best_month_avg_price": float(monthly_avg[best_month]),
        "worst_month": worst_month,
        "worst_month_avg_price": float(monthly_avg[worst_month]),
        "n_years": int(sub["date"].dt.year.nunique()),
        "monthly_averages": {int(m): float(v) for m, v in monthly_avg.items()},
    }


# ---------------------------------------------------------------------------
# Market locations
# ---------------------------------------------------------------------------

APP_URL = "https://bei-smart.streamlit.app"


def _locations() -> pd.DataFrame:
    from src.sell import market_coords

    return market_coords(HISTORICAL).set_index("market")


LOCATIONS = _locations()


def get_market_location(question: str) -> dict:
    """Where a named market is: county, coordinates, what is priced there, and map links.

    Matches against every market with coordinates (wider than the forecast/alert sets),
    so "where is Gikomba" works even with no forecast there.
    """
    from urllib.parse import quote

    choices = list(LOCATIONS.index) + list(MARKET_ALIASES.keys())
    match, _ = _best_fuzzy_match(question, choices)
    if match is None:
        return {"status": "no_market"}
    market = MARKET_ALIASES.get(match.lower(), match)
    if market not in LOCATIONS.index:
        return {"status": "no_market", "requested": market}
    row = LOCATIONS.loc[market]
    recent = HISTORICAL[(HISTORICAL["market"] == market)
                        & (HISTORICAL["date"] >= HISTORICAL_MAX_DATE - pd.DateOffset(months=12))]
    fc = FORECASTS[FORECASTS["market"] == market]["commodity"]
    fc_commodity = "Maize" if (fc == "Maize").any() else (fc.iloc[0] if len(fc) else None)
    return {
        "status": "found",
        "market": market,
        "county": MARKET_REGION_MAP.get(market),
        "lat": float(row["lat"]),
        "lon": float(row["lon"]),
        "approx": bool(row["approx"]),
        "commodities": sorted(recent["commodity"].unique().tolist()),
        "app_map_url": f"{APP_URL}/Alerts?market={quote(market)}",
        "google_maps_url": f"https://www.google.com/maps?q={row['lat']:.5f},{row['lon']:.5f}",
        "forecast_url": (f"{APP_URL}/Forecast?commodity={quote(fc_commodity)}&market={quote(market)}"
                         if fc_commodity else None),
    }


def get_county_markets(question: str) -> dict:
    """Markets AgriPulse tracks in the county the question names (fuzzy, so 'Uasin Gishu' or 'nakuru')."""
    counties = sorted({c for c in MARKET_REGION_MAP.values() if isinstance(c, str)})
    match, _ = _best_fuzzy_match(question.replace("-", " "), counties + [c.replace("-", " ") for c in counties])
    if match is None:
        return {"status": "no_county", "counties": counties}
    county = next(c for c in counties if c.replace("-", " ").lower() == match.replace("-", " ").lower())
    markets = sorted(m for m, c in MARKET_REGION_MAP.items() if c == county)
    return {"status": "found", "county": county, "markets": markets,
            "mapped": [m for m in markets if m in LOCATIONS.index]}
