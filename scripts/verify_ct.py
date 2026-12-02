"""Row counts of all objects vs CSV, plus Connecticut (state CT) counts per changed object. Needs XPLAIN_SESSION_ID in env."""
import os, xplain, pandas as pd
s = xplain.connect(url="http://localhost:8080", http_session_id=os.environ["XPLAIN_SESSION_ID"])
def run(obj, dim, by_state=False):
    q = xplain.QueryConfig(); q.add_aggregation(object_name=obj, dimension_name=dim, type="COUNT", aggregation_name="n")
    q.add_groupby(attribute_name=dim, object_name=obj, dimension_name=dim)
    if by_state: q.add_groupby(attribute_name="State", object_name="County", dimension_name="State")
    return s.execute_query(q, leaves_only=True, strict=True)
OBJ = [("County","County Name","county"),("DisasterDeclaration","Declaration Type","declaration"),("StormEvent","Storm Event Type","storm_event"),("StormFatality","Fatality Type","storm_fatality"),
       ("ClimateMonth","Avg Temp F x10","climate_month"),("LaborMonth","Employed","labor_month"),("DemographyYear","ACS 5-Year Period","demography_year"),
       ("Crash","Weather","crash"),("Vehicle","Body Type","vehicle"),("Person","Injury Severity","person"),("Hospital","Hospital Status","hospital")]
print("object".ljust(20), "XOE".rjust(10), "CSV".rjust(10)); ok = True
for o, d, f in OBJ:
    x = int(run(o, d)["n"].sum()); c = sum(1 for _ in open(f"data/xplain/{f}.csv")) - 1
    ok &= (x == c); print(o.ljust(20), f"{x:>10,}", f"{c:>10,}", "" if x == c else "  <-- MISMATCH")
print("ALL MATCH" if ok else "MISMATCH FOUND", "\n\nConnecticut (CT) rows in XOE vs CSV:")
for o, d, f in [("DisasterDeclaration","Declaration Type","declaration"),("StormEvent","Storm Event Type","storm_event"),("ClimateMonth","Avg Temp F x10","climate_month"),
                ("Crash","Weather","crash"),("Hospital","Hospital Status","hospital"),("LaborMonth","Employed","labor_month"),("DemographyYear","ACS 5-Year Period","demography_year")]:
    r = run(o, d, True); x = int(r[r["State"] == "CT"]["n"].sum()); df = pd.read_csv(f"data/xplain/{f}.csv", usecols=["fips"]); c = int((df.fips // 1000 == 9).sum())
    print(o.ljust(20), f"{x:>9,}", f"{c:>9,}", "" if x == c else "  <-- MISMATCH")
