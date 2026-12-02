"""Build Crash > Vehicle > Person from NHTSA FARS 2015-2024. Outputs: data/xplain/crash.csv, vehicle.csv, person.csv
Keys: crash [fips, crash_id]; vehicle [fips, crash_id, veh_no]; person [fips, crash_id, veh_no, per_no].
crash_id = year*1e6 + ST_CASE (ST_CASE restarts every year). Persons without a vehicle row (pedestrians, cyclists: VEH_NO 0 or an unlisted vehicle)
get a placeholder vehicle (vehicle_record='placeholder') so every person has a parent. FARS sentinels (88/98/99, 997-999, ...) become empty. ALC_RES is in thousandths g/dL (0-940); 995-999 are codes (not reported / test not given / results unknown / positive without value / unknown if tested) -> empty."""
import rawpaths  # scripts/rawpaths.py: raw/<source>/<date> folders
import pandas as pd, numpy as np
import ct_geo
R = f"{rawpaths.latest('fars')}/"
county = pd.read_csv("data/xplain/county.csv", dtype={"fips_str": str}); valid = set(county.fips_str)
YEARS = range(2015, 2025)
REN = dict(pd.read_csv("ref/fips_renames.csv", dtype=str)[["old_fips", "new_fips"]].values)   # county renames that are 1:1
raw_fatals = {}

def rd(y, t, cols):
    df = pd.read_csv(f"{R}{y}/{t}.csv", encoding="latin-1", dtype=str, low_memory=False, keep_default_na=False, na_values=[""])
    df.columns = [c.replace("\u00ef\u00bb\u00bf", "").replace("\ufeff", "").strip() for c in df.columns]   # strip UTF-8 BOM read as latin-1
    missing = [c for c in cols if c not in df.columns]
    for c in missing: df[c] = np.nan
    return df[cols], missing

def num(s, bad=()):
    x = pd.to_numeric(s, errors="coerce"); return x.mask(x.isin(bad))

A_COLS = ["STATE","ST_CASE","COUNTY","YEAR","MONTH","DAY","HOUR","MINUTE","LATITUDE","LONGITUD","FATALS","VE_TOTAL","PERSONS","PEDS",
          "DAY_WEEKNAME","RUR_URBNAME","FUNC_SYSNAME","MAN_COLLNAME","HARM_EVNAME","LGT_CONDNAME","WEATHERNAME","WRK_ZONENAME","TYP_INTNAME","REL_ROADNAME",
          "NOT_HOUR","NOT_MIN","ARR_HOUR","ARR_MIN","HOSP_HR","HOSP_MN"]
V_COLS = ["STATE","ST_CASE","VEH_NO","BODY_TYPNAME","MOD_YEAR","TRAV_SP","SPEEDRELNAME","VSPD_LIM","DEATHS","HIT_RUNNAME","ROLLOVERNAME","FIRE_EXPNAME","VEH_NO"]
V_COLS = list(dict.fromkeys(V_COLS))
P_COLS = ["STATE","ST_CASE","VEH_NO","PER_NO","AGE","SEXNAME","PER_TYPNAME","INJ_SEVNAME","INJ_SEV","SEAT_POSNAME","REST_USENAME","ALC_RES","DRINKINGNAME","DRUGSNAME","EJECTIONNAME","LAG_HRS"]

crashes, vehicles, persons, log = [], [], [], {}
for y in YEARS:
    a, ma = rd(y, "accident", A_COLS); v, mv = rd(y, "vehicle", V_COLS); p, mp = rd(y, "person", P_COLS)
    if ma or mv or mp: log[y] = {"accident": ma, "vehicle": mv, "person": mp}
    a["fips_str"] = a.STATE.str.zfill(2) + a.COUNTY.str.zfill(3); a["crash_id"] = y * 1_000_000 + a.ST_CASE.astype(int)
    a["fips_str"] = a.fips_str.replace(REN); raw_fatals[y] = int(num(a.FATALS).sum())
    # Connecticut: FARS still uses the 8 legacy counties -> place each crash in its planning region by GPS point; largest-overlap region if no valid point
    a["geo_basis"] = "county"; ctm = a.fips_str.isin(ct_geo.OLD_CT)
    if ctm.any():
        reg = ct_geo.locate(num(a.loc[ctm, "LATITUDE"], [77.7777, 88.8888, 99.9999]).values, num(a.loc[ctm, "LONGITUD"], [777.7777, 888.8888, 999.9999]).values)
        fb = a.loc[ctm, "fips_str"].map(ct_geo.largest_region()).values; hit = pd.notna(reg)
        a.loc[ctm, "geo_basis"] = np.where(hit, "ct_point_in_region", "ct_largest_overlap_fallback"); a.loc[ctm, "fips_str"] = np.where(hit, reg, fb)
    ok = a.fips_str.isin(valid); log.setdefault(y, {})["crashes_dropped_fips"] = a.loc[~ok, "fips_str"].value_counts().to_dict()
    a = a[ok]
    # time of day and EMS intervals (minutes, wrapped over midnight; 88/98/99 and 999 = not applicable/unknown)
    hr = num(a.HOUR, [99]); mn = num(a.MINUTE, [99]); crash_min = hr * 60 + mn
    def clock(h, m): return num(h, [88, 98, 99]) * 60 + num(m, [88, 98, 99])
    def gap(t0, t1): d = (t1 - t0) % 1440; return d.mask(d > 720)    # gaps over 12 h treated as unreliable
    c = pd.DataFrame({
        "fips": a.fips_str.astype(int), "crash_id": a.crash_id, "year": y,
        "geo_basis": a.geo_basis, "crash_date": f"{y}-" + a.MONTH.str.zfill(2) + "-" + a.DAY.str.zfill(2), "crash_hour": hr, "crash_minute": mn,
        "weekday": a.DAY_WEEKNAME, "fatals": num(a.FATALS), "vehicles_total": num(a.VE_TOTAL), "persons_total": num(a.PERSONS), "pedestrians": num(a.PEDS),
        "rural_urban": a.RUR_URBNAME, "road_function": a.FUNC_SYSNAME, "manner_of_collision": a.MAN_COLLNAME, "first_harmful_event": a.HARM_EVNAME,
        "light_condition": a.LGT_CONDNAME, "weather": a.WEATHERNAME, "work_zone": a.WRK_ZONENAME, "intersection_type": a.TYP_INTNAME, "relation_to_road": a.REL_ROADNAME,
        "lat_x10000": (num(a.LATITUDE, [77.7777, 88.8888, 99.9999]) * 10000).round(), "lon_x10000": (num(a.LONGITUD, [777.7777, 888.8888, 999.9999]) * 10000).round(),
        "ems_notified_min": gap(crash_min, clock(a.NOT_HOUR, a.NOT_MIN)), "ems_arrival_min": gap(crash_min, clock(a.ARR_HOUR, a.ARR_MIN)),
        "ems_to_hospital_min": gap(crash_min, clock(a.HOSP_HR, a.HOSP_MN)),
    })
    crashes.append(c)
    keep = set(a.crash_id)
    v["crash_id"] = y * 1_000_000 + v.ST_CASE.astype(int); v = v[v.crash_id.isin(keep)]
    v["fips_str"] = v.STATE.str.zfill(2) + v.crash_id.map(dict(zip(a.crash_id, a.fips_str))).str[2:]
    vv = pd.DataFrame({"fips": v.fips_str.astype(int), "crash_id": v.crash_id, "veh_no": v.VEH_NO.astype(int), "vehicle_record": "listed",
        "body_type": v.BODY_TYPNAME, "model_year": num(v.MOD_YEAR, [9998, 9999]), "travel_speed_mph": num(v.TRAV_SP, [997, 998, 999]),
        "speed_limit_mph": num(v.VSPD_LIM, [98, 99]), "deaths_in_vehicle": num(v.DEATHS), "speeding_related": v.SPEEDRELNAME,
        "hit_and_run": v.HIT_RUNNAME, "rollover": v.ROLLOVERNAME, "fire_explosion": v.FIRE_EXPNAME})
    vehicles.append(vv)
    p["crash_id"] = y * 1_000_000 + p.ST_CASE.astype(int); p = p[p.crash_id.isin(keep)]
    fm = dict(zip(a.crash_id, a.fips_str)); p["fips_str"] = p.crash_id.map(fm)
    pp = pd.DataFrame({"fips": p.fips_str.astype(int), "crash_id": p.crash_id, "veh_no": p.VEH_NO.astype(int), "per_no": p.PER_NO.astype(int),
        "age": num(p.AGE, [998, 999]), "sex": p.SEXNAME, "person_type": p.PER_TYPNAME, "injury_severity": p.INJ_SEVNAME, "fatal": np.where(p.INJ_SEV == "4", "yes", "no"),
        "seat_position": p.SEAT_POSNAME, "restraint_use": p.REST_USENAME, "bac_x1000": num(p.ALC_RES, [995, 996, 997, 998, 999]),
        "drinking": p.DRINKINGNAME, "drugs": p.DRUGSNAME, "ejection": p.EJECTIONNAME, "hours_to_death": num(p.LAG_HRS, [999])})
    persons.append(pp)

C = pd.concat(crashes, ignore_index=True); V = pd.concat(vehicles, ignore_index=True); P = pd.concat(persons, ignore_index=True)
# placeholder vehicles for persons without a vehicle row
have = set(zip(V.crash_id, V.veh_no)); need = P[[(c, n) not in have for c, n in zip(P.crash_id, P.veh_no)]][["fips", "crash_id", "veh_no"]].drop_duplicates()
ph = need.assign(vehicle_record="placeholder", body_type="No vehicle record (non-motorist / unlisted vehicle)")
V = pd.concat([V, ph], ignore_index=True)
assert not V.duplicated(["fips", "crash_id", "veh_no"]).any() and not P.duplicated(["fips", "crash_id", "veh_no", "per_no"]).any()
assert set(zip(P.crash_id, P.veh_no)) <= set(zip(V.crash_id, V.veh_no))
for df in (C, V, P):
    n = [c for c in df.columns if df[c].dtype.kind == "f"]; df[n] = df[n].round().astype("Int64")
C.sort_values(["fips", "crash_id"]).to_csv("data/xplain/crash.csv", index=False)
V.sort_values(["fips", "crash_id", "veh_no"]).to_csv("data/xplain/vehicle.csv", index=False)
P.sort_values(["fips", "crash_id", "veh_no", "per_no"]).to_csv("data/xplain/person.csv", index=False)
print(f"crash {len(C):,} | vehicle {len(V):,} (placeholders {len(ph):,}) | person {len(P):,}")
print("columns missing in some years:", {y: v for y, v in log.items() if any(k != 'crashes_dropped_fips' and v[k] for k in v)})
print("crashes dropped for FIPS not in County root:", {y: v["crashes_dropped_fips"] for y, v in log.items() if v.get("crashes_dropped_fips")})
f = C.groupby("year").agg(crashes=("crash_id", "size"), fatals=("fatals", "sum")); f["person_fatal"] = P.assign(y=P.crash_id // 1_000_000).query("fatal=='yes'").groupby("y").size()
f["raw_fatals"] = pd.Series(raw_fatals); f["kept_pct"] = (f.fatals / f.raw_fatals * 100).round(2)
print(f.to_string())
for c in ("ems_notified_min", "ems_arrival_min", "ems_to_hospital_min"): print(c, "non-null %:", round(C[c].notna().mean() * 100, 1), "median:", C[c].median())
