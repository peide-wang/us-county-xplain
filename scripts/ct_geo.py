"""Connecticut geography helpers: legacy counties (pre-2022 codes, still used by FEMA, NOAA, FARS, CMS) -> 2022+ planning regions (County root)."""
import rawpaths  # scripts/rawpaths.py: raw/<source>/<date> folders
import functools, geopandas as gpd, numpy as np, pandas as pd
D = f"{rawpaths.latest('ct_geo')}/"
OLD_CT = ["09001", "09003", "09005", "09007", "09009", "09011", "09013", "09015"]

@functools.lru_cache(None)
def renames():
    r = pd.read_csv("ref/fips_renames.csv", dtype=str); return dict(zip(r.old_fips, r.new_fips))

@functools.lru_cache(None)
def crosswalk(min_share=0.05):
    x = pd.read_csv("ref/ct_county_to_planning_region.csv", dtype={"old_fips": str, "new_fips": str})
    return x[x.share_of_old >= min_share][["old_fips", "new_fips", "share_of_old", "share_of_new"]].reset_index(drop=True)

@functools.lru_cache(None)
def largest_region():
    x = crosswalk(); return x.sort_values("share_of_old", ascending=False).drop_duplicates("old_fips").set_index("old_fips").new_fips.to_dict()

@functools.lru_cache(None)
def regions():
    g = gpd.read_file(D + "new/cb_2023_us_county_500k.shp"); g = g[g.STATEFP == "09"][["GEOID", "geometry"]].rename(columns={"GEOID": "new_fips"})
    return g.to_crs(4326)

def locate(lat, lon):
    """Planning-region FIPS for WGS84 points (NaN where coordinates are missing or outside Connecticut)."""
    pts = gpd.GeoDataFrame({"i": np.arange(len(lat))}, geometry=gpd.points_from_xy(np.asarray(lon, float), np.asarray(lat, float)), crs=4326)
    ok = np.isfinite(np.asarray(lat, float)) & np.isfinite(np.asarray(lon, float)); out = pd.Series(np.nan, index=range(len(lat)), dtype=object)
    j = gpd.sjoin(pts[ok], regions(), how="inner", predicate="within")
    out.loc[j.i.values] = j.new_fips.values
    return out.values

def expand_legacy(df, col="fips_str"):
    """Rows whose `col` is a legacy CT county are replicated to every overlapping planning region (share >= 5%).
    Returns (frame, copies) where `copies` = number of regions each original row went to (1 for non-CT rows); adds geo_basis."""
    df = df.copy(); df["geo_basis"] = "county"
    m = df[col].isin(OLD_CT)
    if not m.any(): return df, pd.Series(1, index=df.index)
    ct = df[m].reset_index().rename(columns={"index": "_orig"}).merge(crosswalk(), left_on=col, right_on="old_fips", how="inner")
    ct[col] = ct.new_fips; ct["geo_basis"] = "ct_legacy_county_overlap"; ct["_copies"] = ct.groupby("_orig")[col].transform("nunique")
    out = pd.concat([df[~m], ct.drop(columns=["_orig", "old_fips", "new_fips", "share_of_old", "share_of_new", "_copies"])], ignore_index=True)
    return out, None
