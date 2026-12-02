"""Connecticut crosswalk: 8 legacy counties (2021 boundaries) x 9 planning regions (2023 boundaries). Output: ref/ct_county_to_planning_region.csv
share_of_old = share of the old county's area inside the region (use to allocate/replicate county data); share_of_new = share of the region's area from the old county."""
import rawpaths  # scripts/rawpaths.py: raw/<source>/<date> folders
import geopandas as gpd, pandas as pd
D = f"{rawpaths.latest('ct_geo')}/"
old = gpd.read_file(D + "old/cb_2021_us_county_500k.shp"); new = gpd.read_file(D + "new/cb_2023_us_county_500k.shp")
old = old[old.STATEFP == "09"][["GEOID", "NAME", "geometry"]].rename(columns={"GEOID": "old_fips", "NAME": "old_name"})
new = new[new.STATEFP == "09"][["GEOID", "NAME", "geometry"]].rename(columns={"GEOID": "new_fips", "NAME": "new_name"})
print(len(old), "legacy counties:", sorted(old.old_fips), "|", len(new), "planning regions:", sorted(new.new_fips))
old, new = old.to_crs(5070), new.to_crs(5070)
ov = gpd.overlay(old, new, how="intersection", keep_geom_type=True); ov["a"] = ov.geometry.area
ov["share_of_old"] = ov.a / ov.groupby("old_fips").a.transform("sum"); ov["share_of_new"] = ov.a / ov.groupby("new_fips").a.transform("sum")
x = ov[ov.share_of_old > 0.005][["old_fips", "old_name", "new_fips", "new_name", "share_of_old", "share_of_new"]].round(4).sort_values(["old_fips", "share_of_old"], ascending=[True, False])
x.to_csv("ref/ct_county_to_planning_region.csv", index=False)
print(x.to_string(index=False))
print("old counties -> number of regions:", x.groupby("old_fips").size().to_dict())
print("regions <- number of old counties:", x.groupby("new_fips").size().to_dict())
