"""Smoke queries against the imported US county session. Needs XPLAIN_SESSION_ID (JSESSIONID) in the environment."""
import os, xplain
s = xplain.Xsession(url="http://localhost:8080", http_session_id=os.environ["XPLAIN_SESSION_ID"])

# 1) cross-object: disaster declarations by Metro / Nonmetro (ancestor attribute) and declaration type
q = xplain.QueryConfig()
q.add_aggregation(object_name="DisasterDeclaration", dimension_name="Declaration Type", type="COUNT")
q.add_groupby(attribute_name="Metro / Nonmetro", object_name="County", dimension_name="Metro / Nonmetro")
df = s.execute_query(q, leaves_only=True, strict=True)
print(df.to_string(), "\n")

# 2) storm fatalities by location, direct only
q = xplain.QueryConfig()
q.add_aggregation(object_name="StormFatality", dimension_name="Fatality Location", type="COUNT")
q.add_groupby(attribute_name="Fatality Location", object_name="StormFatality", dimension_name="Fatality Location")
df = s.execute_query(q, leaves_only=True, strict=True)
print(df.head(12).to_string())
