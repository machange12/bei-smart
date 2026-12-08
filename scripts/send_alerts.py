"""Send this month's price alerts to subscribers by SMS (Africa's Talking) and/or email (Gmail SMTP).

Dry run by default: prints every message and sends nothing.

    python scripts/send_alerts.py                       # preview
    python scripts/send_alerts.py --send                # really send
    python scripts/send_alerts.py --demo                # self-check

Subscribers come from, in order: --subscribers <file>; the Supabase `subscribers`
table (people who signed up on the Alerts page) when SUPABASE_URL and
SUPABASE_SECRET_KEY are set; else the ALERT_SUBSCRIBERS environment variable.
Phone numbers never go in the repo. The file / variable is a JSON list:
    [{"phone": "+254712345678", "email": "a@b.co", "commodities": ["Maize"], "markets": ["Kitale"], "lang": "sw"}]
"phone" and "email" are each optional (at least one). An empty or missing "commodities" / "markets"
means all of them; "lang" is "en" or "sw".

SMS needs AT_USERNAME and AT_API_KEY (username "sandbox" uses the sandbox).
Email needs GMAIL_ADDRESS and GMAIL_APP_PASSWORD. A channel without credentials is skipped.
"""
from __future__ import annotations

import argparse
import json
import os
import pathlib
import re
import sys

import pandas as pd

ROOT = pathlib.Path(__file__).resolve().parents[1]
ANOMALIES = ROOT / "app" / "data" / "price_anomalies.csv"
APP_URL = "bei-smart.streamlit.app"
PHONE_RE = re.compile(r"^\+254[17]\d{8}$")
MAX_ALERTS = 3       # per text, biggest first -- keeps it to one or two SMS segments
FRESH_MONTHS = 2     # an alert on a price older than this is not news

TEXT = {
    "en": {"SPIKE": "{c} {m} {pt} KES {p:.0f}/{u}, {d:.0f}% above normal",
           "CRASH": "{c} {m} {pt} KES {p:.0f}/{u}, {d:.0f}% below normal",
           "NORMAL": "{c} {m} {pt} KES {p:.0f}/{u}, normal",
           "Wholesale": "wholesale", "Retail": "retail", "head": "head", "more": "More", "stop": "Stop",
           "calm": "AgriPulse: you're subscribed. No recent prices for your picks yet; "
                   "they'll come with the next monthly update"},
    "sw": {"SPIKE": "{c} {m} {pt} KES {p:.0f}/{u}, {d:.0f}% juu ya kawaida",
           "CRASH": "{c} {m} {pt} KES {p:.0f}/{u}, {d:.0f}% chini ya kawaida",
           "NORMAL": "{c} {m} {pt} KES {p:.0f}/{u}, kawaida",
           "Wholesale": "jumla", "Retail": "rejareja", "head": "kichwa", "more": "Zaidi", "stop": "Jiondoe",
           "calm": "AgriPulse: umejiunga. Bado hakuna bei za karibuni za bidhaa zako; "
                   "zitakuja na taarifa ya mwezi ujao"},
}


EMAIL = {  # column headers, status words and framing for the email table
    "en": {"cols": ["Commodity", "Market", "Type", "Price (KES)", "vs normal", "Date"],
           "SPIKE": "Above normal", "CRASH": "Below normal", "NORMAL": "Normal",
           "intro": "Latest prices for the goods you follow, unusual ones first.",
           "none": "No recent prices for your picks yet.",
           "outro": "Forecasts and maps", "stop": "To stop these emails, unsubscribe on the Alerts page."},
    "sw": {"cols": ["Bidhaa", "Soko", "Aina", "Bei (KES)", "Ikilinganishwa", "Tarehe"],
           "SPIKE": "Juu ya kawaida", "CRASH": "Chini ya kawaida", "NORMAL": "Kawaida",
           "intro": "Bei za karibuni za bidhaa unazofuatilia, zisizo za kawaida kwanza.",
           "none": "Bado hakuna bei za karibuni za bidhaa zako.",
           "outro": "Utabiri na ramani", "stop": "Kuacha barua pepe hizi, jiondoe kwenye ukurasa wa Tahadhari."},
}
MAX_EMAIL_ROWS = 40  # someone who picked "all" should not get a 600-row email


def fresh(anomalies: pd.DataFrame) -> pd.DataFrame:
    """Rows whose price is recent enough to be news."""
    a = anomalies.copy()
    a["latest_date"] = pd.to_datetime(a["latest_date"])
    return a[a["latest_date"] >= a["latest_date"].max() - pd.DateOffset(months=FRESH_MONTHS)]


def active_alerts(anomalies: pd.DataFrame) -> pd.DataFrame:
    a = fresh(anomalies)
    return a[a["status"] != "NORMAL"].sort_values("deviation_pct", ascending=False)


def updates(anomalies: pd.DataFrame) -> pd.DataFrame:
    """Every recent price, alerts first (biggest deviation first), then normal prices."""
    a = fresh(anomalies).assign(_alert=lambda d: d["status"] != "NORMAL")
    return a.sort_values(["_alert", "deviation_pct", "commodity"], ascending=[False, False, True])


def picks(sub: dict, rows: pd.DataFrame) -> pd.DataFrame:
    """Only the commodities / markets this subscriber follows (empty choice = all)."""
    if sub.get("commodities"):
        rows = rows[rows["commodity"].str.lower().isin([c.lower() for c in sub["commodities"]])]
    if sub.get("markets"):
        rows = rows[rows["market"].str.lower().isin([m.lower() for m in sub["markets"]])]
    return rows


def email_for(sub: dict, anomalies: pd.DataFrame) -> tuple[str, str]:
    """(plain text, HTML) email: every recent price for their picks, alerts first."""
    import html
    t, e = TEXT.get(sub.get("lang", "en"), TEXT["en"]), EMAIL.get(sub.get("lang", "en"), EMAIL["en"])
    rows = picks(sub, updates(anomalies))
    table = [[r.commodity, r.market, t.get(r.pricetype, r.pricetype).capitalize(),
              f"{r.latest_price:,.0f}/{t['head'] if r.commodity == 'Goats' else 'kg'}",
              e[r.status] + (f" ({r.deviation_pct:.0f}%)" if r.status != "NORMAL" else ""),
              f"{r.latest_date:%b %Y}", r.status] for r in rows.head(MAX_EMAIL_ROWS).itertuples()]
    link = f"https://{APP_URL}"
    text = "\n".join([e["intro"], ""] + [" | ".join(row[:6]) for row in table] + ([e["none"]] if not table else [])
                     + ["", f"{e['outro']}: {link}", e["stop"]])
    colour = {"SPIKE": "#b42318", "CRASH": "#175cd3", "NORMAL": "#344054"}
    cell = 'style="padding:6px 10px;border-bottom:1px solid #e4e7ec;text-align:left"'
    body = "".join(f"<tr style=\"color:{colour[row[6]]}\">" + "".join(f"<td {cell}>{html.escape(str(v))}</td>"
                                                                       for v in row[:6]) + "</tr>" for row in table)
    head = "".join(f"<th {cell}>{c}</th>" for c in e["cols"])
    html_body = (f'<div style="font-family:Arial,sans-serif;font-size:14px;color:#101828">'
                 f"<h2 style=\"margin:0 0 8px\">AgriPulse</h2><p>{e['intro']}</p>"
                 + (f'<table style="border-collapse:collapse"><tr>{head}</tr>{body}</table>' if table
                    else f"<p>{e['none']}</p>")
                 + f'<p><a href="{link}">{e["outro"]}</a></p><p style="color:#667085;font-size:12px">{e["stop"]}</p></div>')
    return text, html_body


def message_for(sub: dict, rows: pd.DataFrame) -> str | None:
    """The SMS for one subscriber: top prices for their picks from `rows` (pass updates(...) for
    alerts-then-normal, or active_alerts(...) for alerts only). None when nothing matches."""
    a = picks(sub, rows)
    if a.empty:
        return None
    t = TEXT.get(sub.get("lang", "en"), TEXT["en"])
    lines = [t[r.status].format(c=r.commodity, m=r.market, pt=t[r.pricetype], p=r.latest_price,
                                u=t["head"] if r.commodity == "Goats" else "kg", d=r.deviation_pct)
             for r in a.head(MAX_ALERTS).itertuples()]
    extra = f" (+{len(a) - MAX_ALERTS})" if len(a) > MAX_ALERTS else ""
    return f"AgriPulse: {'; '.join(lines)}{extra}. {t['more']}: {APP_URL}. {t['stop']}: {APP_URL}/Alerts"


def welcome_for(sub: dict, alerts: pd.DataFrame) -> str:
    """First text right after sign-up: the latest alerts for their picks, or an all-clear."""
    t = TEXT.get(sub.get("lang", "en"), TEXT["en"])
    return message_for(sub, alerts) or f"{t['calm']}. {t['more']}: {APP_URL}. {t['stop']}: {APP_URL}/Alerts"


def send_sms(phone: str, text: str, username: str, api_key: str) -> str:
    import requests
    host = "api.sandbox.africastalking.com" if username == "sandbox" else "api.africastalking.com"
    r = requests.post(f"https://{host}/version1/messaging",
                      headers={"apiKey": api_key, "Accept": "application/json"},
                      data={"username": username, "to": phone, "message": text}, timeout=30)
    r.raise_for_status()
    return r.json()["SMSMessageData"]["Recipients"][0]["status"]


def send_email(to: str, content: tuple[str, str], sender: str, password: str) -> str:
    """content is (plain text, HTML) from email_for."""
    import smtplib
    from email.message import EmailMessage
    from email.utils import formatdate, make_msgid
    msg = EmailMessage()
    msg["Subject"], msg["From"], msg["To"] = "AgriPulse price alerts", f"AgriPulse <{sender}>", to
    msg["Date"], msg["Message-ID"] = formatdate(localtime=True), make_msgid(domain=sender.split("@")[1])  # missing ones look like spam
    msg["List-Unsubscribe"] = f"<mailto:{sender}?subject=unsubscribe>"  # spam filters look for this
    msg.set_content(content[0])
    msg.add_alternative(content[1], subtype="html")
    with smtplib.SMTP_SSL("smtp.gmail.com", 465, timeout=30) as smtp:
        smtp.login(sender, password)
        smtp.send_message(msg)
    return "Success"


def mask(contact: str) -> str:
    """Logs are public in CI: never print a full number or address."""
    if "@" in contact:
        user, domain = contact.split("@", 1)
        return f"{user[:1]}***@{domain}"
    return f"...{contact[-3:]}"


def load_subscribers(path: str | None) -> list[dict]:
    url, key = os.environ.get("SUPABASE_URL"), os.environ.get("SUPABASE_SECRET_KEY")
    if path:
        return json.loads(pathlib.Path(path).read_text())
    if url and key:
        import requests
        r = requests.get(f"{url.rstrip('/')}/rest/v1/subscribers", timeout=30,
                         params={"active": "eq.true", "select": "phone,email,commodities,markets,lang"},
                         headers={"apikey": key, "Authorization": f"Bearer {key}"})
        r.raise_for_status()
        return r.json()
    raw = os.environ.get("ALERT_SUBSCRIBERS", "")
    return json.loads(raw) if raw.strip() else []


def main(args) -> int:
    subs = load_subscribers(args.subscribers)
    if len(subs) > args.max:  # a flood of sign-ups must not become a surprise SMS bill
        print(f"[alerts] {len(subs)} subscribers exceeds --max {args.max}; sending to the first {args.max}")
        subs = subs[:args.max]
    if not subs:
        print("[alerts] no subscribers configured; nothing to do")
        return 0
    creds = {"sms": (os.environ.get("AT_USERNAME"), os.environ.get("AT_API_KEY")),
             "email": (os.environ.get("GMAIL_ADDRESS"), os.environ.get("GMAIL_APP_PASSWORD"))}
    if args.send and not any(all(c) for c in creds.values()):
        print("[alerts] --send needs AT_USERNAME + AT_API_KEY and/or GMAIL_ADDRESS + GMAIL_APP_PASSWORD", file=sys.stderr)
        return 1
    anomalies = pd.read_csv(ANOMALIES)
    alerts, rows = active_alerts(anomalies), updates(anomalies)
    sent = failed = 0
    for sub in subs:
        phone, email = str(sub.get("phone") or ""), str(sub.get("email") or "")
        text = message_for(sub, rows)  # monthly update for every pick, not only alerts
        if text is None:
            print(f"[quiet] {mask(phone or email)}: no recent prices for their picks")
            continue
        targets = []
        if phone and PHONE_RE.match(phone):
            targets.append(("sms", phone))
        elif phone:
            print(f"[skip] {mask(phone)}: not a +254 mobile number")
        if email:
            targets.append(("email", email))
        for channel, to in targets:
            content = text if channel == "sms" else email_for(sub, anomalies)
            if not args.send:
                print(f"[dry-run] {channel} {mask(to)}: {text if channel == 'sms' else content[0]}")
                continue
            if not all(creds[channel]):
                print(f"[skip] {channel} {mask(to)}: no {channel} credentials")
                continue
            try:
                send = send_sms if channel == "sms" else send_email
                print(f"[sent] {channel} {mask(to)}: {send(to, content, *creds[channel])}")
                sent += 1
            except Exception as e:  # one bad contact must not stop the rest
                print(f"[fail] {channel} {mask(to)}: {type(e).__name__}", file=sys.stderr)
                failed += 1
    print(f"[alerts] {len(alerts)} active alerts, {len(subs)} subscribers, sent {sent}, failed {failed}")
    if failed:
        print(f"::warning title=Price alerts::{failed} of {sent + failed} alert sends failed; see the Send price alerts log")
    return 1 if failed and not sent else 0


def demo() -> None:
    an = pd.DataFrame({
        "commodity": ["Maize", "Beans", "Maize", "Goats"], "market": ["Kitale", "Kitale", "Busia", "Garissa"],
        "pricetype": ["Wholesale", "Retail", "Retail", "Retail"],
        "latest_date": ["2026-10-01", "2026-10-01", "2026-10-01", "2025-01-01"],
        "latest_price": [62.0, 150.0, 55.0, 9000.0], "status": ["SPIKE", "NORMAL", "CRASH", "SPIKE"],
        "deviation_pct": [18.0, 0.0, 12.0, 40.0],
    })
    al = active_alerts(an)
    assert al["market"].tolist() == ["Kitale", "Busia"]          # NORMAL and the stale Goats row dropped
    en = message_for({"phone": "x", "markets": ["kitale"]}, al)
    assert en == f"AgriPulse: Maize Kitale wholesale KES 62/kg, 18% above normal. More: {APP_URL}. Stop: {APP_URL}/Alerts", en
    assert "12% chini ya kawaida" in message_for({"lang": "sw", "commodities": ["Maize"]}, al)
    assert message_for({"commodities": ["Rice"]}, al) is None
    upd = message_for({"markets": ["Kitale"]}, updates(an))  # monthly update: alert first, then normal prices
    assert upd == (f"AgriPulse: Maize Kitale wholesale KES 62/kg, 18% above normal; "
                   f"Beans Kitale retail KES 150/kg, normal. More: {APP_URL}. Stop: {APP_URL}/Alerts"), upd
    assert welcome_for({"commodities": ["Rice"]}, al).startswith("AgriPulse: you're subscribed")
    assert welcome_for({"markets": ["Kitale"]}, al) == en
    assert PHONE_RE.match("+254712345678") and not PHONE_RE.match("0712345678")
    assert mask("+254712345678") == "...678" and mask("jane@mail.com") == "j***@mail.com"
    txt, htm = email_for({"commodities": ["Maize"]}, an)
    lines = txt.splitlines()
    assert lines[2].startswith("Maize | Kitale") and lines[3].startswith("Maize | Busia"), txt  # alerts first
    assert "Garissa" not in email_for({}, an)[0] and "<table" in htm                                         # stale row dropped
    assert "Bidhaa" in email_for({"lang": "sw"}, an)[1]
    assert "No recent prices" in email_for({"commodities": ["Rice"]}, an)[0]
    print("demo ok")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--send", action="store_true", help="actually send (default: print only)")
    ap.add_argument("--subscribers", help="JSON file; default is the ALERT_SUBSCRIBERS env var")
    ap.add_argument("--max", type=int, default=500, help="most subscribers to text in one run")
    ap.add_argument("--demo", action="store_true")
    a = ap.parse_args()
    if a.demo:
        demo()
    else:
        sys.exit(main(a))
