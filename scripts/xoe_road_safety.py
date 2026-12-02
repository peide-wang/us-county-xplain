"""Rural road deaths, computed inside Xplain Object Explorer (XOE) with the `xplain` Python package.

Same metrics and output schema as scripts/story_road_safety.py (the pandas reference), so the two can be compared number by number.
Run:   .venv/bin/python scripts/xoe_road_safety.py            # fresh isolated session from the saved 'county_import' startup, profile 'local'
       .venv/bin/python scripts/xoe_road_safety.py --compare  # also diff against docs/story_road_safety_data.json, exit 1 on differences
Output: docs/story_road_safety_xoe.json

Method notes (skills: xplain-descriptive-analysis R1-R9, package skill xplainpy):
- Unit: county (rates) or crash/person/vehicle (shares). Rates = deaths 2015-2024 / 2020 population / 10 years x 100,000, each part is its own XOE query (R4).
- Every query is strict (unknown states raise) and leaf-only (no subtotal rows).
- Years are grouped on the integer Crash Year, not on the date hierarchy: dates are stored in the server time zone and shift New Year's Day into the previous year.
- Sibling branches (DemographyYear, Hospital) are lifted onto County with add_aggregation_dimension before grouping or export (R3).
- Numeric dimensions are binned with add_number_ranges_attribute where a threshold is needed (RUCC code, BAC, hours to death, EMS minutes, hospital count).
- FARS label drift (e.g. three spellings of 'None Used') is harmonised here, in the label rules below, not in the data.
"""
import json, re, sys, importlib.metadata as md
import numpy as np, pandas as pd, statsmodels.api as sm, xplain

PROFILE, STARTUP, OUT, REF = "local", "county_import", "docs/story_road_safety_xoe.json", "docs/story_road_safety_data.json"
YEARS = 10
M = "Metro / Nonmetro"
r1 = lambda x, n=1: round(float(x), n)


def Q(s, aggs, gbs, sels=()):
    """aggs: (object, type, dimension, name[, quantiles]); gbs: (object, dimension, attribute); sels: (object, dimension, states)."""
    b = s.query_builder()
    for a in aggs:
        b = b.aggregate(a[0], a[1], dimension=a[2], name=a[3], **({"quantiles": a[4]} if len(a) > 4 else {}))
    for o, d, at in gbs:
        b = b.groupby(at, object=o, dimension=d)
    for o, d, st in sels:
        b = b.selection(d, object=o, dimension=d, selected_states=st)
    return b.execute(leaves_only=True, strict=True)


def att(o, d):
    return {"object": o, "dimension": d, "attribute": d}


def band(v):
    """']a,b]' (labels come as ']-1,1]' for INT and ']-1.0,1.0]' for DOUBLE dimensions) -> (lo, hi) floats; (nan, nan) for 'null' or any non-band state."""
    m = re.match(r"\]\s*([^,]+),\s*([^\]\[]+)[\]\[]", str(v))
    if not m: return (float("nan"), float("nan"))
    f = lambda t, inf: inf if "oo" in t else float(t)
    return (f(m.group(1), -np.inf), f(m.group(2), np.inf))
upper = lambda v: int(band(v)[1])


def build_dimensions(s, steps):
    """All derived dimensions of this analysis. Session state only: the script rebuilds them every run."""
    def ranges(obj, dim, attr, bounds):
        s.dimensions.add_number_ranges_attribute(object=obj, dimension=dim, attribute=attr, creation_mode="IRREGULAR", bin_boundaries=[bounds], upper_bin_boundary_included=True)
        steps.append(f"number ranges {obj}.{dim} -> '{attr}' {bounds if len(bounds) < 14 else str(bounds[:3]) + '...'}")
    def lift(name, agg, sels=None):
        s.dimensions.add_aggregation_dimension(target_object="County", dimension=name, aggregation=agg, selections=sels)
        steps.append(f"lift onto County: '{name}' = {agg['type']}({agg['object']}{'.' + agg['dimension'] if 'dimension' in agg else ''}){' where ' + str(sels) if sels else ''}")
    ranges("County", "Rural-Urban Continuum Code 2023", "RUCC code", list(range(0, 10)))
    ranges("Crash", "Crash Year", "Year bin", list(range(2014, 2025)))
    ranges("Person", "BAC (x1000)", "BAC band", [-1, 79, 1000])                 # >= 0.08 BAC = > 79 thousandths
    ranges("Person", "Hours to Death", "Death timing", [-1, 1, 10000])          # within one hour
    ranges("Crash", "EMS Arrival (min after crash)", "EMS band", [-1, 30, 100000])
    ranges("Hospital", "Termination Year", "Termination window", [2009, 2025])
    lift("Deaths 2015-2024", {"object": "Crash", "type": "SUM", "dimension": "Fatalities in Crash"})
    lift("Fatal crashes", {"object": "Crash", "type": "COUNT"})
    lift("Interstate crashes", {"object": "Crash", "type": "COUNT"}, [{"attribute": att("Crash", "Road Function"), "selectedStates": ["Interstate"]}])
    lift("Active hospitals", {"object": "Hospital", "type": "COUNT"}, [{"attribute": att("Hospital", "Hospital Status"), "selectedStates": ["Active"]}])
    per = [{"attribute": att("DemographyYear", "ACS 5-Year Period"), "selectedStates": ["2020-2024"]}]
    for name, dim in (("ACS poverty rate x10", "Poverty Rate (x10)"), ("ACS median household income", "Median Household Income"),
                      ("ACS age 65+ share x10", "age65plus_pct_x10"), ("ACS bachelors+ share x10", "Bachelors+ Share (x10)")):
        lift(name, {"object": "DemographyYear", "type": "AVG", "dimension": dim}, per)
    s.dimensions.add_number_ranges_attribute(object="County", dimension="Active hospitals", attribute="Hospital band", creation_mode="IRREGULAR", bin_boundaries=[[-1, 0, 100000]], upper_bin_boundary_included=True)
    steps.append("number ranges County.'Active hospitals' -> 'Hospital band' [-1, 0, 100000]")


def by_metro(df, col):
    return {r[M]: r[col] for _, r in df.iterrows() if r[M] in ("metro", "nonmetro")}


def share_table(s, obj, gb, names_fn, denom_fn=None, sels=()):
    """Counts of obj grouped by one attribute x metro; returns {metro: (numerator, denominator)} with rules on state labels."""
    df = Q(s, [(obj, "COUNT", None, "n")], [(obj, *gb), ("County", M, M)], sels)
    out = {}
    for m, g in df[df[M].isin(["metro", "nonmetro"])].groupby(M):
        a = g[gb[1]]
        num = g[g.apply(lambda r: names_fn(r[gb[1]]), axis=1)].n.sum()
        den = g[g.apply(lambda r: (denom_fn or (lambda _x: True))(r[gb[1]]), axis=1)].n.sum()
        out[m] = (int(num), int(den))
    return out


def analyse(s, steps):
    R = {}
    # ---- county level pieces
    pop_m = Q(s, [("County", "SUM", "Population 2020", "pop")], [("County", M, M)])
    dth_m = Q(s, [("Crash", "SUM", "Fatalities in Crash", "deaths")], [("County", M, M)])
    ncr = Q(s, [("Crash", "COUNT", None, "n")], [("County", M, M)])
    nco = Q(s, [("County", "COUNT", None, "n")], [("County", "State", "State")])
    road = Q(s, [("Crash", "COUNT", None, "n")], [("Crash", "Road Function", "Road Function")])
    pop, dth = by_metro(pop_m, "pop"), by_metro(dth_m, "deaths")
    R["scope"] = {"crashes": int(ncr.n.sum()), "deaths": int(sum(dth.values())), "years": "2015-2024", "counties": int(nco.n.sum()), "states": int((nco.n > 0).sum()), "population_2020": int(sum(pop.values()))}
    rate = {m: dth[m] / pop[m] * 1e5 / YEARS for m in ("metro", "nonmetro")}
    R["metro_vs_nonmetro"] = {m: {"rate": r1(rate[m]), "deaths": int(dth[m]), "pop_m": r1(pop[m] / 1e6)} for m in ("metro", "nonmetro")}
    R["metro_vs_nonmetro"]["ratio"] = r1(rate["nonmetro"] / rate["metro"], 2)
    # ---- rural-urban code
    gb = [("County", "Rural-Urban Continuum Code 2023", "RUCC code")]
    a, b = Q(s, [("Crash", "SUM", "Fatalities in Crash", "deaths")], gb), Q(s, [("County", "SUM", "Population 2020", "pop"), ("County", "COUNT", None, "counties")], gb)
    t = a.merge(b, on="RUCC code"); t = t[t.counties > 0].assign(code=lambda d: d["RUCC code"].map(upper)).sort_values("code")
    R["by_rucc"] = [{"code": int(r.code), "rate": r1(r.deaths / r["pop"] * 1e5 / YEARS), "counties": int(r.counties), "pop_m": r1(r["pop"] / 1e6)} for _, r in t.iterrows()]
    # ---- within state
    gs = [("County", "State", "State"), ("County", M, M)]
    a, b = Q(s, [("Crash", "SUM", "Fatalities in Crash", "d")], gs), Q(s, [("County", "SUM", "Population 2020", "p")], gs)
    sm_ = a.merge(b, on=["State", M]); sm_ = sm_[sm_[M].isin(["metro", "nonmetro"])].pivot(index="State", columns=M, values=["d", "p"]).dropna()
    ok = (sm_.p.nonmetro > 100000) & (sm_.p.metro > 100000)
    rs = ((sm_.d.nonmetro / sm_.p.nonmetro) / (sm_.d.metro / sm_.p.metro))[ok].sort_values()
    R["within_state"] = {"states": int(len(rs)), "nonmetro_higher": int((rs > 1).sum()), "median_ratio": r1(rs.median(), 2), "ratios": {k: r1(v, 2) for k, v in rs.items()}}
    # ---- trend (integer Crash Year bins)
    y = Q(s, [("Crash", "SUM", "Fatalities in Crash", "d")], [("Crash", "Crash Year", "Year bin"), ("County", M, M)])
    y = y[y[M].isin(["metro", "nonmetro"]) & (y.d > 0)].assign(year=lambda d: d["Year bin"].map(upper)).pivot(index="year", columns=M, values="d")
    R["trend"] = [{"year": int(i), "metro": r1(y.metro[i] / pop["metro"] * 1e5), "nonmetro": r1(y.nonmetro[i] / pop["nonmetro"] * 1e5)} for i in y.index]
    # ---- county table for regression, hospitals, worst counties (one export, 3,144 rows)
    names = ["fips", "County Name", "State", M, "Rural-Urban Continuum Code 2023", "Population 2020", "Deaths 2015-2024", "Fatal crashes", "Interstate crashes", "Active hospitals",
             "ACS poverty rate x10", "ACS median household income", "ACS age 65+ share x10", "ACS bachelors+ share x10"]
    df = s.query.get_instance_as_dataframe([{"object": "County", "dimension": n} for n in names]); df.columns = [c.split(".", 1)[1] for c in df.columns]
    assert len(df) == 3144 and df.fips.is_unique, "county export is not one row per county"
    df["rate"] = df["Deaths 2015-2024"] / df["Population 2020"] * 1e5 / YEARS
    mm = df[(df["Population 2020"] >= 5000) & (df["Deaths 2015-2024"] > 0)].copy(); mm["lr"] = np.log(mm.rate)
    R["_regression_sample"] = {"counties": int(len(mm)), "missing_controls": int(mm[["ACS poverty rate x10", "ACS median household income", "ACS age 65+ share x10", "ACS bachelors+ share x10"]].isna().any(axis=1).sum())}
    def fit(extra):
        d = mm.dropna(subset=extra) if extra else mm
        X = pd.get_dummies(d["Rural-Urban Continuum Code 2023"].map(lambda v: "mid" if 4 <= v <= 7 else ("rural" if v >= 8 else "metro")), dtype=float).drop(columns="metro")
        for c in extra: X[c] = (d[c] - d[c].mean()) / d[c].std()
        X = pd.concat([X, pd.get_dummies(d.State, drop_first=True, dtype=float)], axis=1); X.insert(0, "const", 1.0)
        b = sm.WLS(d.lr, X, weights=d["Population 2020"]).fit().params
        return {"small_mid_nonmetro": r1(np.exp(b["mid"]), 2), "most_rural": r1(np.exp(b["rural"]), 2)}
    ctrl = ["ACS poverty rate x10", "ACS median household income", "ACS age 65+ share x10", "ACS bachelors+ share x10"]
    R["regression"] = {"counties": int(len(mm)), "state_fe": fit([]), "state_fe_plus_controls": fit(ctrl)}
    # ---- EMS
    ru = [("Crash", "Rural / Urban", "Rural / Urban")]; sel = [("Crash", "Rural / Urban", ["Rural", "Urban"])]
    tot = Q(s, [("Crash", "COUNT", None, "n")], ru, sel).set_index("Rural / Urban").n
    qt = Q(s, [("Crash", "QUANTILE", "EMS Arrival (min after crash)", "q", [0.5, 0.9])], ru, sel).set_index("Rural / Urban")
    bands = Q(s, [("Crash", "COUNT", None, "n")], ru + [("Crash", "EMS Arrival (min after crash)", "EMS band")], sel)
    E = {}
    for st in ("Rural", "Urban"):
        g = bands[(bands["Rural / Urban"] == st) & (bands["EMS band"] != "null")]; wt = int(g.n.sum()); over = int(g[g["EMS band"].map(lambda v: band(v)[0] == 30)].n.sum())
        E[st] = {"crashes": int(tot[st]), "with_time": wt, "coverage_pct": r1(wt / tot[st] * 100, 0), "median": r1(qt.loc[st, "q(0.5)"], 0), "p90": r1(qt.loc[st, "q(0.9)"], 0), "over30_pct": r1(over / wt * 100)}
    R["ems_arrival_min"] = E
    # ---- mechanisms (counts from XOE, label rules here)
    fatal = [("Person", "Fatal", ["yes"])]
    ptypes = Q(s, [("Person", "COUNT", None, "n")], [("Person", "Person Type", "Person Type")], fatal); ptypes = ptypes[ptypes.n > 0]["Person Type"].tolist()
    occ_states = [p for p in ptypes if p not in ("null",) and re.search("Driver|Passenger", p)]
    drv_states = [p for p in ptypes if p.startswith("Driver")]
    ped = share_table(s, "Person", ("Person Type", "Person Type"), lambda v: v in ("Pedestrian", "Bicyclist"), sels=fatal)
    alc = share_table(s, "Person", ("Drinking", "Drinking"), lambda v: v == "Yes (Alcohol Involved)", sels=fatal)
    ejc = share_table(s, "Person", ("Ejection", "Ejection"), lambda v: bool(re.search("Totally|Partially", v)), sels=fatal + [("Person", "Person Type", occ_states)])
    rst = share_table(s, "Person", ("Restraint Use", "Restraint Use"), lambda v: v.startswith("None") and "Used" in v, lambda v: "Used" in v, sels=fatal + [("Person", "Person Type", occ_states)])
    bac = share_table(s, "Person", ("BAC (x1000)", "BAC band"), lambda v: band(v)[0] == 79, lambda v: v != "null", sels=fatal + [("Person", "Person Type", drv_states)])
    tim = share_table(s, "Person", ("Hours to Death", "Death timing"), lambda v: band(v) == (-1.0, 1.0), lambda v: v != "null", sels=fatal)
    spd = share_table(s, "Vehicle", ("Speeding Related", "Speeding Related"), lambda v: v.startswith("Yes"), sels=[("Vehicle", "Vehicle Record", ["listed"])])
    rol = share_table(s, "Crash", ("First Harmful Event", "First Harmful Event"), lambda v: "Rollover" in v)
    sgl = share_table(s, "Crash", ("Vehicles in Crash", "Vehicles in Crash"), lambda v: band(v) == (0.0, 1.0))
    drk = share_table(s, "Crash", ("Light Condition", "Light Condition"), lambda v: v.startswith("Dark"))
    age = by_metro(Q(s, [("Person", "QUANTILE", "Age", "q", [0.5])], [("County", M, M)], fatal), "q(0.5)")
    pc = lambda t, m: r1(t[m][0] / t[m][1] * 100)
    R["mechanisms"] = {m: {"pedestrian_cyclist_pct": pc(ped, m), "unrestrained_occupant_pct": pc(rst, m), "ejected_occupant_pct": pc(ejc, m), "alcohol_involved_pct": pc(alc, m),
                           "driver_bac_over_08_pct_of_tested": pc(bac, m), "speeding_related_vehicle_pct": pc(spd, m), "rollover_crash_pct": pc(rol, m), "single_vehicle_crash_pct": pc(sgl, m),
                           "dark_crash_pct": pc(drk, m), "died_within_1h_pct": pc(tim, m), "median_age_of_dead": r1(age[m], 0)} for m in ("metro", "nonmetro")}
    # ---- hospitals (lifted County flag: Active hospitals band)
    hb = [("County", "Active hospitals", "Hospital band"), ("County", M, M)]
    a, b = Q(s, [("Crash", "SUM", "Fatalities in Crash", "d")], hb), Q(s, [("County", "SUM", "Population 2020", "p"), ("County", "COUNT", None, "c")], hb)
    h = a.merge(b, on=["Hospital band", M]); h = h[h[M].isin(["metro", "nonmetro"]) & (h.c > 0)]
    none = h["Hospital band"].map(lambda v: band(v)[1] == 0); nm = h[h[M] == "nonmetro"]
    wo = nm[nm["Hospital band"].map(lambda v: band(v)[1] == 0)]; w = nm[nm["Hospital band"].map(lambda v: band(v)[1] > 0)]
    clo = Q(s, [("Hospital", "COUNT", None, "n")], [("Hospital", "Termination Year", "Termination window")], [("Hospital", "Termination Class", ["Closure or merger"])])
    R["hospitals"] = {"counties_without_active_hospital": int(h[none].c.sum()), "pop_without_m": r1(h[none].p.sum() / 1e6),
                      "nonmetro_rate_with": r1(w.d.sum() / w.p.sum() * 1e5 / YEARS), "nonmetro_rate_without": r1(wo.d.sum() / wo.p.sum() * 1e5 / YEARS),
                      "nonmetro_counties_without": int(wo.c.sum()), "nonmetro_counties_with": int(w.c.sum()),
                      "closure_or_merger_terminations_2010_2025": int(clo[clo["Termination window"].map(lambda v: band(v) == (2009.0, 2025.0))].n.sum())}
    # ---- worst counties, interstate share, nonmetro states
    big = df[df["Population 2020"] >= 20000].nlargest(6, "rate")
    R["worst_counties"] = [{"county": f"{r['County Name']}, {r.State}", "rate": r1(r.rate), "pop": int(r["Population 2020"]), "interstate_pct": r1(r["Interstate crashes"] / r["Fatal crashes"] * 100, 0)} for _, r in big.iterrows()]
    R["interstate_pct_all"] = r1(road[road["Road Function"] == "Interstate"].n.sum() / road.n.sum() * 100)
    st = df[df[M] == "nonmetro"].groupby("State").agg(d=("Deaths 2015-2024", "sum"), p=("Population 2020", "sum")); st = st[st.p > 200000]; st["rate"] = st.d / st.p * 1e5 / YEARS
    R["nonmetro_states"] = {"worst": {i: r1(v) for i, v in st.rate.nlargest(5).items()}, "best": {i: r1(v) for i, v in st.rate.nsmallest(3).items()}}
    return R


def flatten(o, p=""):
    if isinstance(o, dict):
        for k, v in o.items(): yield from flatten(v, f"{p}/{k}")
    elif isinstance(o, list):
        for i, v in enumerate(o): yield from flatten(v, f"{p}[{i}]")
    else:
        yield p, o


def compare(xoe, ref):
    """Number-by-number diff. Tolerances: ints exact, 1-decimal figures 0.051, 2-decimal ratios 0.011, EMS median/p90 1.0 (nearest-rank vs interpolated quantile)."""
    a, b = dict(flatten(xoe)), dict(flatten(ref)); bad, same = [], 0
    for k in sorted(set(a) | set(b)):
        if k.startswith("/_"): continue
        x, y = a.get(k), b.get(k)
        if isinstance(x, (int, float)) and isinstance(y, (int, float)):
            tol = 1.0 if re.search(r"/(median|p90|median_age_of_dead)$", k) else (0.011 if re.search(r"ratio|state_fe|small_mid|most_rural", k) else (0 if float(x).is_integer() and float(y).is_integer() and "rate" not in k else 0.051))
            if abs(x - y) <= tol + 1e-9: same += 1
            else: bad.append((k, x, y))
        elif x == y: same += 1
        else: bad.append((k, x, y))
    return same, bad


if __name__ == "__main__":
    steps = []
    with xplain.connect(PROFILE, startup=STARTUP) as s:
        build_dimensions(s, steps)
        R = analyse(s, steps)
    R["_provenance"] = {"xplain": md.version("xplain"), "profile": PROFILE, "startup": STARTUP, "session": "fresh isolated session, derived dimensions rebuilt on every run", "steps": steps}
    json.dump(R, open(OUT, "w"), indent=1); print("wrote", OUT, "|", len(steps), "derived dimensions")
    if "--compare" in sys.argv:
        same, bad = compare(R, json.load(open(REF)))
        print(f"\nXOE vs pandas: {same} figures agree, {len(bad)} differ")
        for k, x, y in bad: print(f"  {k}: XOE {x}  pandas {y}")
        sys.exit(1 if bad else 0)
