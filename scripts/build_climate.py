"""Build ClimateMonth (child of County) from NOAA nClimDiv county files, 1950-latest complete month.
Row id = NCDC state(2) + county FIPS(3) + element(2) + year(4); 12 monthly values; -99.9 = missing. Units: degF / inches / degree-days; stored x10 as INT."""
import rawpaths  # scripts/rawpaths.py: raw/<source>/<date> folders
import glob, numpy as np, pandas as pd
import ct_geo
D = f"{rawpaths.latest('nclimdiv')}/"
NCDC = {"01":"01","02":"04","03":"05","04":"06","05":"08","06":"09","07":"10","08":"12","09":"13","10":"16","11":"17","12":"18","13":"19","14":"20",
        "15":"21","16":"22","17":"23","18":"24","19":"25","20":"26","21":"27","22":"28","23":"29","24":"30","25":"31","26":"32","27":"33","28":"34",
        "29":"35","30":"36","31":"37","32":"38","33":"39","34":"40","35":"41","36":"42","37":"44","38":"45","39":"46","40":"47","41":"48","42":"49",
        "43":"50","44":"51","45":"53","46":"54","47":"55","48":"56","49":"15","50":"02"}
county = pd.read_csv("data/xplain/county.csv", dtype={"fips_str": str}); valid = set(county.fips_str)
parts = {}
for el, name in [("tmpc","temp_avg_f_x10"),("tmax","temp_max_f_x10"),("tmin","temp_min_f_x10"),("pcpn","precip_in_x100"),("cddc","cdd"),("hddc","hdd"),("pdsi","pdsi_x100")]:
    rows = []
    for ln in open(glob.glob(D + f"climdiv-{el}cy-*")[0]):
        rid, vals = ln[:11], ln[11:].split()
        y = int(rid[7:11])
        if y < 1950: continue
        f = NCDC.get(rid[:2], "??") + rid[2:5]
        for m, v in enumerate(vals, 1):
            rows.append((f, y, m, float(v)))
    df = pd.DataFrame(rows, columns=["fips_str","year","month",name])
    df = df[~df[name].isin([-99.9, -9.99, -99.99, -9999.0])]   # per-element missing sentinels
    scale = 100 if el in ("pcpn","pdsi") else (10 if el in ("tmpc","tmax","tmin") else 1)
    df[name] = (df[name] * scale).round().astype(int)
    parts[el] = df.set_index(["fips_str","year","month"])[name]
w = pd.concat(parts.values(), axis=1).reset_index()
# Connecticut: nClimDiv uses the 8 legacy counties. Each planning region gets the area-weighted mean of the legacy-county values that overlap it.
_m = [c for c in w.columns if c not in ("fips_str", "year", "month")]
_o = w[w.fips_str.isin(ct_geo.OLD_CT)].merge(ct_geo.crosswalk(), left_on="fips_str", right_on="old_fips")
_g = [_o.new_fips, _o.year, _o.month]; _ct = {}
for c in _m:
    num = (_o[c].astype(float) * _o.share_of_new).groupby(_g).sum(min_count=1); den = _o.share_of_new.where(_o[c].notna()).groupby(_g).sum(min_count=1)
    _ct[c] = (num / den).round()
_ct = pd.DataFrame(_ct).reset_index().rename(columns={"new_fips": "fips_str"})
_ct["ct_weighted"] = True
w = pd.concat([w[~w.fips_str.isin(ct_geo.OLD_CT)], _ct], ignore_index=True)
bad = ~w.fips_str.isin(valid)
print("rows not matching County root:", int(bad.sum()), "states:", sorted(w[bad].fips_str.str[:2].unique())[:10])
w = w[~bad]
meas = [c for c in w.columns if c not in ('fips_str','year','month','ct_weighted')]
w = w.dropna(subset=meas, how='all')   # months not yet published
w[meas] = w[meas].astype('Int64')
w["geo_basis"] = np.where(w.pop("ct_weighted").eq(True), "ct_area_weighted_legacy_counties", "county")
w["fips"] = w.fips_str.astype(int)
w["month_date"] = w.year.astype(str) + "-" + w.month.astype(str).str.zfill(2) + "-01"
w = w.rename(columns={"year": "year", "month": "month"})
w["year_month"] = w.year * 100 + w.month   # INT primary key (a pre-1970 date key is rejected by XOE: negative epoch)
cols = ["fips","year_month","month_date","year","month","temp_avg_f_x10","temp_max_f_x10","temp_min_f_x10","precip_in_x100","cdd","hdd","pdsi_x100","geo_basis"]
w = w[cols].sort_values(["fips","month_date"])
assert not w.duplicated(["fips","month_date"]).any()
w.to_csv("data/xplain/climate_month.csv", index=False)
print(len(w), "rows;", w.fips.nunique(), "counties; last month:", w.month_date.max())
print("counties of root with no climate data:", sorted(set(county.fips_str) - set(w.fips.astype(str).str.zfill(5)))[:12])
