# Why Some Forecasts Are More Reliable Than Others / Kwa nini baadhi ya utabiri ni wa kuaminika zaidi kuliko mingine

## English
Reliability differs series by series because the underlying price behaviour differs series by series. In the current system, roughly half of the live series (about 140 of around 270) test at under 10% error and carry a high-confidence label, around 110 test between 10% and 20% (medium), and only about a dozen test above 20% (low).

Two things drive this spread. First, shorter or noisier series give a model less to learn from — heavily interpolated series, where gaps in the original record were filled in with straight lines, can look deceptively easy to predict, because a model partly scored on reproducing a straight line it was handed will appear more accurate than it really is. Second, how current a series is matters: staleness itself is treated as a reason to trust a number less. A series whose latest price is more than 12 months old is not forecast at all, the confidence rules would cap an older series at medium or low regardless of its measured error, and the Forecast page only lists series with data from the last six months.

Confidence labels exist so this variation is visible rather than hidden behind a uniform-looking number.

## Kiswahili
Uaminifu hutofautiana bei kwa bei kwa sababu tabia ya bei yenyewe hutofautiana bei kwa bei. Katika mfumo wa sasa, karibu nusu ya bei zinazotolewa (karibu 140 kati ya takriban 270) zina kosa la majaribio chini ya asilimia 10 na lebo ya uaminifu wa juu, karibu 110 zina kati ya asilimia 10 na 20 (wastani), na karibu kumi na mbili tu zina zaidi ya asilimia 20 (chini).

Mambo mawili yanasababisha tofauti hii. Kwanza, bei zenye historia fupi au zinazoruka-ruka huipa modeli kidogo cha kujifunza — bei zilizojazwa sana, ambapo mapengo katika rekodi ya asili yalijazwa kwa mistari iliyonyooka, zinaweza kuonekana rahisi kutabiri kwa udanganyifu, kwa sababu modeli inayopimwa kwa sehemu kwa kurudia mstari ulionyooka iliyopewa itaonekana sahihi zaidi kuliko ilivyo kweli. Pili, usasa wa bei ni muhimu: kupitwa na wakati kwenyewe kunachukuliwa kama sababu ya kuamini namba kidogo. Bei ambayo bei yake ya karibuni ina zaidi ya miezi 12 haitabiriwi kabisa, sheria za uaminifu zingeweka bei ya zamani kwenye wastani au chini bila kujali kosa lake lililopimwa, na ukurasa wa Utabiri unaonyesha tu bei zenye data ya miezi sita iliyopita.

Lebo za uaminifu zipo ili tofauti hii ionekane badala ya kufichwa nyuma ya namba inayoonekana sawa kila mahali.
