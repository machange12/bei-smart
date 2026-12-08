"""Price unit per commodity: almost everything is KES/kg; livestock is per animal.

Also the farmer-facing words: bag sizes, Kiswahili crop/price-type/month names.
`language` is "en" or "sw" throughout (pages pass t("en", "sw")).
"""

# Mirrors PER_HEAD in scripts/build_chained_all.py (rows there carry unit="HEAD").
PER_HEAD = {"Goats"}

# Grains and pulses trade in the standard 90 kg bag; potatoes by law in 50 kg bags.
# Anything not listed (fresh produce, flour, livestock) is quoted per kg / per head only.
BAG_KG = {
    "Maize": 90, "Beans": 90, "Sorghum": 90, "White sorghum": 90, "Sorghum (white)": 90,
    "Finger millet": 90, "Pearl rush millet": 90, "Millet": 90, "Wheat": 90,
    "Rice": 90, "Rice (paddy)": 90, "Ground nuts": 90, "Green grams": 90,
    "Cowpeas": 90, "Peas (dry)": 90, "Potatoes (Irish)": 50, "White irish potatoes": 50,
}

CROP_SW = {
    "Maize": "Mahindi", "Green maize": "Mahindi mabichi", "Maize flour": "Unga wa mahindi",
    "Maize meal": "Unga wa sembe", "Maize bran": "Pumba za mahindi",
    "Beans": "Maharagwe", "Beans (mixed)": "Maharagwe (mchanganyiko)",
    "Beans (yellow-green)": "Maharagwe (njano-kijani)", "Beans (yellow)": "Maharagwe (njano)",
    "Beans rosecoco": "Maharagwe rosecoco", "Beans (rosecoco)": "Maharagwe rosecoco",
    "Beans red haricot (wairimu)": "Maharagwe wairimu", "Beans (dolichos)": "Njahi",
    "Beans (dry)": "Maharagwe makavu",
    "Sorghum": "Mtama", "White sorghum": "Mtama mweupe", "Sorghum (white)": "Mtama mweupe",
    "Finger millet": "Wimbi", "Pearl rush millet": "Uwele", "Millet": "Wimbi",
    "Rice": "Mchele", "Rice (paddy)": "Mpunga", "Wheat": "Ngano", "Wheat flour": "Unga wa ngano",
    "Wheat bran": "Pumba za ngano", "Bread": "Mkate",
    "Ground nuts": "Karanga", "Green grams": "Ndengu", "Cowpeas": "Kunde", "Peas (dry)": "Mbaazi",
    "Potatoes (Irish)": "Viazi", "Sweet potatoes": "Viazi vitamu", "Cassava": "Muhogo",
    "Tomatoes": "Nyanya", "Onions": "Vitunguu", "Cabbages": "Kabichi", "Kales": "Sukuma wiki",
    "Goats": "Mbuzi", "Tea (Mombasa)": "Chai (Mombasa)",
}

PRICETYPE_SW = {"Wholesale": "Jumla", "Retail": "Rejareja", "Export": "Nje ya nchi"}

MONTHS_SW = ["Januari", "Februari", "Machi", "Aprili", "Mei", "Juni",
             "Julai", "Agosti", "Septemba", "Oktoba", "Novemba", "Desemba"]


def unit_label(commodity: str | None, language: str = "en") -> str:
    if commodity in PER_HEAD:
        return "kichwa" if language == "sw" else "head"
    return "kg"


def crop_group(commodity: str) -> str:
    """All bean varieties fold into "Beans"; everything else is its own crop."""
    return "Beans" if commodity.startswith("Beans") else commodity


def bag_kg(commodity: str) -> int | None:
    return BAG_KG.get(crop_group(commodity))


def crop_name(commodity: str, language: str = "en") -> str:
    return CROP_SW.get(commodity, commodity) if language == "sw" else commodity


def pricetype_name(pricetype: str, language: str = "en") -> str:
    return PRICETYPE_SW.get(pricetype, pricetype) if language == "sw" else pricetype


def month_year(when, language: str = "en") -> str:
    """'September 2026' / 'Septemba 2026' from anything with .month and .year."""
    return f"{MONTHS_SW[when.month - 1]} {when.year}" if language == "sw" else f"{when:%B %Y}"


def fmt_price(price: float, commodity: str, language: str = "en") -> str:
    """'KES 4,050 / 90 kg bag (KES 45/kg)', or per kg / per head when there is no bag."""
    sw = language == "sw"
    if commodity in PER_HEAD:
        return f"KES {price:,.0f} " + ("kwa kichwa" if sw else "per head")
    per_kg = f"KES {price:,.0f}" + (" kwa kilo" if sw else "/kg")
    bag = bag_kg(commodity)
    if not bag:
        return per_kg
    return f"KES {price * bag:,.0f} " + (f"kwa gunia la kilo {bag}" if sw else f"/ {bag} kg bag") + f" ({per_kg})"


if __name__ == "__main__":
    from datetime import date

    assert fmt_price(45, "Maize") == "KES 4,050 / 90 kg bag (KES 45/kg)", fmt_price(45, "Maize")
    assert fmt_price(45, "Maize", "sw") == "KES 4,050 kwa gunia la kilo 90 (KES 45 kwa kilo)"
    assert fmt_price(60, "Tomatoes") == "KES 60/kg"
    assert fmt_price(8000, "Goats") == "KES 8,000 per head"
    assert bag_kg("Beans rosecoco") == 90 and crop_group("Beans (mixed)") == "Beans"
    assert month_year(date(2026, 9, 1), "sw") == "Septemba 2026"
    assert month_year(date(2026, 9, 1)) == "September 2026"
    print("units ok")
