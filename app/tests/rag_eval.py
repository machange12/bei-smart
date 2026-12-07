"""Golden-set eval for the chat's app-help, location and no-result behaviour (English + Kiswahili).

Each case checks the routed intent and either which knowledge-base file was retrieved,
which words the answer contains, or that nothing was retrieved (off-topic). Runs offline:
with no GROQ_API_KEY / network the explain answers fall back to the retrieved KB text,
which is what the keyword checks look at.

    python app/tests/rag_eval.py          # prints a report, exits 1 if any case fails
"""

from __future__ import annotations

import sys
from pathlib import Path

APP_DIR = Path(__file__).resolve().parent.parent
if str(APP_DIR) not in sys.path:
    sys.path.insert(0, str(APP_DIR))

from src.rag import pipeline  # noqa: E402

# (question, intent, expected source file prefix or None, words the answer must contain, expect_zero_result)
CASES = [
    # --- app pages, English
    ("What can this app do?", "explain", "32_", [], False),
    ("How do I subscribe to SMS alerts?", "explain", "36_", ["Subscribe"], False),
    ("How do I unsubscribe from the emails?", "explain", "36_", ["Unsubscribe"], False),
    ("Why did I not get an SMS?", "explain", "36_", ["*456*9*5#"], False),
    ("Is my phone number private?", "explain", "36_", [], False),
    ("How do I use the where to sell page?", "explain", "37_", ["Transport"], False),
    ("What does the cheap or expensive page do?", "explain", "38_", ["Classify"], False),
    ("What is the coming soon page?", "explain", "39_", ["36 months"], False),
    ("How do I share a forecast link?", "explain", "34_", ["Forecast"], False),
    ("How does the map work?", "explain", "35_", ["map"], False),
    ("What is on the home page?", "explain", "33_", [], False),
    ("What is a spike?", "explain", None, [], False),
    ("How are forecasts made?", "explain", "01_", [], False),
    # --- app pages, Kiswahili
    ("Programu hii inafanya nini?", "explain", "32_", ["programu"], False),
    ("Nawezaje kujiunga na tahadhari za SMS?", "explain", "36_", ["Jiunge"], False),
    ("Jinsi ya kujiondoa kwenye barua pepe", "explain", "36_", [], False),
    ("Jinsi ya kutumia ukurasa wa wapi kuuza", "explain", "37_", [], False),
    ("Ukurasa wa inakuja hivi karibuni ni nini?", "explain", "39_", [], False),
    ("Ukurasa wa nafuu au ghali unafanya nini?", "explain", "38_", [], False),
    # --- market locations and county lists
    ("Where is Kitale market?", "location", None, ["Trans Nzoia", "/Alerts?market=Kitale", "google.com/maps"], False),
    ("Soko la Kongowea liko wapi?", "location", None, ["Kongowea", "ramani", "/Alerts?market=Kongowea"], False),
    ("Where is Gikomba?", "location", None, ["Nairobi", "Gikomba"], False),
    ("Show me Eldoret on the map", "location", None, ["Eldoret", "/Alerts?market=Eldoret"], False),
    ("Which markets are in Nakuru county?", "location", None, ["Nakuru"], False),
    ("Masoko gani yako kaunti ya Kisumu?", "location", None, ["Kisumu", "Ahero"], False),
    # --- price questions must keep their old routes
    ("Where is maize cheapest?", "compare", None, [], False),
    ("maize Nairobi?", "forecast", None, ["Nairobi"], False),
    ("What is the maize price forecast for Nairobi wholesale?", "forecast", None, ["Nairobi"], False),
    # --- off-topic: no retrieval, fixed message, no LLM call
    ("Who won the world cup?", "explain", None, [], True),
    ("What is the capital of France?", "explain", None, [], True),
    ("How do I bake a cake?", "explain", None, [], True),
    ("Explain quantum physics", "explain", None, [], True),
    ("How to fix my car engine", "explain", None, [], True),
    ("Habari yako", "explain", None, [], True),
]


def main() -> int:
    failures = 0
    for q, intent, source, words, zero in CASES:
        r = pipeline.answer(q)
        problems = []
        if r["intent"] != intent:
            problems.append(f"intent {r['intent']} != {intent}")
        if zero and r["status"] != "no_context":
            problems.append(f"expected no result, got {r['status']} {r['sources']}")
        if not zero and r["status"] == "no_context":
            problems.append("guard blocked a real question")
        if source and not any(s.startswith(source) for s in r["sources"]):
            problems.append(f"source {source}* not in {r['sources']}")
        problems += [f"missing '{w}'" for w in words if w.lower() not in r["answer"].lower()]
        failures += bool(problems)
        print(("FAIL " if problems else "ok   ") + q + ("  <- " + "; ".join(problems) if problems else ""))
    answerable = [c for c in CASES if not c[4]]
    print(f"\n{len(CASES) - failures}/{len(CASES)} passed · {len(answerable)} answerable, "
          f"{len(CASES) - len(answerable)} off-topic")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
