"""Build LaborMonth (child of County) from BLS LAUS county series, 1990-latest. Output: data/xplain/labor_month.csv
Series id = LAUCN + county FIPS(5) + 00000000 + measure(2). Rates stored x10 (INT). M13 (annual average) dropped."""
import rawpaths  # scripts/rawpaths.py: raw/<source>/<date> folders
import pandas as pd
county = pd.read_csv("data/xplain/county.csv", dtype={"fips_str": str}); valid = set(county.fips_str)
d = pd.read_csv(f"{rawpaths.latest('laus')}/la.data.64.County", sep="\t", dtype=str)
d.columns = [c.strip() for c in d.columns]   # header names are space-padded
d = d[["series_id", "year", "period", "value"]]
for c in d.columns: d[c] = d[c].str.strip()
d["fips_str"] = d.series_id.str[5:10]; d["measure"] = d.series_id.str[-2:]
d = d[d.period.between("M01", "M12")]
d["value"] = pd.to_numeric(d.value, errors="coerce")
d = d[d.measure.isin(["03", "04", "05", "06"])].dropna(subset=["value"])
bad = ~d.fips_str.isin(valid)
print("rows not in County root:", int(bad.sum()), "| fips:", sorted(d[bad].fips_str.unique())[:6], "... states:", sorted(d[bad].fips_str.str[:2].unique()))
d = d[~bad]
name = {"03": "unemp_rate_x10", "04": "unemployed", "05": "employed", "06": "labor_force"}
d["col"] = d.measure.map(name)
d.loc[d.measure == "03", "value"] = d.value * 10
w = d.pivot_table(index=["fips_str", "year", "period"], columns="col", values="value", aggfunc="first").reset_index()
w["month"] = w.period.str[1:].astype(int); w["year"] = w.year.astype(int)
w["fips"] = w.fips_str.astype(int); w["year_month"] = w.year * 100 + w.month
w["month_date"] = w.year.astype(str) + "-" + w.month.astype(str).str.zfill(2) + "-01"
m = list(name.values()); w[m] = w[m].round().astype("Int64")
out = w[["fips", "year_month", "month_date", "year", "month"] + m].sort_values(["fips", "year_month"])
assert not out.duplicated(["fips", "year_month"]).any()
out.to_csv("data/xplain/labor_month.csv", index=False)
print(len(out), "rows;", out.fips.nunique(), "counties;", out.month_date.min(), "->", out.month_date.max())
print("root counties without labor data:", sorted(valid - set(out.fips.astype(str).str.zfill(5))))
print(out[["unemp_rate_x10"]].describe().loc[["min", "max"]].T.to_string())
