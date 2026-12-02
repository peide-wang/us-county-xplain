"""Build Hospital (child of County) from the CMS Provider of Services file (hospitals, 2026 Q3 snapshot). Output: data/xplain/hospital.csv
The file keeps terminated providers back to 1963. A termination is NOT necessarily a closure: code 01 = 'voluntary - merger, closure', 07 = 'other - provider status change'.
Keep CMS's wording in `termination_reason` and decide per analysis. Key: hospital_id (INT surrogate; CCN can be alphanumeric)."""
import rawpaths  # scripts/rawpaths.py: raw/<source>/<date> folders
import numpy as np, pandas as pd
import ct_geo
county = pd.read_csv("data/xplain/county.csv", dtype={"fips_str": str}); valid = set(county.fips_str)
REN = dict(pd.read_csv("ref/fips_renames.csv", dtype=str)[["old_fips", "new_fips"]].values)
p = pd.read_csv(f"{rawpaths.latest('cms')}/pos_2026Q3.csv", dtype=str, encoding="latin-1", keep_default_na=False, na_values=[""], low_memory=False)
SUB = {"01":"Short Term","02":"Long Term","03":"Religious Non-Medical Health Care","04":"Psychiatric","05":"Rehabilitation","06":"Childrens","07":"Distinct Part Psychiatric",
       "11":"Critical Access","20":"Transplant","22":"Medicaid Only Short-Term","23":"Medicaid Only Childrens","24":"Medicaid Only Childrens Psychiatric",
       "25":"Medicaid Only Psychiatric","26":"Medicaid Only Rehabilitation","27":"Medicaid Only Long-Term","28":"Rural Emergency"}
OWN = {"01":"Church","02":"Private not for profit","03":"Other","04":"Private for profit","05":"Federal","06":"State","07":"Local","08":"Hospital district or authority","09":"Physician ownership","10":"Tribal"}
TRM = {"00":"Active provider","01":"Voluntary - merger, closure","02":"Voluntary - dissatisfaction with reimbursement","03":"Voluntary - risk of involuntary termination",
       "04":"Voluntary - other reason for withdrawal","05":"Involuntary - failure to meet health/safety requirements","06":"Involuntary - failure to meet agreement","07":"Other - provider status change"}
iso = lambda s: pd.to_datetime(s, format="%Y%m%d", errors="coerce").dt.strftime("%Y-%m-%d")
p["fips_str"] = (p.FIPS_STATE_CD.str.zfill(2) + p.FIPS_CNTY_CD.str.zfill(3)).replace(REN)
# Connecticut: CMS uses the 8 legacy counties -> place each hospital in the planning region containing its ZIP-code centroid (2020 ZCTA gazetteer); largest-overlap region as fallback
p["geo_basis"] = "county"; ctm = p.fips_str.isin(ct_geo.OLD_CT)
if ctm.any():
    z = pd.read_csv(f"{rawpaths.latest('ct_geo')}/zcta/2020_Gaz_zcta_national.txt", sep="\t", dtype=str); z.columns = [c.strip() for c in z.columns]
    zc = z.set_index("GEOID")[["INTPTLAT", "INTPTLONG"]].astype(float)
    zz = p.loc[ctm, "ZIP_CD"].str[:5]; lat = zz.map(zc.INTPTLAT).values; lon = zz.map(zc.INTPTLONG).values
    reg = ct_geo.locate(lat, lon); fb = p.loc[ctm, "fips_str"].map(ct_geo.largest_region()).values; hit = pd.notna(reg)
    pl = pd.read_csv(f"{rawpaths.latest('ct_geo')}/place/2020_Gaz_place_national.txt", sep="\t", dtype=str); pl.columns = [c.strip() for c in pl.columns]
    pl = pl[pl.USPS == "CT"].copy(); pl["k"] = pl.NAME.str.upper().str.replace(r"\s+(CITY|TOWN|CDP|BOROUGH)$", "", regex=True).str.strip()
    pl = pl.drop_duplicates("k").set_index("k")[["INTPTLAT", "INTPTLONG"]].astype(float)
    city = p.loc[ctm, "CITY_NAME"].str.upper().str.strip(); plat = city.map(pl.INTPTLAT).values; plon = city.map(pl.INTPTLONG).values
    cit = ct_geo.locate(plat, plon); use_city = ~hit & pd.notna(cit)          # city centroid (Census place) when the ZIP is not a ZCTA
    final = np.where(hit, reg, np.where(use_city, cit, fb))
    p.loc[ctm, "geo_basis"] = np.where(hit, "ct_zip_centroid_in_region", np.where(use_city, "ct_city_centroid_in_region", "ct_largest_overlap_fallback")); p.loc[ctm, "fips_str"] = final
bad = ~p.fips_str.isin(valid)
dropped = p[bad][["PRVDR_NUM", "FAC_NAME", "STATE_CD", "fips_str", "TRMNTN_EXPRTN_DT", "PGM_TRMNTN_CD"]]
dropped.to_csv("logs/hospital_dropped.csv", index=False)
h = p[~bad].copy()
assert not h.PRVDR_NUM.duplicated().any()
h = h.sort_values("PRVDR_NUM").reset_index(drop=True)
out = pd.DataFrame({
    "fips": h.fips_str.astype(int), "geo_basis": h.geo_basis, "hospital_id": range(1, len(h) + 1), "ccn": h.PRVDR_NUM, "name": h.FAC_NAME, "city": h.CITY_NAME, "zip": h.ZIP_CD,
    "subtype": h.PRVDR_CTGRY_SBTYP_CD.map(SUB).fillna("Unknown"), "ownership": h.GNRL_CNTL_TYPE_CD.map(OWN).fillna("Unknown"),
    "beds": pd.to_numeric(h.BED_CNT, errors="coerce").astype("Int64"), "chow_count": pd.to_numeric(h.CHOW_CNT, errors="coerce").astype("Int64"),
    "certification_date": iso(h.CRTFCTN_DT), "termination_date": iso(h.TRMNTN_EXPRTN_DT),
    "status": h.PGM_TRMNTN_CD.map(lambda c: "Active" if c == "00" else "Terminated"),
    "termination_reason": h.PGM_TRMNTN_CD.map(TRM).fillna("Unknown"),
})
out["termination_year"] = pd.to_datetime(out.termination_date).dt.year.astype("Int64")
out.loc[out.status == "Active", ["termination_date", "termination_year"]] = pd.NA     # 3 active rows carry a future expiry date
# data-driven class to keep closure analyses honest (CMS cannot separate merger from closure in code 01)
day_n = out[out.status == "Terminated"].termination_date.value_counts()
mass = set(day_n[day_n >= 50].index)                       # >= 50 terminations on one day = administrative batch (2023-05-11: 226, end of the COVID-19 emergency)
out["termination_class"] = "Active"
term = out.status == "Terminated"
out.loc[term, "termination_class"] = "Closure or merger"
out.loc[term & (out.termination_reason == "Other - provider status change"), "termination_class"] = "Status change"
out.loc[term & out.termination_date.isin(mass), "termination_class"] = "Mass termination day"
print("mass termination days:", {d: int(day_n[d]) for d in sorted(mass)})
out.to_csv("data/xplain/hospital.csv", index=False)
print(f"{len(p):,} CMS hospital rows -> {len(out):,} kept | dropped {bad.sum()} (state/fips): {dropped.STATE_CD.value_counts().head(6).to_dict()}")
print(out.status.value_counts().to_dict()); print(out.subtype.value_counts().head(6).to_dict())
print("counties with >=1 active hospital:", out[out.status == "Active"].fips.nunique(), "of", len(county))
t = out[(out.termination_class == "Closure or merger") & out.termination_year.between(2010, 2025)]
print("termination_class (all):", out.termination_class.value_counts().to_dict())
print("closure-or-merger by year 2010-2025:", {int(k): int(v) for k, v in t.termination_year.value_counts().sort_index().items()})
print("certification_date null:", int(out.certification_date.isna().sum()), "| min:", out.certification_date.min())
