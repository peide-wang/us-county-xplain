"""Pull the geo data for the story maps out of Xplain Object Explorer with the xplain package (fresh isolated session).
Writes data/story/crash_points.parquet (one row per fatal crash with GPS) and data/story/county.parquet (one row per county incl. derived dimensions)."""
import sys; sys.path.insert(0, "scripts")
import numpy as np, pandas as pd, xplain
import xoe_road_safety as X

CRASH = ["fips", "crash_id", "Crash Latitude (x10000)", "Crash Longitude (x10000)", "Rural / Urban", "EMS Arrival (min after crash)", "Fatalities in Crash", "Crash Year", "Road Function"]
COUNTY = ["fips", "County Name", "State", X.M, "Rural-Urban Continuum Code 2023", "Population 2020", "Latitude (x10000)", "Longitude (x10000)", "Deaths 2015-2024", "Fatal crashes", "Active hospitals"]

if __name__ == "__main__":
    steps = []
    with xplain.connect(X.PROFILE, startup=X.STARTUP) as s:
        X.build_dimensions(s, steps)
        c = s.query.get_instance_as_dataframe([{"object": "Crash", "dimension": d} for d in CRASH]); c.columns = [x.split(".", 1)[1] for x in c.columns]
        k = s.query.get_instance_as_dataframe([{"object": "County", "dimension": d} for d in COUNTY]); k.columns = [x.split(".", 1)[1] for x in k.columns]
    c["lat"] = c["Crash Latitude (x10000)"] / 1e4; c["lon"] = c["Crash Longitude (x10000)"] / 1e4
    k["lat"] = k["Latitude (x10000)"] / 1e4; k["lon"] = k["Longitude (x10000)"] / 1e4
    print(f"crash export: {len(c):,} rows | with GPS: {c.lat.notna().sum():,} | unique crash_id per county: {c.groupby(['fips','crash_id']).ngroups == len(c)}")
    print("deaths in export:", int(c["Fatalities in Crash"].sum()), "| lat range", c.lat.min(), c.lat.max(), "| lon range", c.lon.min(), c.lon.max())
    print(f"county export: {len(k):,} rows | deaths: {int(k['Deaths 2015-2024'].sum()):,}")
    c.to_parquet("data/story/crash_points.parquet"); k.to_parquet("data/story/county.parquet"); print("wrote data/story/*.parquet")
