"""Smoke check for Hospital in XOE. Needs XPLAIN_SESSION_ID in env."""
import os, xplain, pandas as pd
s = xplain.connect(url="http://localhost:8080", http_session_id=os.environ["XPLAIN_SESSION_ID"])
pd.set_option("display.width", 200)
q = xplain.QueryConfig()
q.add_aggregation(object_name="Hospital", dimension_name="Termination Class", type="COUNT", aggregation_name="hospitals")
q.add_groupby(attribute_name="Termination Class", object_name="Hospital", dimension_name="Termination Class")
q.add_groupby(attribute_name="Metro / Nonmetro", object_name="County", dimension_name="Metro / Nonmetro")
df = s.execute_query(q, leaves_only=True, strict=True)
print(df.pivot_table(index="Termination Class", columns="Metro / Nonmetro", values="hospitals", aggfunc="sum", margins=True).to_string())
