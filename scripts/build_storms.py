"""Build StormEvent (child of County) and StormFatality (grandchild). Outputs: data/xplain/storm_event.csv, storm_fatality.csv
County (CZ_TYPE=C) events map directly. Zone (Z) events are attributed to EVERY county in the NWS zone (zone_county_count > 1 => divide sums by it).
Marine (M) events and unmatched geographies are dropped and logged."""
import rawpaths  # scripts/rawpaths.py: raw/<source>/<date> folders
import glob, re, pandas as pd, numpy as np
import ct_geo
R = f"{rawpaths.latest('storms')}/"
county = pd.read_csv("data/xplain/county.csv", dtype={"fips_str": str})
valid = set(county.fips_str)
st = pd.read_csv("ref/state_regions.csv", dtype=str)
fips2usps = dict(zip(st.state_fips, st.usps))

zc = pd.read_csv(f"{rawpaths.latest('nws_zones')}/bp16ap26.dbx", sep="|", dtype=str, header=None,
                 names=["usps","zone","cwa","name","state_zone","county","fips","tz","fe","lat","lon"])
zmap = zc.assign(zone_id=zc.usps + zc.zone.str.zfill(3))[["zone_id", "fips"]].drop_duplicates()
zmap["zone_county_count"] = zmap.groupby("zone_id").fips.transform("nunique")

def norm(x):
    return re.sub(r"\b(county|parish|city and borough|borough|census area|municipality|planning region)\b", "", str(x).lower()).replace("saint", "st").replace(".", "").replace("'", "").strip()
county["k"] = county.state + "|" + county.county_name.map(norm)
kmap = county.drop_duplicates("k", keep=False).set_index("k").fips_str   # only unambiguous names

def money(s):
    s = s.fillna("0").str.strip().str.upper().replace({"": "0"})
    mult = s.str[-1].map({"K": 1e3, "M": 1e6, "B": 1e9}).fillna(1)
    num = pd.to_numeric(s.str.replace(r"[KMB]$", "", regex=True), errors="coerce").fillna(0)
    return (num * mult).round().astype("int64")

cols = ["EVENT_ID","EPISODE_ID","CZ_NAME","STATE_FIPS","CZ_TYPE","CZ_FIPS","EVENT_TYPE","BEGIN_YEARMONTH","BEGIN_DAY","BEGIN_TIME",
        "DEATHS_DIRECT","DEATHS_INDIRECT","INJURIES_DIRECT","INJURIES_INDIRECT","DAMAGE_PROPERTY","DAMAGE_CROPS"]
d = pd.concat((pd.read_csv(f, dtype=str, usecols=cols, low_memory=False) for f in sorted(glob.glob(R + "StormEvents_details*.gz"))), ignore_index=True)
n_raw = len(d)
d["usps"] = d.STATE_FIPS.str.zfill(2).map(fips2usps)
d["zone_id"] = d.usps + d.CZ_FIPS.str.zfill(3)
c = d[d.CZ_TYPE == "C"].copy(); c["fips_str"] = c.STATE_FIPS.str.zfill(2) + c.CZ_FIPS.str.zfill(3); c["zone_county_count"] = 1; c["geo_type"] = "county"
z = d[d.CZ_TYPE == "Z"].merge(zmap, on="zone_id", how="left").rename(columns={"fips": "fips_str"}); z["geo_type"] = "zone"
# fallback for retired NWS zones: zone name == a single county name in the same state (e.g. LA|orleans, IL|cook)
nomatch = z.fips_str.isna() & z.usps.notna()
fb = (z.usps + "|" + z.CZ_NAME.map(norm)).map(kmap)
hit = nomatch & fb.notna()
z.loc[hit, "fips_str"] = fb[hit]; z.loc[hit, "zone_county_count"] = 1; z.loc[hit, "geo_type"] = "zone_name_match"
print("zone events recovered via name match:", int(hit.sum()))
dropped = {"marine": int((d.CZ_TYPE == "M").sum()), "zone_not_in_nws_table_or_name": int(z.fips_str.isna().sum())}
ev = pd.concat([c, z[z.fips_str.notna()]], ignore_index=True)
ev["fips_str"] = ev.fips_str.replace(ct_geo.renames())
ev, _ = ct_geo.expand_legacy(ev)      # Connecticut legacy counties -> every overlapping planning region (geo_basis marks them)
bad = ~ev.fips_str.isin(valid); dropped["fips_not_in_county_root(PR/territories/legacy)"] = int(bad.sum())
ev = ev[~bad]
ev["zone_county_count"] = ev.zone_county_count.astype(int)
ev = ev.drop_duplicates(["fips_str", "EVENT_ID"])
ev["zone_county_count"] = ev.groupby("EVENT_ID").fips_str.transform("nunique").astype(int)   # counties an event is attributed to (divide sums by this)
tt = ev.BEGIN_TIME.fillna("0").str.zfill(4).str[-4:]; hh = tt.str[:2].astype(int).clip(0, 23)
ev["begin_ts"] = (ev.BEGIN_YEARMONTH.str[:4] + "-" + ev.BEGIN_YEARMONTH.str[4:6] + "-" + ev.BEGIN_DAY.str.zfill(2))
out = pd.DataFrame({
    "fips": ev.fips_str.astype(int), "event_id": ev.EVENT_ID.astype("int64"), "episode_id": pd.to_numeric(ev.EPISODE_ID, errors="coerce").fillna(0).astype("int64"),
    "event_type": ev.EVENT_TYPE, "begin_date": ev.begin_ts, "begin_hour": hh,
    "geo_type": ev.geo_type, "geo_basis": ev.geo_basis, "zone_county_count": ev.zone_county_count,
    "deaths_direct": ev.DEATHS_DIRECT.fillna("0").astype(int), "deaths_indirect": ev.DEATHS_INDIRECT.fillna("0").astype(int),
    "injuries_direct": ev.INJURIES_DIRECT.fillna("0").astype(int), "injuries_indirect": ev.INJURIES_INDIRECT.fillna("0").astype(int),
    "damage_property_usd": money(ev.DAMAGE_PROPERTY), "damage_crops_usd": money(ev.DAMAGE_CROPS),
}).sort_values(["fips", "begin_date", "event_id"])
out.to_csv("data/xplain/storm_event.csv", index=False)
print(f"events raw {n_raw:,} -> county-event rows {len(out):,} ({out.event_id.nunique():,} unique events)")
print("dropped:", dropped)

fat = pd.concat((pd.read_csv(f, dtype=str, low_memory=False) for f in sorted(glob.glob(R + "StormEvents_fatalities*.gz"))), ignore_index=True)
fk = ev[["EVENT_ID", "fips_str", "zone_county_count"]].drop_duplicates()
fj = fat.merge(fk, on="EVENT_ID", how="inner")
print(f"fatalities raw {len(fat):,}; matched {fat.EVENT_ID.isin(fk.EVENT_ID).sum():,} to an event with a county")
fo = pd.DataFrame({
    "fips": fj.fips_str.astype(int), "event_id": fj.EVENT_ID.astype("int64"), "fatality_id": fj.FATALITY_ID.astype("int64"),
    "fatality_type": fj.FATALITY_TYPE.map({"D": "direct", "I": "indirect"}).fillna("unknown"),
    "age": pd.to_numeric(fj.FATALITY_AGE, errors="coerce").fillna(-1).astype(int),   # -1 = unknown
    "sex": fj.FATALITY_SEX.fillna("U"), "location": fj.FATALITY_LOCATION.fillna("Unknown"),
    "zone_county_count": fj.zone_county_count.astype(int),
}).sort_values(["fips", "event_id", "fatality_id"])
assert not fo.duplicated(["fips", "event_id", "fatality_id"]).any()
fo.to_csv("data/xplain/storm_fatality.csv", index=False)
print(f"fatality rows {len(fo):,}")
raw_f = len(fat); kept_f = fat.EVENT_ID.isin(fk.EVENT_ID).sum()
print(f"CONTROL fatality events kept: {kept_f:,}/{raw_f:,} = {kept_f/raw_f:.1%} (rest: marine, territories, multi-county zones with unresolved retired codes)")
