# How Often Forecasts and Data Are Updated / Utabiri na data husasishwa mara ngapi

## English
The prices behind AgriPulse come from monthly sources: KAMIS (the Ministry of Agriculture's market information system), FEWS NET, and WFP market surveys, plus supporting data such as KNBS prices and fuel and rainfall figures, all published on a monthly cycle by their respective agencies. The price record runs up to the latest month these sources have published; the banner at the top of every page shows the current "data as of" month.

AgriPulse refreshes itself automatically on the 5th of every month. A scheduled job pulls the latest KAMIS and WFP prices, rebuilds the combined price history, re-runs the anomaly check, refits every forecast, and publishes the updated numbers to the app — no one has to do it by hand. Between refreshes the numbers stay fixed rather than changing with every new price tick, because the underlying sources themselves only publish monthly at best. A newly reported price will therefore appear in AgriPulse after the next monthly refresh, and a source that publishes late will show up a month later.

In practice, this matches how the underlying markets actually report: there is no meaningful "daily" price to track for most of these series, so a monthly refresh cycle is the natural cadence rather than a limitation.

## Kiswahili
Bei zinazotumiwa na AgriPulse zinatoka kwenye vyanzo vya kila mwezi: KAMIS (mfumo wa taarifa za masoko wa Wizara ya Kilimo), FEWS NET, na tafiti za masoko za WFP, pamoja na data saidizi kama bei za KNBS na takwimu za mafuta na mvua, zote zikichapishwa kila mwezi na mashirika husika. Rekodi ya bei inafika hadi mwezi wa karibuni ambao vyanzo hivi vimechapisha; bango lililo juu ya kila ukurasa linaonyesha mwezi wa sasa wa "data hadi".

AgriPulse hujisasisha yenyewe tarehe 5 kila mwezi. Kazi iliyopangwa huchukua bei za karibuni za KAMIS na WFP, hujenga upya historia ya bei iliyounganishwa, hukagua upya bei zisizo za kawaida, hufanya upya kila utabiri, na kuchapisha namba mpya kwenye programu — hakuna mtu anayehitaji kufanya hivyo kwa mkono. Kati ya masasisho namba hubaki zile zile badala ya kubadilika kila bei mpya inapoingia, kwa sababu vyanzo vyenyewe huchapisha kila mwezi tu, kwa kiwango bora. Kwa hiyo bei mpya iliyoripotiwa itaonekana kwenye AgriPulse baada ya sasisho la mwezi unaofuata, na chanzo kinachochelewa kuchapisha kitaonekana mwezi mmoja baadaye.

Kwa vitendo, hili linaendana na jinsi masoko yenyewe yanavyoripoti: kwa bei nyingi hizi hakuna bei ya "kila siku" yenye maana ya kufuatilia, kwa hiyo kusasisha kila mwezi ndio mwendo wa asili, si upungufu.
