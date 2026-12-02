"""Temporal smoke test: unemployment rate around the nearest hurricane major-disaster declaration. Needs XPLAIN_SESSION_ID in env."""
import os, xplain, pandas as pd
s = xplain.connect(url="http://localhost:8080", http_session_id=os.environ["XPLAIN_SESSION_ID"])
NAME = "Months from Hurricane Declaration"
sel = lambda dim, st: {"attribute": {"object": "DisasterDeclaration", "dimension": dim, "attribute": dim}, "selectedStates": st}
try:
  s.temporal.add_relative_time_dimensions(
    reference_time_dimension={"object": "DisasterDeclaration", "dimension": "Declaration Date"},
    time_dimensions=[{"object": "LaborMonth", "dimension": "Labor Month"}],
    base_object="County", relative_time_type="TO_NEAREST", names=[NAME], time_unit="MONTH",
    reference_event_selections=[sel("Incident Type", ["Hurricane"]), sel("Declaration Type", ["DR"])],
    fix_explicit_selections="all")
except Exception as e:
  print("add_relative_time_dimensions:", str(e)[:150], "(continuing; dimension may already exist from a previous run)")
BIN = "Relative month (-24..+24)"
try:
  s.dimensions.add_number_ranges_attribute(object="LaborMonth", dimension=NAME, attribute=BIN, creation_mode="IRREGULAR",
      bin_boundaries=[list(range(-24, 25))], upper_bin_boundary_included=True)
except Exception as e:
  print("add_number_ranges_attribute:", str(e)[:150])
q = xplain.QueryConfig()
q.add_aggregation(object_name="LaborMonth", dimension_name="Unemployment Rate (x10)", type="AVG")
q.add_aggregation(object_name="LaborMonth", dimension_name="Unemployment Rate (x10)", type="COUNT", aggregation_name="n")
q.add_groupby(attribute_name=BIN, object_name="LaborMonth", dimension_name=NAME)
df = s.execute_query(q, leaves_only=True, strict=True)
pd.set_option("display.width", 200)
print(df.shape); print(df.head(40).to_string())
df.to_csv("logs/temporal_hurricane_raw.csv", index=False)
