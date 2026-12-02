"""Three maps for the story, drawn from the XOE exports in data/story/ (run scripts/story_geo_data.py first).
  map_crashes.png   every fatal crash with GPS as a point (rural vs urban as coded by police)
  map_rates.png     deaths per 100,000 residents a year by county, counties under 5,000 people hatched
  map_ems.png       median minutes until EMS arrived (counties with 5+ recorded times); counties with no active hospital outlined
Counties come from the Census 2023 cartographic boundary file (500k); the root has 3,144 counties on the 2022+ Connecticut planning regions."""
import rawpaths  # scripts/rawpaths.py: raw/<source>/<date> folders
import numpy as np, pandas as pd, geopandas as gpd, matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import Normalize
from matplotlib import cm
from matplotlib.patches import Patch

SHP = f"{rawpaths.latest('ct_geo')}/new/cb_2023_us_county_500k.shp"; OUT = "docs/story_images/"
BG, FG, MUTED, EDGE = "#0c1117", "#f2f5f8", "#8b98a6", "#2a3542"
RURAL, URBAN = "#ff8a3d", "#4cc9f0"
REGIONS = {"conus": ("EPSG:5070", lambda f: ~f.isin([2, 15])), "ak": ("EPSG:3338", lambda f: f == 2), "hi": ("ESRI:102007", lambda f: f == 15)}

k = pd.read_parquet("data/story/county.parquet"); c = pd.read_parquet("data/story/crash_points.parquet").dropna(subset=["lat", "lon"])
g = gpd.read_file(SHP); g = g[g.STATEFP.astype(int) <= 56].copy(); g["fips"] = g.GEOID.astype(int)
g = g.merge(k, on="fips", how="inner"); assert len(g) == len(k) == 3144, (len(g), len(k))
g["rate"] = g["Deaths 2015-2024"] / g["Population 2020"] * 1e5 / 10
med = c.dropna(subset=["EMS Arrival (min after crash)"]).groupby("fips")["EMS Arrival (min after crash)"].agg(["median", "size"]); g = g.merge(med, left_on="fips", right_index=True, how="left")
g["nohosp"] = g["Active hospitals"] == 0
pts = gpd.GeoDataFrame(c, geometry=gpd.points_from_xy(c.lon, c.lat), crs=4326)

def layout(title, sub):
    fig = plt.figure(figsize=(11, 7.2), dpi=170, facecolor=BG)
    fig.text(0.03, 0.955, title, color=FG, fontsize=19, fontweight="bold", va="top"); fig.text(0.03, 0.905, sub, color=MUTED, fontsize=10.5, va="top")
    ax = {"conus": fig.add_axes([0.0, 0.03, 1.0, 0.84]), "ak": fig.add_axes([0.02, 0.03, 0.2, 0.27]), "hi": fig.add_axes([0.23, 0.03, 0.13, 0.13])}
    for a in ax.values(): a.set_axis_off(); a.set_facecolor(BG)
    return fig, ax

def each_region(draw):
    for name, (crs, sel) in REGIONS.items():
        yield name, crs, g[sel(g.fips // 1000)].to_crs(crs), pts[sel(pts.fips // 1000)].to_crs(crs)

def fit(ax, gr):
    x0, y0, x1, y1 = gr.total_bounds; ax.set_xlim(x0, x1); ax.set_ylim(y0, y1); ax.set_aspect("equal")

def save(fig, name):
    fig.savefig(OUT + name, facecolor=BG); plt.close(fig); print("wrote", OUT + name)

# ---- map 1: every fatal crash
fig, ax = layout("America drawn by its fatal crashes", f"{len(c):,} fatal crashes with GPS, 2015-2024. Orange = rural location, blue = urban, as coded by the police. No roads were drawn.")
for name, crs, gr, pr in each_region(None):
    a = ax[name]; gr.plot(ax=a, facecolor="none", edgecolor=EDGE, linewidth=0.25)
    for lab, colr in (("Urban", URBAN), ("Rural", RURAL)):
        p = pr[pr["Rural / Urban"] == lab]; a.scatter(p.geometry.x, p.geometry.y, s=0.55, c=colr, alpha=0.38, linewidths=0, rasterized=True)
    fit(a, gr)
fig.legend(handles=[Patch(color=RURAL, label="Rural crash location"), Patch(color=URBAN, label="Urban crash location")], loc="lower right", bbox_to_anchor=(0.97, 0.05), frameon=False, labelcolor=FG, fontsize=10)
save(fig, "map_crashes.png")

# ---- map 2: death rate by county
fig, ax = layout("Deaths on the road, per 100,000 residents a year", "Fatal crashes 2015-2024 by county, 2020 population. Hatched counties have under 5,000 people, where a few deaths swing the rate.")
norm = Normalize(0, 45); cmap = plt.get_cmap("plasma")
for name, crs, gr, pr in each_region(None):
    a = ax[name]; big = gr[gr["Population 2020"] >= 5000]; small = gr[gr["Population 2020"] < 5000]
    big.plot(ax=a, column="rate", cmap=cmap, norm=norm, edgecolor=BG, linewidth=0.12)
    small.plot(ax=a, facecolor="#3a4756", edgecolor=BG, linewidth=0.12); small.plot(ax=a, facecolor="none", edgecolor="#6b7b8c", hatch="////", linewidth=0)
    fit(a, gr)
cax = fig.add_axes([0.57, 0.06, 0.24, 0.016]); cb = fig.colorbar(cm.ScalarMappable(norm=norm, cmap=cmap), cax=cax, orientation="horizontal", extend="max")
cb.ax.tick_params(colors=MUTED, labelsize=9); cb.outline.set_edgecolor(EDGE); fig.text(0.57, 0.092, "deaths per 100,000 a year (capped at 45)", color=MUTED, fontsize=9)
save(fig, "map_rates.png")

# ---- map 3: EMS minutes + counties with no hospital
fig, ax = layout("Minutes until help arrives", "Median minutes to EMS arrival, counties with 5+ recorded times (grey: fewer). White outline: no active hospital.")
norm = Normalize(5, 30); cmap = plt.get_cmap("viridis")
for name, crs, gr, pr in each_region(None):
    a = ax[name]; ok = gr[gr["size"] >= 5]; no = gr[~(gr["size"] >= 5)]
    no.plot(ax=a, facecolor="#2b3646", edgecolor=BG, linewidth=0.12); ok.plot(ax=a, column="median", cmap=cmap, norm=norm, edgecolor=BG, linewidth=0.12)
    gr[gr.nohosp].plot(ax=a, facecolor="none", edgecolor="white", linewidth=0.55)
    fit(a, gr)
cax = fig.add_axes([0.57, 0.06, 0.24, 0.016]); cb = fig.colorbar(cm.ScalarMappable(norm=norm, cmap=cmap), cax=cax, orientation="horizontal", extend="max")
cb.ax.tick_params(colors=MUTED, labelsize=9); cb.outline.set_edgecolor(EDGE); fig.text(0.57, 0.092, "median minutes to EMS arrival (capped at 30)", color=MUTED, fontsize=9)
save(fig, "map_ems.png")
print("counties with no active hospital:", int(g.nohosp.sum()), "| counties with >=5 EMS times:", int((g['size'] >= 5).sum()), "| hatched small counties:", int((g['Population 2020'] < 5000).sum()))
