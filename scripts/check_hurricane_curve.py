"""Cross-check outside XOE: average unemployment rate (and change vs month -24..-13 baseline) by months from the nearest hurricane DR declaration.
Mirrors the XOE definition: reference = hurricane DR declarations of that county; each labor month -> nearest declaration (TO_NEAREST)."""
import numpy as np, pandas as pd
dec = pd.read_csv("data/xplain/declaration.csv", usecols=["fips", "decl_type", "incident_type", "decl_date"])
dec = dec[(dec.incident_type == "Hurricane") & (dec.decl_type == "DR")]
dec["m"] = pd.to_datetime(dec.decl_date).dt.year * 12 + pd.to_datetime(dec.decl_date).dt.month
lab = pd.read_csv("data/xplain/labor_month.csv", usecols=["fips", "year", "month", "unemp_rate_x10"])
lab["m"] = lab.year * 12 + lab.month
rows = []
for f, g in lab[lab.fips.isin(dec.fips.unique())].groupby("fips"):
    refs = np.sort(dec[dec.fips == f].m.unique()); m = g.m.values
    idx = np.abs(m[:, None] - refs[None, :]).argmin(axis=1); rel = m - refs[idx]
    rows.append(pd.DataFrame({"fips": f, "rel": rel, "rate": g.unemp_rate_x10.values / 10}))
r = pd.concat(rows); r = r[r.rel.between(-24, 24)]
print("counties with a hurricane DR:", dec.fips.nunique(), "| county-months in window:", len(r))
c = r.groupby("rel").rate.agg(["mean", "count"]).round(2)
# average unemployment per relative month, anchored to each county's own baseline (-24..-13) to remove county level differences
base = r[r.rel.between(-24, -13)].groupby("fips").rate.mean().rename("base")
r = r.join(base, on="fips"); r["delta"] = r.rate - r.base
c["mean_delta_vs_baseline_pp"] = r.groupby("rel").delta.mean().round(2)
print(c.loc[[-24, -12, -6, -1, 0, 1, 2, 3, 6, 12, 18, 24]].to_string())
