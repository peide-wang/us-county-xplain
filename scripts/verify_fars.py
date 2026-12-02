"""Smoke checks for Crash > Vehicle > Person in XOE. Needs XPLAIN_SESSION_ID in env."""
import os, xplain, pandas as pd
s = xplain.connect(url="http://localhost:8080", http_session_id=os.environ["XPLAIN_SESSION_ID"])
pd.set_option("display.width", 200)
def run(aggs, gb):
    q = xplain.QueryConfig()
    for o, d, t, n in aggs: q.add_aggregation(object_name=o, dimension_name=d, type=t, aggregation_name=n)
    for o, d in gb: q.add_groupby(attribute_name=d, object_name=o, dimension_name=d)
    return s.execute_query(q, leaves_only=True, strict=True)
for obj, dim in (("Crash", "Weather"), ("Vehicle", "Body Type"), ("Person", "Injury Severity")):
    df = run([(obj, dim, "COUNT", "n")], [(obj, dim)]); print(obj, "XOE rows =", int(df.iloc[:, -1].sum()))
print()
a = run([("Crash", "Fatalities in Crash", "SUM", "fatalities")], [("County", "Metro / Nonmetro")])
b = run([("County", "Population 2020", "SUM", "population")], [("County", "Metro / Nonmetro")])
r = a.merge(b, on="Metro / Nonmetro"); r["fatalities_per_100k_per_year"] = (r.fatalities / r.population * 100000 / 10).round(2)
print(r.to_string(), "\n")
e = run([("Crash", "EMS Arrival (min after crash)", "AVG", "avg_ems_arrival_min"), ("Crash", "Fatalities in Crash", "SUM", "fatalities")], [("Crash", "Rural / Urban")])
print(e.to_string())
