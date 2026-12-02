"""Build DemographyYear (child of County) from ACS 5-year releases 2012-2024. Output: data/xplain/demography_year.csv
Key: [fips, release_year]. release_year = last year of the 5-year window (2024 = 2020-2024); windows overlap -> compare non-overlapping releases.
Counts are INT; shares x10 (tenths of a percent); Gini x1000. Census sentinels (<= -222222222) become empty."""
import rawpaths  # scripts/rawpaths.py: raw/<source>/<date> folders
import json, glob, pandas as pd, numpy as np
county = pd.read_csv("data/xplain/county.csv", dtype={"fips_str": str}); valid = set(county.fips_str)
rng = lambda t, a, b: [f"{t}_{i:03d}E" for i in range(a, b + 1)]
pct = lambda n, d: (n / d.where(d > 0) * 1000).round()
frames, unmatched = [], {}
for f in sorted(glob.glob(f"{rawpaths.latest('acs')}/acs5_*.json")):
    y = int(f[-9:-5]); j = json.load(open(f))
    parts = []
    for kind in ("detail", "subject"):
        c = pd.DataFrame(j[kind]["rows"], columns=j[kind]["cols"])
        c["fips_str"] = c.state + c.county
        parts.append(c.drop(columns=["NAME", "state", "county"]).set_index("fips_str"))
    d = parts[0].join(parts[1], how="outer").apply(pd.to_numeric, errors="coerce")
    d[d <= -222222222] = np.nan
    for v in ["B28002_001E","B28002_004E","S2701_C01_001E","S2701_C04_001E"]:
        if v not in d: d[v] = np.nan
    bad = ~d.index.isin(valid); unmatched[y] = int(bad.sum()); d = d[~bad]
    g = lambda cols: d[cols].sum(axis=1, min_count=len(cols))
    o = pd.DataFrame(index=d.index)
    o["release_year"] = y; o["period"] = f"{y-4}-{y}"
    o["pop"] = d.B01003_001E; o["median_age_x10"] = (d.B01002_001E * 10).round()
    o["median_hh_income"] = d.B19013_001E; o["median_hh_income_moe"] = d.B19013_001M; o["per_capita_income"] = d.B19301_001E
    o["poverty_rate_x10"] = pct(d.B17001_002E, d.B17001_001E)
    o["bachelors_plus_pct_x10"] = pct(g(rng("B15003", 22, 25)), d.B15003_001E)
    o["no_hs_diploma_pct_x10"] = pct(g(rng("B15003", 2, 16)), d.B15003_001E)
    o["median_home_value"] = d.B25077_001E; o["median_gross_rent"] = d.B25064_001E
    o["vacancy_rate_x10"] = pct(d.B25002_003E, d.B25002_001E); o["renter_share_x10"] = pct(d.B25003_003E, d.B25003_001E)
    o["drove_alone_pct_x10"] = pct(d.B08301_003E, d.B08301_001E); o["transit_pct_x10"] = pct(d.B08301_010E, d.B08301_001E)
    o["work_from_home_pct_x10"] = pct(d.B08301_021E, d.B08301_001E)
    for name, col in (("white_nh", "B03002_003E"), ("black_nh", "B03002_004E"), ("asian_nh", "B03002_006E"), ("hispanic", "B03002_012E")):
        o[name + "_pct_x10"] = pct(d[col], d.B03002_001E if "B03002_001E" in d else d.B01003_001E)
    o["age65plus_pct_x10"] = pct(g(rng("B01001", 20, 25) + rng("B01001", 44, 49)), d.B01003_001E)
    o["under18_pct_x10"] = pct(g(rng("B01001", 3, 6) + rng("B01001", 27, 30)), d.B01003_001E)
    o["broadband_pct_x10"] = pct(d.B28002_004E, d.B28002_001E)
    o["uninsured_pct_x10"] = pct(d.S2701_C04_001E, d.S2701_C01_001E)
    if y <= 2014: o["uninsured_pct_x10"] = np.nan   # S2701_C04 has a different meaning in the 2012-2014 vintages (values ~85%): not comparable, blanked
    o["gini_x1000"] = (d.B19083_001E * 1000).round()
    frames.append(o.reset_index())
out = pd.concat(frames, ignore_index=True)
out["fips"] = out.fips_str.astype(int)
num = [c for c in out.columns if c not in ("fips_str", "period", "release_year", "fips")]
out[num] = out[num].astype("Int64")
out = out[["fips", "release_year", "period"] + num].sort_values(["fips", "release_year"])
assert not out.duplicated(["fips", "release_year"]).any()
out.to_csv("data/xplain/demography_year.csv", index=False)
print(len(out), "rows;", out.fips.nunique(), "counties;", out.release_year.min(), "-", out.release_year.max())
print("rows not in County root by release:", unmatched)
print("coverage by release (counties):", out.groupby("release_year").size().to_dict())
print("null share of selected columns:", (out[["median_hh_income", "broadband_pct_x10", "uninsured_pct_x10", "poverty_rate_x10"]].isna().mean() * 100).round(1).to_dict())
print(out[["pop", "poverty_rate_x10", "median_hh_income", "bachelors_plus_pct_x10", "uninsured_pct_x10", "gini_x1000"]].describe().loc[["min", "max"]].to_string())
