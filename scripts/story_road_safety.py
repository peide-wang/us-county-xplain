"""All numbers for the road-safety story, computed from data/xplain/*.csv. Output: docs/story_road_safety_data.json (+ printed summary).
Rates = FARS deaths 2015-2024 / 2020 population / 10 years x 100,000. FARS only contains fatal crashes."""
import json, numpy as np, pandas as pd
K = pd.read_csv("data/xplain/county.csv", usecols=["fips","state","metro","rucc_2023","pop_2020","county_name","region"])
C = pd.read_csv("data/xplain/crash.csv", keep_default_na=False, na_values=[""], low_memory=False)
P = pd.read_csv("data/xplain/person.csv", keep_default_na=False, na_values=[""], low_memory=False)
V = pd.read_csv("data/xplain/vehicle.csv", keep_default_na=False, na_values=[""], low_memory=False)
H = pd.read_csv("data/xplain/hospital.csv", keep_default_na=False, na_values=[""], low_memory=False)
A = pd.read_csv("data/xplain/demography_year.csv"); A = A[A.release_year == 2024]
R = {}; YEARS = 10; r1 = lambda x, n=1: round(float(x), n)
deaths = C.groupby("fips").fatals.sum().rename("deaths").reset_index()
k = K.merge(deaths, on="fips", how="left").fillna({"deaths": 0}); k["rate"] = k.deaths / k.pop_2020 * 1e5 / YEARS
R["scope"] = {"crashes": int(len(C)), "deaths": int(C.fatals.sum()), "years": "2015-2024", "counties": int(len(K)), "states": int(K.state.nunique()), "population_2020": int(K.pop_2020.sum())}
g = k.groupby("rucc_2023").agg(deaths=("deaths", "sum"), pop=("pop_2020", "sum"), counties=("fips", "size")); g["rate"] = g.deaths / g["pop"] * 1e5 / YEARS
R["by_rucc"] = [{"code": int(c), "rate": r1(r.rate), "counties": int(r.counties), "pop_m": r1(r["pop"] / 1e6)} for c, r in g.iterrows()]
m = k.groupby("metro").agg(deaths=("deaths", "sum"), pop=("pop_2020", "sum")); m["rate"] = m.deaths / m["pop"] * 1e5 / YEARS
R["metro_vs_nonmetro"] = {i: {"rate": r1(r.rate), "deaths": int(r.deaths), "pop_m": r1(r["pop"] / 1e6)} for i, r in m.iterrows()}; R["metro_vs_nonmetro"]["ratio"] = r1(m.rate["nonmetro"] / m.rate["metro"], 2)
# within-state ratio
s = k.groupby(["state", "metro"]).agg(d=("deaths", "sum"), p=("pop_2020", "sum")).unstack(); ok = (s.p.nonmetro > 100000) & (s.p.metro > 100000)
rs = ((s.d.nonmetro / s.p.nonmetro) / (s.d.metro / s.p.metro))[ok].dropna().sort_values()
R["within_state"] = {"states": int(len(rs)), "nonmetro_higher": int((rs > 1).sum()), "median_ratio": r1(rs.median(), 2), "ratios": {k2: r1(v, 2) for k2, v in rs.items()}}
# trend
y = C.merge(K[["fips", "metro"]], on="fips").groupby(["year", "metro"]).fatals.sum().unstack(); pop = K.groupby("metro").pop_2020.sum()
R["trend"] = [{"year": int(i), "metro": r1(y.metro[i] / pop.metro * 1e5), "nonmetro": r1(y.nonmetro[i] / pop.nonmetro * 1e5)} for i in y.index]
# regression
mm = k.merge(A[["fips", "poverty_rate_x10", "median_hh_income", "age65plus_pct_x10", "bachelors_plus_pct_x10"]], on="fips"); mm = mm[(mm.pop_2020 >= 5000) & (mm.deaths > 0)].copy(); mm["lr"] = np.log(mm.rate)
def fit(extra):
    X = pd.get_dummies(mm.rucc_2023.map(lambda v: "mid" if 4 <= v <= 7 else ("rural" if v >= 8 else "metro")), dtype=float).drop(columns="metro")
    for c in extra: X[c] = (mm[c] - mm[c].mean()) / mm[c].std()
    X = pd.concat([X, pd.get_dummies(mm.state, drop_first=True, dtype=float)], axis=1); X.insert(0, "c", 1.0); w = np.sqrt(mm.pop_2020.values)
    b = dict(zip(X.columns, np.linalg.lstsq(X.values * w[:, None], mm.lr.values * w, rcond=None)[0])); return {"small_mid_nonmetro": r1(np.exp(b["mid"]), 2), "most_rural": r1(np.exp(b["rural"]), 2)}
R["regression"] = {"counties": int(len(mm)), "state_fe": fit([]), "state_fe_plus_controls": fit(["poverty_rate_x10", "median_hh_income", "age65plus_pct_x10", "bachelors_plus_pct_x10"])}
# EMS (crash location rural/urban as coded in FARS)
Cc = C[C.rural_urban.isin(["Rural", "Urban"])]; ems = {}
for ru, gg in Cc.groupby("rural_urban"):
    e = gg.ems_arrival_min.dropna(); ems[ru] = {"crashes": int(len(gg)), "with_time": int(len(e)), "coverage_pct": r1(len(e) / len(gg) * 100, 0), "median": r1(e.median(), 0), "p90": r1(e.quantile(.9), 0), "over30_pct": r1((e > 30).mean() * 100)}
R["ems_arrival_min"] = ems
# mechanisms
F = P[P.fatal == "yes"].merge(K[["fips", "metro"]], on="fips"); occ = F[F.person_type.str.contains("Driver|Passenger", na=False)]; Cm = C.merge(K[["fips", "metro"]], on="fips"); Vm = V[V.vehicle_record == "listed"].merge(K[["fips", "metro"]], on="fips")
mech = {}
for mt in ("metro", "nonmetro"):
    g1, o, c1, v1 = F[F.metro == mt], occ[occ.metro == mt], Cm[Cm.metro == mt], Vm[Vm.metro == mt]
    rest = o.restraint_use.dropna(); known = rest[rest.str.contains("Used", na=False)]
    d = g1[g1.person_type.str.startswith("Driver", na=False)].bac_x1000.dropna()
    mech[mt] = {"pedestrian_cyclist_pct": r1((g1.person_type.isin(["Pedestrian", "Bicyclist"])).mean() * 100), "unrestrained_occupant_pct": r1(known.str.startswith("None").mean() * 100),
                "ejected_occupant_pct": r1(o.ejection.str.contains("Totally|Partially", na=False).mean() * 100), "alcohol_involved_pct": r1((g1.drinking == "Yes (Alcohol Involved)").mean() * 100),
                "driver_bac_over_08_pct_of_tested": r1((d >= 80).mean() * 100), "speeding_related_vehicle_pct": r1(v1.speeding_related.str.startswith("Yes", na=False).mean() * 100),
                "rollover_crash_pct": r1(c1.first_harmful_event.str.contains("Rollover", na=False).mean() * 100), "single_vehicle_crash_pct": r1((c1.vehicles_total == 1).mean() * 100),
                "dark_crash_pct": r1(c1.light_condition.str.startswith("Dark", na=False).mean() * 100), "died_within_1h_pct": r1((g1.hours_to_death.dropna() <= 1).mean() * 100), "median_age_of_dead": r1(g1.age[g1.age >= 0].median(), 0)}
R["mechanisms"] = mech
# hospitals
act = H[H.status == "Active"].groupby("fips").size().rename("hosp"); kk = k.merge(act, on="fips", how="left").fillna({"hosp": 0})
nm = kk[kk.metro == "nonmetro"].assign(h=lambda d: np.where(d.hosp > 0, "with", "without")).groupby("h").agg(counties=("fips", "size"), pop=("pop_2020", "sum"), deaths=("deaths", "sum")); nm["rate"] = nm.deaths / nm["pop"] * 1e5 / YEARS
R["hospitals"] = {"counties_without_active_hospital": int((kk.hosp == 0).sum()), "pop_without_m": r1(kk[kk.hosp == 0].pop_2020.sum() / 1e6), "nonmetro_rate_with": r1(nm.rate["with"]), "nonmetro_rate_without": r1(nm.rate["without"]),
                  "nonmetro_counties_without": int(nm.counties["without"]), "nonmetro_counties_with": int(nm.counties["with"]), "closure_or_merger_terminations_2010_2025": int(((H.termination_class == "Closure or merger") & H.termination_year.between(2010, 2025)).sum())}
# worst counties
w = kk[kk.pop_2020 >= 20000].nlargest(6, "rate"); Ci = C.assign(interstate=C.road_function.str.startswith("Interstate", na=False)).groupby("fips").interstate.mean()
R["worst_counties"] = [{"county": f"{r.county_name}, {r.state}", "rate": r1(r.rate), "pop": int(r.pop_2020), "interstate_pct": r1(Ci.get(r.fips, 0) * 100, 0)} for r in w.itertuples()]; R["interstate_pct_all"] = r1(C.road_function.str.startswith("Interstate", na=False).mean() * 100)
st = k[k.metro == "nonmetro"].groupby("state").agg(d=("deaths", "sum"), p=("pop_2020", "sum")); st = st[st.p > 200000]; st["rate"] = st.d / st.p * 1e5 / YEARS
R["nonmetro_states"] = {"worst": {i: r1(v) for i, v in st.rate.nlargest(5).items()}, "best": {i: r1(v) for i, v in st.rate.nsmallest(3).items()}}
json.dump(R, open("docs/story_road_safety_data.json", "w"), indent=1)
print(json.dumps({k2: R[k2] for k2 in ("scope", "metro_vs_nonmetro", "regression", "ems_arrival_min", "hospitals", "mechanisms")}, indent=1)[:4000])
