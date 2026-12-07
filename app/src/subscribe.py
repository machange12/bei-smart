"""SMS alert sign-up: the app talks to two Supabase database functions and nothing else.

The public key the app holds can only call subscribe_sms / unsubscribe_sms; it
cannot read the subscribers table (row-level security, no policies), so one
visitor can never see another's number. scripts/send_alerts.py reads the table
with a separate secret key that never reaches the app.

Config: SUPABASE_URL and SUPABASE_KEY (publishable) default to the bei-smart project below;
Streamlit secrets or environment variables override them.
"""

from __future__ import annotations

import os
import pathlib
import re
import sys

import requests
import streamlit as st


DEFAULTS = {
    "SUPABASE_URL": "https://prphmchdrrqthqpzbnue.supabase.co",
    # Publishable (public) key: safe in the repo. It cannot read the subscribers table.
    "SUPABASE_KEY": "sb_publishable_MOEod6XpGd2dF4tGZQc7ww_5OFcdtot",
}


def _cfg(name: str) -> str:
    try:
        if name in st.secrets:
            return str(st.secrets[name])
    except Exception:  # no secrets file at all
        pass
    return os.environ.get(name, DEFAULTS.get(name, ""))


def configured() -> bool:
    return bool(_cfg("SUPABASE_URL") and _cfg("SUPABASE_KEY"))


def normalise_phone(raw: str) -> str | None:
    """'0712 345 678', '712345678', '+254 712-345-678' -> '+254712345678'; anything else -> None."""
    digits = re.sub(r"[\s\-()]", "", raw or "")
    m = re.fullmatch(r"(?:\+?254|0)?([17]\d{8})", digits)
    return f"+254{m.group(1)}" if m else None


def _rpc(fn: str, payload: dict) -> requests.Response | None:
    key = _cfg("SUPABASE_KEY")
    try:
        r = requests.post(f"{_cfg('SUPABASE_URL').rstrip('/')}/rest/v1/rpc/{fn}", json=payload, timeout=15,
                          headers={"apikey": key, "Authorization": f"Bearer {key}"})
        return r if r.ok else None
    except requests.RequestException:
        return None


def valid_email(raw: str) -> str | None:
    email = (raw or "").strip().lower()
    return email if len(email) <= 254 and re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email) else None


def subscribe(phone: str | None, commodities: list[str], markets: list[str], lang: str,
              email: str | None = None) -> bool | None:
    """None = failed; True = saved and a welcome is due; False = saved, no welcome
    (already welcomed in the last 30 days, or the daily welcome cap is hit -- enforced in the database)."""
    r = _rpc("subscribe_sms", {"p_phone": phone, "p_email": email, "p_commodities": commodities,
                               "p_markets": markets, "p_lang": lang})
    return None if r is None else r.json() is True


def unsubscribe(phone: str | None, email: str | None = None) -> bool:
    return _rpc("unsubscribe_sms", {"p_phone": phone, "p_email": email}) is not None


def send_welcome(phone: str | None, commodities: list[str], markets: list[str], lang: str,
                 email: str | None = None) -> bool:
    """Send the latest alerts for their picks now, by SMS and/or email. True when any channel got through."""
    scripts = str(pathlib.Path(__file__).resolve().parents[2] / "scripts")
    if scripts not in sys.path:
        sys.path.insert(0, scripts)
    import pandas as pd
    import send_alerts as sa
    sub = {"commodities": commodities, "markets": markets, "lang": lang}
    anomalies = pd.read_csv(sa.ANOMALIES)
    channels = [("sms", phone, sa.send_sms, ("AT_USERNAME", "AT_API_KEY")),
                ("email", email, sa.send_email, ("GMAIL_ADDRESS", "GMAIL_APP_PASSWORD"))]
    ok = False
    for name, to, send, keys in channels:
        text = sa.welcome_for(sub, sa.active_alerts(anomalies)) if name == "sms" else sa.email_for(sub, anomalies)
        if not to:
            continue
        creds = [_cfg(k) for k in keys]
        if not all(creds):
            print(f"[welcome] {name}: {' / '.join(keys)} missing from secrets", file=sys.stderr, flush=True)
            continue
        try:  # a failed welcome must not break sign-up; the reason goes to the app logs
            status = send(to, text, *creds)
            print(f"[welcome] {name} {sa.mask(to)}: {status}", file=sys.stderr, flush=True)
            ok |= status == "Success"
        except Exception as e:
            body = getattr(getattr(e, "response", None), "text", "")[:200]
            print(f"[welcome] {name} {sa.mask(to)}: {type(e).__name__} {e} {body}", file=sys.stderr, flush=True)
    return ok


if __name__ == "__main__":
    for raw in ("0712 345 678", "712345678", "+254 712-345-678", "254112345678"):
        assert normalise_phone(raw) in ("+254712345678", "+254112345678"), raw
    for raw in ("", "12345", "0812345678", "+255712345678", "07123456789"):
        assert normalise_phone(raw) is None, raw
    assert valid_email(" Jane@Mail.com ") == "jane@mail.com"
    assert valid_email("nope") is None and valid_email("a@b") is None
    print("subscribe ok")
