# What Actually Drives Food Prices in This Data / Ni nini hasa kinachoendesha bei za vyakula katika data hii

## English
Three external factors were tested as explicit inputs to the forecasting models: rainfall, diesel price, and the Geopolitical Risk Index. All three carry genuine information about food prices, but adding them directly to the models mostly did not improve forecasts.

Rainfall, lagged three and six months to match the planting-to-harvest cycle, made Prophet worse — in the worst case, nearly doubling its error. Two reasons: rainfall is measured as a single regional average, which says little about conditions on the specific farms supplying a specific market, and Prophet's own seasonality term was already capturing most of the annual pattern rainfall would explain. Diesel price behaved similarly when tested with SARIMA, moving the error from 11.54% to 11.52% — essentially nothing.

The one exception was the Geopolitical Risk Index in a single-series SARIMA test, where adding it improved accuracy from 20.2% to 17.8%. That refinement was not carried into the deployed system. The broader lesson: these drivers are real, but the models were already extracting most of their signal from price history alone.

## Kiswahili
Mambo matatu ya nje yalijaribiwa kama taarifa za moja kwa moja kwa modeli za utabiri: mvua, bei ya dizeli, na Kielelezo cha Hatari za Kisiasa Duniani (Geopolitical Risk Index). Yote matatu yana taarifa halisi kuhusu bei za vyakula, lakini kuyaongeza moja kwa moja kwa modeli mara nyingi hakukuboresha utabiri.

Mvua, ikicheleweshwa miezi mitatu na sita kufuata mzunguko wa kupanda hadi kuvuna, ilifanya Prophet kuwa mbaya zaidi — kwa hali mbaya kabisa, ikikaribia kuongeza kosa lake mara mbili. Sababu mbili: mvua hupimwa kama wastani mmoja wa eneo, ambao husema kidogo kuhusu hali ya mashamba mahususi yanayolisha soko mahususi, na sehemu ya msimu ya Prophet yenyewe tayari ilikuwa inanasa sehemu kubwa ya mtindo wa kila mwaka ambao mvua ingeeleza. Bei ya dizeli ilifanya vivyo hivyo ilipojaribiwa na SARIMA, ikibadilisha kosa kutoka asilimia 11.54 hadi asilimia 11.52 — karibu hakuna kitu.

Kitu pekee tofauti kilikuwa Kielelezo cha Hatari za Kisiasa katika jaribio la SARIMA la bei moja, ambapo kukiongeza kuliboresha usahihi kutoka asilimia 20.2 hadi asilimia 17.8. Uboreshaji huo haukuingizwa kwenye mfumo unaotumika. Somo kuu: vichocheo hivi ni halisi, lakini modeli tayari zilikuwa zinatoa sehemu kubwa ya ishara yao kutoka historia ya bei peke yake.
