"""Build DisasterDeclaration child of County. Output: data/xplain/declaration.csv
Dropped rows are logged to logs/declaration_dropped.csv (statewide/tribal rows without county, unmatched FIPS e.g. old CT counties)."""
import rawpaths  # scripts/rawpaths.py: raw/<source>/<date> folders
import pandas as pd
import ct_geo
d = pd.read_json(f"{rawpaths.latest('fema')}/declarations.json", dtype=False)
county = pd.read_csv("data/xplain/county.csv", dtype={"fips_str": str})
n_raw = len(d)
d["fips_str"] = (d.fipsStateCode.str.zfill(2) + d.fipsCountyCode.str.zfill(3)).replace(ct_geo.renames())
# Connecticut: FEMA still designates the 8 legacy counties -> replicate to every overlapping planning region (geo_basis marks them)
d, _ = ct_geo.expand_legacy(d)
d["reason"] = None
d.loc[d.fipsCountyCode == "000", "reason"] = "statewide_or_tribal_no_county"
d.loc[d.reason.isna() & ~d.fips_str.isin(county.fips_str), "reason"] = "fips_not_in_county_root"
dropped = d[d.reason.notna()]
dropped[["disasterNumber", "state", "designatedArea", "fips_str", "declarationDate", "reason"]].to_csv("logs/declaration_dropped.csv", index=False)
k = d[d.reason.isna()].copy()
dup = k.duplicated(["fips_str", "disasterNumber"], keep="first")
print("duplicate (county, disaster) rows dropped:", dup.sum()); k = k[~dup]
yn = lambda s: s.map({True: "yes", False: "no", 1: "yes", 0: "no"}).fillna("no")
out = pd.DataFrame({
    "fips": k.fips_str.astype(int),
    "disaster_number": k.disasterNumber.astype(int),
    "decl_type": k.declarationType,
    "incident_type": k.incidentType.fillna("unknown"),
    "decl_date": k.declarationDate.str[:10],
    "incident_begin": k.incidentBeginDate.str[:10],
    "incident_end": k.incidentEndDate.fillna("").str[:10],
    "geo_basis": k.geo_basis, "ih_program": yn(k.ihProgramDeclared), "ia_program": yn(k.iaProgramDeclared),
    "pa_program": yn(k.paProgramDeclared), "hm_program": yn(k.hmProgramDeclared),
}).sort_values(["fips", "decl_date"])
out.to_csv("data/xplain/declaration.csv", index=False)
print(n_raw, "raw declarations;", len(d), "rows after CT legacy-county expansion ->", len(out), "kept")
print(dropped.reason.value_counts().to_string())
print("counties with >=1 declaration:", out.fips.nunique(), "of", len(county))
print("incident_end blank:", (out.incident_end == "").sum())
