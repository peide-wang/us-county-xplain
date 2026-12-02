# Are rural roads deadlier? Ten years of US crash data, a few clicks and a few lines of code

> **About this post.** The data, the numbers, the charts and the mistakes are real and can be reproduced from the scripts in the [GitHub repository](https://github.com/peide-wang/us-county-xplain). The analysis runs in Xplain Data ObjectAnalytics, and the screenshots come from its user interface, ObjectExplorer, running on my own computer with a development build of the server, so the screens may differ slightly from a fresh Community Edition install.

## The short answer

Yes. Per resident, the road kills about twice as many people in nonmetro counties as in metro counties: 21.0 against 10.3 deaths per 100,000 residents a year, 2015 to 2024.

- It is not a few states. The rural rate is higher in 47 of 48 states.
- Poverty, income, age and education explain part of it. Adjusted for them, the most rural counties still have 1.5 times the metro death rate.
- It is not more drinking (alcohol in 15.0% of metro deaths, 15.3% of nonmetro deaths). Rollovers are more common in rural crashes (12.8% against 5.8%), and EMS takes longer to arrive (median 14 minutes against 8).
- The rates are per resident, not per mile driven, and the data covers fatal crashes only.

## Why I started, and what I wanted to know

Road deaths usually reach me as one national number, and that number never says where people die. I got curious. Are rural roads really more dangerous than city roads, or do they only feel that way? And if they are, why? I wanted to see it on a map, county by county, and to check the answers myself.

Before I opened any data I wrote down what I wanted to know:

1. Are rural roads really deadlier than city roads, and by how much?
2. Is that true everywhere, or only in a few places?
3. Is it about poverty, age and income, or about the road itself?
4. Who dies, and how? Is it drinking, speeding and unbelted drivers, or something else?
5. Does help take longer to arrive in the countryside, and do hospitals matter?
6. Where is it worst, and can I trust the number enough to put it in a story?

## Getting the data

Everything here is free public data from US federal agencies. I kept each download in its own folder, `raw/<source>/<date>/`, and never edited a file in it. Two practical things: the Census API wants a free key (request one at `api.census.gov/data/key_signup.html` and keep it in a `.env` file outside version control), and a short User-Agent such as `road-safety-notes/0.1` kept the other servers happy.

| Source | What I took from it | How I got it |
|---|---|---|
| **NHTSA FARS** | every fatal crash with its vehicles and people, 2015 to 2024 | ten zip files, one per year: `static.nhtsa.gov/nhtsa/downloads/FARS/<year>/National/FARS<year>NationalCSV.zip` (305 MB in total) |
| **USDA rural-urban codes** | the county list, each county's 2020 Census population and its code from 1 to 9 | one CSV: `www.ers.usda.gov/sites/default/files/_laserfiche/DataFiles/53251/Ruralurbancontinuumcodes2023.csv` (0.6 MB) |
| **Census ACS 5-year, 2024 release** | poverty, median income, age and education by county | one API call: `api.census.gov/data/2024/acs/acs5?get=<variables>&for=county:*&in=state:*&key=<your key>` |
| **CMS Provider of Services** | hospitals, including closed ones | the newest quarterly CSV, found through the catalogue at `data.cms.gov/data.json` (10.8 MB) |
| **Census boundary files** | county outlines for the maps and for Connecticut | `www2.census.gov/geo/tiger/GENZ2023/shp/cb_2023_us_county_500k.zip` (11 MB), plus the 2021 file for the old Connecticut counties |

The first surprise was small. The FARS directory page returns an error, but the file URLs work.

```python
# Step 1: find the FARS files. The directory listing is a dead end; the file URLs work.
import requests
H = {"User-Agent": "road-safety-notes/0.1"}
base = "https://static.nhtsa.gov/nhtsa/downloads/FARS/"
print("directory:", requests.head(base, headers=H, timeout=30, allow_redirects=True).status_code)
total = 0
for year in range(2015, 2025):
    r = requests.head(f"{base}{year}/National/FARS{year}NationalCSV.zip", headers=H, timeout=30, allow_redirects=True)
    mb = int(r.headers["Content-Length"]) / 1e6; total += mb
    print(year, r.status_code, f"{mb:5.1f} MB")
print(f"ten years of FARS: {total:.0f} MB zipped")
```
```text
directory: 404
2015 200  29.9 MB
2016 200  26.8 MB
2017 200  26.8 MB
2018 200  26.9 MB
2019 200  27.0 MB
2020 200  31.0 MB
2021 200  35.2 MB
2022 200  34.7 MB
2023 200  34.2 MB
2024 200  32.7 MB
ten years of FARS: 305 MB zipped
```

Once everything was downloaded I counted what I had. If your numbers match these, nothing was cut short.

```text
RUCC counties: 3235 | attributes: ['Description', 'Population_2020', 'RUCC_2023']
Gazetteer counties: 3222 | states and territories: 52
ACS county rows: 3222 | outside Puerto Rico: 3144
CMS hospital rows: 13598 | provider category: ['01'] | terminated (code != 00): 6565
2023 boundary features: 3235 | 50 states + DC: 3144 | Connecticut: 9 planning regions
2021 boundary features: 3234 | Connecticut: 8 legacy counties
FARS 2015: 32,538 crashes, 35,484 deaths
FARS 2024: 36,297 crashes, 39,254 deaths
FARS deaths 2015-2024: 389,190
```

The USDA file and the ACS both include Puerto Rico, which is why they have more rows than the 3,144 counties of the 50 states and DC that I kept. The FARS total of 389,190 deaths shrinks to 389,141 later, because 49 deaths are in crashes whose county code is unknown or cannot be placed.

A few things cost me time, so here they are in one place:

- **FARS files** are Latin-1. The text `None` is a real category, and pandas silently turns it into a missing value unless you tell it not to. Case numbers restart every year, and the blood-alcohol column uses the numbers 995 to 999 for "not reported" and "not tested".
- **The USDA host** `ers.usda.gov` stopped resolving while I worked. `www.ers.usda.gov` serves the same file.
- **ACS** codes a missing value as a large negative number such as -666666666.
- **CMS** changes the file name every quarter, which is why the catalogue lookup is worth the trouble. A termination date is not always a closure. Code `01` means "merger or closure", and 226 hospitals ended on a single day in 2023, the end of the COVID-19 emergency.
- **Connecticut** replaced its eight counties with nine planning regions in 2022. The county list and the maps use the new regions, but FARS and CMS still use the old counties. I built a crosswalk from the 2023 and 2021 boundary files, placed crashes by their GPS point, and placed hospitals by the centroid of their ZIP code. Two counties were also renamed (Shannon County, SD became Oglala Lakota, and Wade Hampton, AK became Kusilvak), and the old codes need mapping.

The full steps, with the scripts and every link, are in [`docs/getting_the_data.md`](https://github.com/peide-wang/us-county-xplain/blob/main/docs/getting_the_data.md) in the [GitHub repository](https://github.com/peide-wang/us-county-xplain).

After cleaning I had 358,414 fatal crashes, 631,444 vehicles and 882,214 people, and 389,141 deaths, across 3,144 counties.

## How I ended up with Xplain Data

I wanted to ask questions across crash, vehicle and person without writing five joins per question, and Xplain Data ObjectAnalytics keeps those objects in one tree. I also wanted to see how far the free Community Edition goes on a real public dataset, so I built this story the way a newcomer could, from open data to a first answer. The Xplain Data ["Try Causal AI for Free"](https://xplain-data.de/getting-started/) page offers it. Its examples are about healthcare, disease progression and kidney failure, and there is an online demo with synthetic patients, so it was not obvious that roads would fit. They do.

![The Xplain Data launcher](story_images/screens/xoe_launcher.png)

The free edition runs on your own machine. According to the Xplain Data pricing page it allows up to 30 million records and one user, and the license renews every six months. My data fit easily: about 1.9 million rows for the road story, about 8 million for everything I had loaded. To install it you register on the license service, put the license file into an `xdata` folder in your home directory and run the installer from the community forum. The [Getting started page](https://xplain-data.de/getting-started/) and the Installation chapter of the [documentation](https://docs.xplain-data.de/) have the current versions, memory needs and start-up steps.

## One tree instead of five tables

Xplain Data describes data as an **object tree**. Mine looked like this.

![County at the root, with Crash, Vehicle and Person below it](story_images/tree_diagram.png)

A county has crashes. A crash has vehicles. A vehicle has people. Hospitals and ACS records hang beside the crashes, also under the county.

I described the tree in a small YAML file and imported it with the Python importer.

```bash
# Step 2: describe the object tree in YAML (excerpt of config/xplain_import.yaml), then let the importer print its plan.
#
#   - name: County        role: root    file: data/xplain/county.csv   primary_key: fips
#   - name: Crash         role: child   parent: County    file: data/xplain/crash.csv     primary_key: crash_id   foreign_keys: [fips]
#   - name: Vehicle       role: child   parent: Crash     file: data/xplain/vehicle.csv   primary_key: veh_no     foreign_keys: [fips, crash_id]
#   - name: Person        role: child   parent: Vehicle   file: data/xplain/person.csv    primary_key: per_no     foreign_keys: [fips, crash_id, veh_no]
xplain-csv-import --config config/xplain_import.yaml --dry-run | grep -E "^\s+\[[0-9]+\]|parent|foreign_keys" | sed -n 1,40p
```
```text
  [1] County  (file=data/xplain/county.csv, role=root)
  [2] DisasterDeclaration  (file=data/xplain/declaration.csv, role=child)
       parent      : County
       foreign_keys: ['fips']
  [3] StormEvent  (file=data/xplain/storm_event.csv, role=child)
       parent      : County
       foreign_keys: ['fips']
  [4] StormFatality  (file=data/xplain/storm_fatality.csv, role=child)
       parent      : StormEvent
       foreign_keys: ['fips', 'event_id']
  [5] ClimateMonth  (file=data/xplain/climate_month.csv, role=child)
       parent      : County
       foreign_keys: ['fips']
  [6] LaborMonth  (file=data/xplain/labor_month.csv, role=child)
       parent      : County
       foreign_keys: ['fips']
  [7] DemographyYear  (file=data/xplain/demography_year.csv, role=child)
       parent      : County
       foreign_keys: ['fips']
  [8] Crash  (file=data/xplain/crash.csv, role=child)
       parent      : County
       foreign_keys: ['fips']
  [9] Vehicle  (file=data/xplain/vehicle.csv, role=child)
       parent      : Crash
       foreign_keys: ['fips', 'crash_id']
  [10] Person  (file=data/xplain/person.csv, role=child)
       parent      : Vehicle
       foreign_keys: ['fips', 'crash_id', 'veh_no']
  [11] Hospital  (file=data/xplain/hospital.csv, role=child)
       parent      : County
       foreign_keys: ['fips']
```

Then I opened ObjectExplorer. The tree was there, with the county's attributes and every child object.

![The object tree in ObjectExplorer](story_images/screens/xoe_tree_county.png)

Expanding Crash showed the attributes I had imported (fatalities, rural or urban, the time EMS arrived) and its child, Vehicle.

![The Crash branch of the object tree](story_images/screens/xoe_tree_crash.png)

## The first question

The Python package, `xplain` (called XplainPy), talks to the same server. My first query asked for deaths and residents, grouped by whether a county is metro or not.

```python
# Step 3: the first question. Deaths come from Crash, residents from County, and both are grouped by a County attribute.
import xplain
with xplain.connect("local", startup="county_import") as s:
    deaths = (s.query_builder().aggregate("Crash", "SUM", dimension="Fatalities in Crash", name="deaths")
              .groupby("Metro / Nonmetro", object="County", dimension="Metro / Nonmetro").execute(leaves_only=True, strict=True))
    people = (s.query_builder().aggregate("County", "SUM", dimension="Population 2020", name="population")
              .groupby("Metro / Nonmetro", object="County", dimension="Metro / Nonmetro").execute(leaves_only=True, strict=True))
r = deaths.merge(people, on="Metro / Nonmetro").query("population > 0")
r["deaths per 100k per year"] = (r.deaths / r.population * 1e5 / 10).round(1)   # ten years, 2015-2024
print(r.to_string(index=False))
```
```text
Metro / Nonmetro  deaths  population  deaths per 100k per year
           metro  292810   285649622                      10.3
        nonmetro   96331    45799659                      21.0
```

Nonmetro counties hold 13.8% of the residents and 24.8% of the deaths. Per person, the road kills about twice as many people in the countryside.

## The aha: a question about people, grouped by a county

I wanted to know who dies. That is a question about **people**, three levels below the county, and I wanted it split by a county attribute. In a spreadsheet or SQL this is two joins, and I would have to check that I had not multiplied rows. In Xplain Data I selected the fatal people, grouped them by type and by the county attribute, and that was the whole query.

```python
# Step 4, the aha: a question about PEOPLE (grandchildren), grouped by a COUNTY attribute (the root). No join written anywhere.
import xplain
with xplain.connect("local", startup="county_import") as s:
    r = (s.query_builder()
         .aggregate("Person", "COUNT", dimension="Age", name="deaths")
         .groupby("Person Type", object="Person", dimension="Person Type")
         .groupby("Metro / Nonmetro", object="County", dimension="Metro / Nonmetro")
         .selection("Fatal", object="Person", dimension="Fatal", selected_states=["yes"])
         .execute(leaves_only=True, strict=True))
t = r[r.deaths > 0].pivot_table(index="Person Type", columns="Metro / Nonmetro", values="deaths", aggfunc="sum")
print(t.sort_values("metro", ascending=False).head(4).to_string())
vulnerable = t.loc[["Pedestrian", "Bicyclist"]].sum() / t.sum() * 100
print("\npedestrians + cyclists, share of deaths (%):"); print(vulnerable.round(1).to_string())
```
```text
Metro / Nonmetro                              metro  nonmetro
Person Type                                                  
Driver of a Motor Vehicle In-Transport     176747.0   68432.0
Pedestrian                                  59011.0    7355.0
Passenger of a Motor Vehicle In-Transport   45857.0   18807.0
Bicyclist                                    8325.0    1121.0

pedestrians + cyclists, share of deaths (%):
Metro / Nonmetro
metro       23.0
nonmetro     8.8
```

In metro counties 23.0% of the dead were pedestrians or cyclists. In nonmetro counties it was 8.8%. In the countryside most of the dead were in a vehicle. In the cities nearly a quarter were on foot or on a bike.

That is the second half of the trick. Hospitals sit beside the crashes, so I could not group crashes by them directly. I lifted a count of active hospitals up onto the county, and from then on it was just another county attribute.

```python
# Step 5: hospitals hang under County, next to Crash. To compare crash deaths with them, lift a count of active hospitals onto County.
import xplain
with xplain.connect("local", startup="county_import") as s:
    s.dimensions.add_aggregation_dimension(
        target_object="County", dimension="Active hospitals", aggregation={"object": "Hospital", "type": "COUNT"},
        selections=[{"attribute": {"object": "Hospital", "dimension": "Hospital Status", "attribute": "Hospital Status"}, "selectedStates": ["Active"]}])
    counties = s.query.get_instance_as_dataframe([{"object": "County", "dimension": d} for d in ("fips", "County Name", "State", "Population 2020", "Active hospitals")])
counties.columns = [c.split(".", 1)[1] for c in counties.columns]
print(counties.head(3).to_string(index=False))
print(f"\ncounties: {len(counties):,} | with no active hospital: {(counties['Active hospitals'] == 0).sum()} | living there: {counties[counties['Active hospitals'] == 0]['Population 2020'].sum() / 1e6:.1f} million people")
```
```text
 fips    County Name State  Population 2020  Active hospitals
 1001 Autauga County    AL            58805                 1
 1003 Baldwin County    AL           231767                 4
 1005 Barbour County    AL            25223                 1

counties: 3,144 | with no active hospital: 687 | living there: 10.7 million people
```

## Python and the UI on one session

Everything so far ran in scripts, and I wanted to see it in ObjectExplorer too. In developer mode ObjectExplorer shows the **Session-ID** (menu, All settings, Session). The Python package can attach to that same session instead of starting its own, so everything Python does shows up in ObjectExplorer. I pass the ID in an environment variable and never write it into a file. All steps below are in `scripts/story_live_session.py`.

```python
s = xplain.connect(url=os.environ.get("XPLAIN_URL", "http://localhost:8080"), http_session_id=os.environ["XPLAIN_SESSION_ID"])
s.startup("road_safety")
```

The first call loads the story's own startup into the session I am looking at. The full import has eleven objects. The `road_safety` startup keeps six of them (County, DemographyYear, Crash, Vehicle, Person, Hospital) on the same data files, and it carries the 15 derived dimensions of this story as a startup script: one bin per rural-urban code, the year and alcohol bands, and the counts lifted onto the county, such as deaths, fatal crashes and active hospitals. `scripts/build_road_safety_startup.py` writes that file.

After a reload, the tree shows the smaller tree, with the lifted dimensions already under County and an empty canvas.

![ObjectExplorer after Python loaded the road_safety startup: the object tree with the lifted dimensions, and an empty canvas](story_images/screens/live_0_before.png)

Then the script opens my questions as **dynamic requests**, the same kind of request ObjectExplorer uses for its own windows.

```python
def window(name, aggs, gbs, sels=()):
    """Open a dynamic request: ObjectExplorer shows it as a window and recomputes it when selections change.
    aggs: (object, dimension, type, label); gbs: (object, dimension, attribute); sels: (object, dimension, states)."""
    q = xplain.QueryConfig(); q.set_name(name)
    for o, d, t, n in aggs: q.add_aggregation(object_name=o, dimension_name=d, type=t, aggregation_name=n)
    for o, d, a in gbs: q.add_groupby(attribute_name=a, object_name=o, dimension_name=d)
    for o, d, st in sels: q.add_selection(attribute_name=d, object_name=o, dimension_name=d, selected_states=st)
    s.query.open_request(q.request, delete_if_exists=True)
    print("opened:", name)

deaths = ("Crash", "Fatalities in Crash", "SUM", "deaths")
residents = ("County", "Population 2020", "SUM", "residents")
window("Deaths and residents by county type", [deaths, residents], [("County", "Metro / Nonmetro", "Metro / Nonmetro")])
window("Deaths and residents by rural-urban code", [deaths, residents], [("County", "Rural-Urban Continuum Code 2023", "RUCC code")])
window("Who dies, by county type", [("Person", "Age", "COUNT", "deaths")], [("Person", "Person Type", "Person Type"), ("County", "Metro / Nonmetro", "Metro / Nonmetro")],
       [("Person", "Fatal", ["yes"])])
window("Rollovers by county type", [("Vehicle", "Model Year", "COUNT", "vehicles")], [("Vehicle", "Rollover Status", "Rollover Status"), ("County", "Metro / Nonmetro", "Metro / Nonmetro")],
       [("Vehicle", "Vehicle Record", ["listed"])])
```
```text
opened: Deaths and residents by county type
opened: Deaths and residents by rural-urban code
opened: Who dies, by county type
opened: Rollovers by county type
```

After a reload the four windows were on the canvas. I collapsed the object tree and placed the windows side by side so none covers another. Each window with two grouping dimensions has a column for the total, one for metro, one for nonmetro and one for an empty "null" group, so I scrolled the two outer windows sideways to bring the nonmetro columns into view. ObjectExplorer prints numbers in the European format, so 389.141 means 389,141.

![The four windows Python opened: who dies by county type, deaths and residents by county type, by rural-urban code, and rollovers by county type](story_images/screens/live_1_windows.png)

Every number is one I had computed in my scripts. The top right window gives the first answer: 292,810 deaths for 285.6 million metro residents, 96,331 for 45.8 million nonmetro residents. The window by rural-urban code uses the one-bin-per-code attribute from the startup, and its total, 389.141, is the same as the 389,141 deaths I counted outside Xplain Data.

![The window with deaths and residents by rural-urban code, and its total](story_images/screens/live_2_rucc_total.png)

The part that made me smile was the selection. A selection is shared state, so I set one from Python.

```python
s.select.select(selection={"attribute": att("Crash", "Rural / Urban"), "selectedStates": ["Rural"]})
print("selected: Crash / Rural / Urban = Rural")
```
```text
selected: Crash / Rural / Urban = Rural
```

In ObjectExplorer the filter icon lit up and every open window recomputed for rural crashes only. The total fell from 389.141 to 169.621, and drivers killed fell from 245.179 to 122.301.

![The same windows after Python selected the rural crashes](story_images/screens/live_4_selection_rural.png)

I checked the new totals against the data outside Xplain Data.

```text
deaths in crashes coded Rural: 169621 | all deaths: 389141
drivers killed: 245179 | drivers killed in rural crashes: 122301
```

A second call cleared the selection, and the windows returned to their old numbers. Then the script closed these four windows and opened two for the fifth question, so the canvas never got crowded.

```python
window("EMS arrival, rural vs urban crashes", [("Crash", "EMS Arrival (min after crash)", "AVG", "avg minutes"), ("Crash", "EMS Arrival (min after crash)", "COUNT", "crashes")],
       [("Crash", "Rural / Urban", "Rural / Urban")])
# 'Active hospitals' is lifted from Hospital onto County by the startup; ]-1,0] means none
window("Nonmetro counties: deaths and residents by hospitals", [deaths, residents], [("County", "Active hospitals", "Hospital band")], [("County", "Metro / Nonmetro", ["nonmetro"])])
```

The hospital window groups counties by **Active hospitals**, the count the startup lifted from Hospital onto County. It is highlighted in the tree on the left.

![The object tree with the lifted Active hospitals dimension, next to the EMS and hospital windows](story_images/screens/live_3_tree_active_hospitals.png)

On average EMS took 21.4 minutes to reach rural crashes and 12.4 to reach urban ones, where a time was recorded. Averages are pulled up by a few very long waits, which is why the findings below use medians. In nonmetro counties without an active hospital (the `]-1,0]` row), 13,193 people died on the road for 4,978,654 residents. That is 26.5 per 100,000 a year, against 20.4 in nonmetro counties with a hospital.

Two details for anyone who tries this. Windows that Python opens appear after a reload of the page, while selections show up at once. And after a change from Python, the canvas sometimes needs a click on an empty spot before it redraws.

## Maps from coordinates

FARS records a latitude and longitude for almost every crash, 356,908 of 358,414. Getting them out of Xplain Data is one export. The dimensions I ask for are listed in two Python lists, `CRASH` and `COUNTY` (for example `Crash Latitude (x10000)`, `Rural / Urban`, `EMS Arrival`), `X` is my small helper module with the session settings, and the result is a pandas data frame.

```python
with xplain.connect(X.PROFILE, startup=X.STARTUP) as s:
    X.build_dimensions(s, steps)
    c = s.query.get_instance_as_dataframe([{"object": "Crash", "dimension": d} for d in CRASH]); c.columns = [x.split(".", 1)[1] for x in c.columns]
    k = s.query.get_instance_as_dataframe([{"object": "County", "dimension": d} for d in COUNTY]); k.columns = [x.split(".", 1)[1] for x in k.columns]
c["lat"] = c["Crash Latitude (x10000)"] / 1e4; c["lon"] = c["Crash Longitude (x10000)"] / 1e4
k["lat"] = k["Latitude (x10000)"] / 1e4; k["lon"] = k["Longitude (x10000)"] / 1e4
```
```text
crash export: 358,414 rows | with GPS: 356,908 | unique crash_id per county: True
deaths in export: 389141 | lat range 19.0351 71.3027 | lon range -174.2042 -67.0151
county export: 3,144 rows | deaths: 389,141
wrote data/story/*.parquet
```

Then geopandas and matplotlib take over. I load the county boundaries from the Census cartographic file, join the county table from Xplain Data onto them, and turn the crash points into a geographic layer.

```python
k = pd.read_parquet("data/story/county.parquet"); c = pd.read_parquet("data/story/crash_points.parquet").dropna(subset=["lat", "lon"])
g = gpd.read_file(SHP); g = g[g.STATEFP.astype(int) <= 56].copy(); g["fips"] = g.GEOID.astype(int)
g = g.merge(k, on="fips", how="inner"); assert len(g) == len(k) == 3144, (len(g), len(k))
g["rate"] = g["Deaths 2015-2024"] / g["Population 2020"] * 1e5 / 10
med = c.dropna(subset=["EMS Arrival (min after crash)"]).groupby("fips")["EMS Arrival (min after crash)"].agg(["median", "size"]); g = g.merge(med, left_on="fips", right_index=True, how="left")
g["nohosp"] = g["Active hospitals"] == 0
pts = gpd.GeoDataFrame(c, geometry=gpd.points_from_xy(c.lon, c.lat), crs=4326)
```

Alaska and Hawaii get their own small maps in their own projections, so the helpers below create three drawing areas and fit each to its region.

```python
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
```

The crash map is then a loop that draws a county outline and scatters the points, urban first and rural on top. I drew no roads.

```python
# ---- map 1: every fatal crash
fig, ax = layout("America drawn by its fatal crashes", f"{len(c):,} fatal crashes with GPS, 2015-2024. Orange = rural location, blue = urban, as coded by the police. No roads were drawn.")
for name, crs, gr, pr in each_region(None):
    a = ax[name]; gr.plot(ax=a, facecolor="none", edgecolor=EDGE, linewidth=0.25)
    for lab, colr in (("Urban", URBAN), ("Rural", RURAL)):
        p = pr[pr["Rural / Urban"] == lab]; a.scatter(p.geometry.x, p.geometry.y, s=0.55, c=colr, alpha=0.38, linewidths=0, rasterized=True)
    fit(a, gr)
fig.legend(handles=[Patch(color=RURAL, label="Rural crash location"), Patch(color=URBAN, label="Urban crash location")], loc="lower right", bbox_to_anchor=(0.97, 0.05), frameon=False, labelcolor=FG, fontsize=10)
save(fig, "map_crashes.png")
```

![Every fatal crash in the United States as a dot, rural in orange and urban in blue](story_images/map_crashes.png)

The interstates and every metropolitan area appear by themselves. This was the moment I stopped looking at tables.

Next, the death rate per county. The choropleth is a few lines on top of the same helpers. Counties under 5,000 people are hatched (320 of them), because there a few deaths swing the rate.

```python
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
```

![Deaths per 100,000 residents a year by county](story_images/map_rates.png)

By Census region the South is highest at 15.0 deaths per 100,000 a year and the Northeast lowest at 6.8. Within the South, the East South Central states reach 18.5. The Mountain West lights up too (13.5), while New England (7.1) and the Middle Atlantic (6.7) are dark.

Last, the median minutes until EMS reached the scene. White outlines mark the 687 counties with no active hospital. It uses the same pattern, with a median per county and a second layer for the outlines. The full code for all three maps is in `scripts/story_geo_data.py` and `scripts/story_maps.py`.

![Median minutes until EMS arrives, with counties that have no hospital outlined](story_images/map_ems.png)

Among counties with at least five recorded arrival times, those with no hospital had a median wait of 15 minutes against 12 for the others. In 24.9% of them the median was 20 minutes or more, against 12.3%.

## What the numbers say

**Question 1. The more rural, the deadlier.** The rate climbs from 8.9 deaths per 100,000 residents a year in large metro counties to 27.0 in the most remote ones.

![Death rate by USDA rural-urban code](story_images/chart_gradient.png)

**Question 2. It is not a few states.** Inside each state, the rural rate is higher in 47 of 48 states.

![Rural-to-metro ratio by state](story_images/chart_states.png)

**Question 3. Poverty, income, age and education explain part of it, not all.** Rural counties differ in more than distance. Within the same state, the most remote counties have 2.4 times the death rate of metro counties. Adjusted for poverty, income, the share of people over 65 and education, they still have 1.5 times the metro rate. "Adjusted" means the comparison holds those four values constant, so what is left is not explained by them. The gap shrinks, but it does not disappear.

Xplain Data did the preparation here, not the statistics. It lifted each county's deaths and the four Census values onto the county, and I exported one table with 3,144 rows. The adjustment itself is a weighted regression in Python (`statsmodels`) on the 2,823 counties with at least 5,000 residents and at least one death, with the state and the county type as the other terms.

![Rate ratio before and after controls](story_images/chart_controls.png)

**Question 4. The extra deaths are not more drinking or speeding.** The share of deaths with alcohol involved is 15.0% in metro and 15.3% in nonmetro counties. Speeding and seat belts look the same. What differs is the crash: rollovers (12.8% against 5.8%), ejections, and far fewer pedestrians.

![Mechanisms compared](story_images/chart_mechanisms.png)

**Question 5. Help takes longer.** Where police recorded it, EMS reached the scene in a median of 14 minutes at rural crashes and 8 at urban ones. In 13.2% of rural crashes it took more than half an hour, against 3.9%.

![EMS arrival times, rural and urban](story_images/chart_ems.png)

## What went wrong, and what I learned

**1. New Year's Day moved to the wrong year.** Xplain Data stores dates in the server's time zone. When I grouped deaths by the date hierarchy, the 113 deaths of January 1, 2015 landed in "2014", and the 103 deaths of January 1, 2016 landed in 2015. So 2015 came out 10 short.

```python
# Step 6: a trap. Group the same deaths by the date hierarchy, then by the integer Crash Year.
import xplain
with xplain.connect("local", startup="county_import") as s:
    by_date = (s.query_builder().aggregate("Crash", "SUM", dimension="Fatalities in Crash", name="deaths")
               .groupby("Crash Date", object="Crash", dimension="Crash Date", groupby_level_number=2).execute(leaves_only=True, strict=True))
    s.dimensions.add_number_ranges_attribute(object="Crash", dimension="Crash Year", attribute="Year bin", creation_mode="IRREGULAR",
                                             bin_boundaries=[list(range(2014, 2025))], upper_bin_boundary_included=True)
    by_year = (s.query_builder().aggregate("Crash", "SUM", dimension="Fatalities in Crash", name="deaths")
               .groupby("Year bin", object="Crash", dimension="Crash Year").execute(leaves_only=True, strict=True))
print("date hierarchy:"); print(by_date[by_date.deaths > 0].head(3).to_string(index=False))
print("\ninteger Crash Year:"); print(by_year[by_year.deaths > 0].head(3).to_string(index=False))
```
```text
date hierarchy:
Crash Date  deaths
      2014     113
      2015   35471
      2016   37836

integer Crash Year:
   Year bin  deaths
]2014,2015]   35481
]2015,2016]   37796
]2016,2017]   37470
```

The fix was to group on the integer crash year.

**2. Default bins hide the story.** The rural-urban code is a number, so Xplain Data grouped it as 1, 2, 3 to 5 and 6 to 10. I added one bin per code to get the nine-step gradient.

**3. The same label, spelled three ways.** FARS changed its wording over the years. "None Used", "None Used / Not Applicable" and "None Used/Not Applicable" are one idea, and they were three states. I wrote the harmonizing rules down in the script.

**4. My own bug.** The blood-alcohol column contained codes 995 to 999 for "not reported" and "not tested", and I had kept them as readings. It would have produced a false alcohol story. The labels shipped with the file gave it away, and I blanked those codes.

**5. Reconcile with a second tool.** I ran the whole analysis twice, once in pandas and once inside Xplain Data. All 209 figures agreed. Xplain Data did not find anything pandas could not. What it gave me was a model of the data where the question about people and the question about counties were the same question.

## The aha moments

- A person-level question, grouped by a county attribute, with no join.
- Drawing 356,908 dots and seeing the interstates appear.
- Nonmetro counties hold 13.8% of residents and 24.8% of deaths.
- Drinking and speeding were about the same. I had expected them to explain the gap, and they did not.

## Question 6: can I trust the number? And what next

Where is it worst? Among counties with at least 20,000 residents, the highest rates are Jasper County, South Carolina (61.8 deaths per 100,000 residents a year), Colleton County, South Carolina (55.7) and Fayette County, Texas (55.2).

I would not print those numbers without a warning. Cibola County, New Mexico, which is also in the top six, has 59% of its fatal crashes on interstates, against 12.5% nationally. Drivers passing through count in the deaths but not in the population, so the rate overstates the risk to the people who live there.

Other limits a reporter should know before quoting anything here:

- These are rates per resident, not per mile driven. People in the countryside drive more miles, and my data has no vehicle-miles, so I cannot say how much of the gap is exposure.
- FARS lists only fatal crashes. It shows who died and when, not how many people were hurt or saved.
- EMS arrival times exist for 48% of rural and 41% of urban crashes.
- In counties under 5,000 people a few deaths swing the rate. That is why 320 counties are hatched on the map.
- County comparisons describe associations, not causes, and they say nothing about any one driver.

What I would do next is add vehicle-miles and the crashes where everyone survived. The Community Edition is built around Causal AI, and I did not use it here. FARS lists only fatal crashes, so there is no outcome left to explain. With the non-fatal crashes added, "what makes a crash fatal" would become a question a causal model can try to answer.

## Sources

- Xplain Data: [Getting started](https://xplain-data.de/getting-started/), [pricing](https://xplain-data.de/pricing/), [documentation](https://docs.xplain-data.de/) (Installation, Data Import, Causal Discovery introduction).
- NHTSA FARS files: `static.nhtsa.gov/nhtsa/downloads/FARS/<year>/National/`.
- US Census Bureau: 2020 county populations, American Community Survey 5-year 2024, 2023 cartographic county boundaries.
- USDA Economic Research Service: Rural-Urban Continuum Codes 2023.
- CMS: Provider of Services file, 2026 Q3.
- Code and numbers, all in the [GitHub repository](https://github.com/peide-wang/us-county-xplain): `scripts/xoe_road_safety.py`, `docs/story_road_safety_xoe.json`, `docs/xoe_vs_pandas.md`.
