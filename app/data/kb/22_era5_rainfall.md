# Data Source: ERA5 Rainfall / Chanzo cha data: mvua ya ERA5

## English
Rainfall data in AgriPulse comes from ERA5, a monthly reanalysis dataset accessed through the World Bank's Climate Change Knowledge Portal, with gaps in the 2026 record filled in from NASA POWER. Figures are monthly totals aggregated by region.

Rainfall was tested as a direct model input, lagged three and six months to reflect the time between planting and harvest. It did not improve forecasts, and in Prophet's case made them noticeably worse. Two reasons stood out. First, a single regional rainfall figure is a coarse measure — Rift Valley alone spans climatically different areas from Turkana to Narok, so one number says little about conditions on the farms actually supplying a given market. Second, the models' own seasonal terms were already picking up most of the annual price cycle that rainfall drives, so adding it directly supplied the same information twice rather than anything new.

Rainfall remains useful as background context for understanding why prices move, even though it did not earn a place as a direct model input.

## Kiswahili
Data ya mvua katika AgriPulse inatoka ERA5, data ya kila mwezi ya uchambuzi upya inayopatikana kupitia Climate Change Knowledge Portal ya Benki ya Dunia, na mapengo ya rekodi ya 2026 yamejazwa kutoka NASA POWER. Namba ni jumla za kila mwezi zilizokusanywa kwa eneo.

Mvua ilijaribiwa kama taarifa ya moja kwa moja ya modeli, ikicheleweshwa miezi mitatu na sita kuonyesha muda kati ya kupanda na kuvuna. Haikuboresha utabiri, na kwa Prophet iliufanya kuwa mbaya zaidi kwa kiasi kinachoonekana. Sababu mbili zilijitokeza. Kwanza, namba moja ya mvua ya eneo ni kipimo cha jumla mno — Bonde la Ufa peke yake lina maeneo yenye hali ya hewa tofauti kutoka Turkana hadi Narok, kwa hiyo namba moja inasema kidogo kuhusu hali ya mashamba yanayolisha soko fulani. Pili, sehemu za msimu za modeli zenyewe tayari zilikuwa zinanasa sehemu kubwa ya mzunguko wa bei wa kila mwaka unaoendeshwa na mvua, kwa hiyo kuiongeza moja kwa moja kulitoa taarifa ile ile mara mbili badala ya kitu kipya.

Mvua bado ni muhimu kama muktadha wa kuelewa kwa nini bei hubadilika, ingawa haikustahili nafasi kama taarifa ya moja kwa moja ya modeli.
