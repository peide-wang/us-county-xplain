"""Build the County root object. Output: data/xplain/county.csv"""
import rawpaths  # scripts/rawpaths.py: raw/<source>/<date> folders
import pandas as pd

gaz = pd.read_csv(f"{rawpaths.latest('gazetteer')}/2024_Gaz_counties_national.txt", sep="\t", dtype=str)
gaz.columns = [c.strip() for c in gaz.columns]
gaz = gaz.rename(columns={"GEOID": "fips_str", "NAME": "county_name", "USPS": "state"})
reg = pd.read_csv("ref/state_regions.csv", dtype=str)

rucc = pd.read_csv(f"{rawpaths.latest('rucc')}/rucc2023.csv", dtype=str, encoding="latin-1")
rucc = rucc.pivot(index="FIPS", columns="Attribute", values="Value").reset_index()
rucc = rucc.rename(columns={"FIPS": "fips_str", "RUCC_2023": "rucc_2023", "Description": "rucc_desc",
                            "Population_2020": "pop_2020"})

df = gaz.merge(reg[["usps", "region", "division"]], left_on="state", right_on="usps", how="inner")
df = df.merge(rucc[["fips_str", "rucc_2023", "rucc_desc", "pop_2020"]], on="fips_str", how="left")

out = pd.DataFrame({
    "fips": df.fips_str.astype(int),          # INT key, 01001 -> 1001
    "fips_str": df.fips_str,
    "county_name": df.county_name,
    "state": df.state,
    "region": df.region,
    "division": df.division,
    "land_sqmi_x10": (df.ALAND_SQMI.astype(float) * 10).round().astype(int),
    "lat_x10000": (df.INTPTLAT.astype(float) * 10000).round().astype(int),
    "lon_x10000": (df.INTPTLONG.astype(float) * 10000).round().astype(int),
    "rucc_2023": df.rucc_2023.fillna("unknown"),
    "metro": df.rucc_2023.map(lambda v: "unknown" if pd.isna(v) else ("metro" if int(v) <= 3 else "nonmetro")),
    "pop_2020": pd.to_numeric(df.pop_2020, errors="coerce").fillna(0).astype(int),
})
assert out.fips.is_unique
out.to_csv("data/xplain/county.csv", index=False)
print(len(out), "counties;", (out.rucc_2023 == "unknown").sum(), "without RUCC;", out.state.nunique(), "states")
print(out.groupby("metro").size())
