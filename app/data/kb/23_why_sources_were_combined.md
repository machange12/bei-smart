# Why Multiple Data Sources Were Combined / Kwa nini vyanzo vingi vya data viliunganishwa

## English
No single data source covers the full period and geography AgriPulse needs. WFP's historical record breaks in 2022 when its methodology changed; FEWS NET carries much of the long history; KAMIS, now the largest source, picks up from 2021–2022 but did not exist as a comparable source before. The price history is stitched from five feeds — KAMIS, FEWS NET, WFP, a supplementary WFP set, and KNBS — with a fixed priority deciding which one wins when two report the same market and month. Other sources such as ERA5 rainfall and fuel prices contribute context that no price dataset carries on its own.

Combining sources is not free of risk. One clear example: the market of Eldoret appeared under two different names in the raw data. A join on exact date found zero overlap between them, at first suggesting two different markets. They were the same market — one source recorded observations on the 1st of the month, the other on the 15th, so dates never matched exactly even though both referred to the same monthly reading. The fix was to align records by the month they represent, not the literal date stamped on them.

The general lesson carried into how AgriPulse handles all its sources: multi-source time series need to be joined on the period they describe, not on matching dates.

## Kiswahili
Hakuna chanzo kimoja cha data kinachoshughulikia kipindi chote na maeneo yote AgriPulse inahitaji. Rekodi ya kihistoria ya WFP inakatika 2022 njia yake ilipobadilika; FEWS NET ina sehemu kubwa ya historia ndefu; KAMIS, sasa chanzo kikubwa zaidi, inaanzia 2021–2022 lakini haikuwepo kama chanzo kinacholingana kabla ya hapo. Historia ya bei imeunganishwa kutoka vyanzo vitano — KAMIS, FEWS NET, WFP, kundi la ziada la WFP, na KNBS — na kipaumbele kilichowekwa kinaamua kipi kinashinda vyanzo viwili vinaporipoti soko na mwezi mmoja. Vyanzo vingine kama mvua ya ERA5 na bei za mafuta vinachangia muktadha ambao hakuna data ya bei inayoubeba peke yake.

Kuunganisha vyanzo si bila hatari. Mfano mmoja wazi: soko la Eldoret lilionekana kwa majina mawili tofauti katika data ghafi. Kuziunganisha kwa tarehe kamili kulionyesha hakuna mwingiliano kati yao, mwanzoni ikidhaniwa ni masoko mawili tofauti. Lilikuwa soko lile lile — chanzo kimoja kilirekodi bei tarehe 1 ya mwezi, kingine tarehe 15, kwa hiyo tarehe hazikulingana kamwe ingawa zote zilihusu bei ile ile ya mwezi. Suluhisho lilikuwa kupanga rekodi kwa mwezi zinaowakilisha, si tarehe halisi iliyoandikwa.

Somo la jumla lililoingizwa katika jinsi AgriPulse inavyoshughulikia vyanzo vyake vyote: data ya muda kutoka vyanzo vingi inahitaji kuunganishwa kwa kipindi inachoeleza, si kwa tarehe zinazolingana.
