# Why Food Prices Follow an Annual Cycle / Kwa nini bei za vyakula hubadilika kila mwaka kwa mzunguko

## English
Food prices in Kenya move in a repeating annual pattern layered on top of a longer-term trend. Prices typically ease after harvest, when supply is plentiful, and tighten in the lean months before the next harvest arrives. A seasonal decomposition of the Nairobi maize series confirmed this annual cycle is real structure, not just an artefact of the long-term price trend running through it.

This seasonality is a large part of why forecasting models work at all on these series: knowing the time of year tells you a great deal about which direction price is likely to move, independent of anything else happening in the market.

It is also why adding rainfall as an explicit input to the models mostly did not help. Prophet's built-in yearly seasonality term already absorbs most of the annual price cycle that rainfall drives, so supplying rainfall data on top gave the model the same information twice rather than something new — extra noise without extra signal.

## Kiswahili
Bei za vyakula Kenya hubadilika kwa mtindo unaojirudia kila mwaka juu ya mwelekeo wa muda mrefu. Kwa kawaida bei hushuka baada ya mavuno, chakula kikiwa kingi, na hupanda katika miezi ya njaa kabla ya mavuno yanayofuata kufika. Uchambuzi wa msimu wa bei ya mahindi Nairobi ulithibitisha kwamba mzunguko huu wa kila mwaka ni muundo halisi, si tu matokeo ya mwelekeo wa muda mrefu wa bei.

Msimu huu ni sehemu kubwa ya sababu modeli za utabiri zinafanya kazi kabisa kwa bei hizi: kujua ni wakati gani wa mwaka kunakuambia mengi kuhusu bei inaelekea upande gani, bila kujali kinachoendelea sokoni.

Pia ndiyo sababu kuongeza mvua kama taarifa ya moja kwa moja kwa modeli mara nyingi hakukusaidia. Sehemu ya Prophet ya msimu wa kila mwaka tayari inanasa sehemu kubwa ya mzunguko wa bei wa kila mwaka unaoendeshwa na mvua, kwa hiyo kuongeza data ya mvua juu yake kuliipa modeli taarifa ile ile mara mbili badala ya kitu kipya — kelele zaidi bila ishara zaidi.
