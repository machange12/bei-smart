"""AgriPulse entry point (Streamlit Cloud runs this file): the page router.

st.navigation gives every page a proper title and icon in the sidebar
instead of the file name ("streamlit app"), and fixes the URL of each page.
Titles follow the sidebar language switch (it reruns the app, rebuilding this).
"""

import sys
from pathlib import Path

import streamlit as st

APP_DIR = Path(__file__).resolve().parent
if str(APP_DIR) not in sys.path:
    sys.path.insert(0, str(APP_DIR))

from src.ui import t  # noqa: E402

pages = [
    st.Page("home.py", title=t("Home", "Mwanzo"), icon="🏠", default=True),
    st.Page("pages/3_Fair_Price.py", title=t("Fair price?", "Bei ya haki?"), icon="⚖️", url_path="Fair-price"),
    st.Page("pages/6_Sell.py", title=t("Where to sell", "Wapi pa kuuza"), icon="🚚", url_path="Sell"),
    st.Page("pages/1_Forecast.py", title=t("Forecast", "Utabiri"), icon="📈", url_path="Forecast"),
    st.Page("pages/2_Alerts.py", title=t("Alerts & map", "Tahadhari na ramani"), icon="🚨", url_path="Alerts"),
    st.Page("pages/4_Classify.py", title=t("Cheap or expensive?", "Nafuu au ghali?"), icon="🏷️", url_path="Classify"),
    st.Page("pages/7_About.py", title=t("About & accuracy", "Kuhusu na usahihi"), icon="ℹ️", url_path="About"),
]
# 5_Coming_Soon.py is folded into About and left out of the nav on purpose.

st.navigation(pages).run()
