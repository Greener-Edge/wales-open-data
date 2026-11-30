"""Wales's food and drink trade, 2019 onwards, from HMRC's Regional Trade in Goods Statistics (RTS) custom table:
Wales, SITC sections 0 and 1, by division, partner country, flow and quarter (Open Government Licence).
Also runs Wales's food imports through the same country risk scores as the UK food site."""
import pandas as pd, pycountry, json, os
from common import raw, write_json, OUT

d = pd.read_csv(raw("hmrc_rts_wales_food_2019_2025.csv"), encoding="utf-8-sig")
d["v"] = pd.to_numeric(d["Value (£ 000's)"], errors="coerce").fillna(0)          # £ thousand
d["flow"] = d["Flow Type"].str[:3].map({"Exp": "exp", "Imp": "imp"})
d = d[~d["SITC2"].str.startswith("12")]   # food and drink only: drop tobacco (division 12)
FIX = {"Irish Republic": "IRL", "USA": "USA", "Russia": "RUS", "South Korea": "KOR", "Korea South": "KOR", "Taiwan": "TWN", "Vietnam": "VNM",
       "Czech Republic": "CZE", "Czechia": "CZE", "Turkey": "TUR", "Iran": "IRN", "Hong Kong": "HKG", "Macao": "MAC", "Bolivia": "BOL", "Venezuela": "VEN",
       "Tanzania": "TZA", "Moldova": "MDA", "Syria": "SYR", "Laos": "LAO", "Ivory Coast": "CIV", "Cote d'Ivoire": "CIV", "Congo (Dem. Rep.)": "COD", "Netherlands": "NLD", "Congo (Republic)": "COG", "Equat Guinea": "GNQ", "Trinidad:Tobago": "TTO"}
def iso3(n):
    if n in FIX: return FIX[n]
    try: return pycountry.countries.lookup(n).alpha_3
    except LookupError:
        try: return pycountry.countries.search_fuzzy(n)[0].alpha_3
        except LookupError: return None
names = d["Country"].dropna().unique(); ISO = {n: iso3(n) for n in names}
unmatched = sorted(n for n, i in ISO.items() if not i)
d["iso"] = d["Country"].map(ISO)
years = sorted(int(y) for y in d["Year"].unique())
by_year = {f: {int(y): round(v / 1000, 1) for y, v in d[d.flow == f].groupby("Year").v.sum().items()} for f in ("exp", "imp")}
last, prev, first = years[-1], years[-2], years[0]
def div_name(s): return s.split(" - ", 1)[1] if " - " in s else s
cats = []
for div, g in d.groupby("SITC2"):
    row = {"code": div[:2], "n": div_name(div)}
    for f in ("exp", "imp"):
        for y in (first, prev, last): row[f"{f}{y}"] = round(g[(g.flow == f) & (g.Year == y)].v.sum() / 1000, 1)
    cats.append(row)
partners = {}
for f in ("exp", "imp"):
    x = d[(d.flow == f) & (d.Year == last)].groupby(["Country", "EU / NON EU"]).v.sum().sort_values(ascending=False)
    partners[f] = [{"n": c, "iso": ISO.get(c), "eu": e == "EU", "v": round(v / 1000, 1)} for (c, e), v in x.items() if v > 0]
eu_share = {f: round(d[(d.flow == f) & (d.Year == last) & (d["EU / NON EU"] == "EU")].v.sum() / d[(d.flow == f) & (d.Year == last)].v.sum(), 3) for f in ("exp", "imp")}
food = json.load(open(os.path.join(OUT, "food.json")))["c"]
imp = d[(d.flow == "imp") & (d.Year == last)].groupby("iso").v.sum()
known = {i: v for i, v in imp.items() if i in food}
T = sum(known.values())
risk = {"coverage": round(T / imp.sum(), 3),
        "water": round(sum(v for i, v in known.items() if food[i].get("w", -1) >= 3) / T, 3),
        "drought": round(sum(v for i, v in known.items() if food[i].get("dr", -1) >= 3) / T, 3)}
out = {"years": years, "by_year": by_year, "cats": cats, "partners": partners, "eu_share": eu_share, "risk": risk, "unit": "£ million",
       "source": "HMRC Regional Trade in Goods Statistics, custom table (Wales, SITC 0 and 1 excluding tobacco), downloaded 30 November 2026",
       "unmatched_countries": unmatched}
print(f"Wales food and drink exports {last}: £{by_year['exp'][last]}m (vs {prev}: £{by_year['exp'][prev]}m; {first}: £{by_year['exp'][first]}m); imports £{by_year['imp'][last]}m; "
      f"EU share of exports {eu_share['exp']*100:.0f}%; imports from water-stressed countries {risk['water']*100:.0f}%; unmatched: {unmatched}")
write_json("wales-trade.json", out)
