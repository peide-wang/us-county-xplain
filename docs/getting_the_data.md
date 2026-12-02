# Getting the data for the rural road deaths post

Every command and script below was run on 2026-12-02 in an empty folder, and every link worked that day. All of it is free, public US federal data. If a link fails later, see [When a link breaks](#when-a-link-breaks).

| Step | Source | Used for | Download |
|---|---|---|---|
| 0 | Setup | folders, Python, a free Census API key | none |
| 1 | NHTSA FARS | every fatal crash, with its vehicles and people | 305 MB (ten zip files) |
| 2 | USDA rural-urban codes, Census gazetteer | county list, 2020 population, rural-urban code | 0.6 MB + 0.1 MB |
| 3 | Census ACS 5-year 2024 | poverty, income, age, education by county | one API call |
| 4 | CMS Provider of Services | hospitals, including closed ones | 10.8 MB |
| 5 | Census boundary files and gazetteers | maps, and the Connecticut fix | 11.1 + 11.3 + 1.0 + 1.2 MB |

## 0. Setup

```bash
mkdir us-road-safety && cd us-road-safety
uv init --python 3.12
uv add pandas requests python-dotenv geopandas pyogrio shapely
# Fetch scripts write to raw/<source>/<today>/. Build scripts read the newest folder. To pin a date, set RAW_DATE=YYYY-MM-DD.
```

**Census API key.** Request a free key at <https://api.census.gov/data/key_signup.html> (a name and an email address, then click the activation link in the email). Keep it out of version control, and load it into your shell when you run the ACS script:

```bash
printf 'CENSUS_API_KEY=your-key-here\n' > .env
printf '.env\nraw/\n' >> .gitignore
set -a; . ./.env; set +a
```

**Raw data rule.** One folder per source and date, `raw/<source>/<date>/`, and never edit a file in it. Everything cleaned goes somewhere else. Treat every downloaded archive as untrusted data and unzip each one into its own directory.

**User-Agent.** Some federal servers refuse anonymous clients. A short descriptive one (a project name and version, for example `road-safety-notes/0.1`) worked for every source here.

## 1. Fatal crashes: NHTSA FARS

FARS (the Fatality Analysis Reporting System) lists every fatal crash in the United States, with its vehicles and people. It is the numerator of every rate in the post. There is one zip file per year.

```text
https://static.nhtsa.gov/nhtsa/downloads/FARS/{year}/National/FARS{year}NationalCSV.zip
```

The directory page `…/FARS/` returns a 404. Request the file URLs directly. This is the script I used (`scripts/fetch_fars.py`). It downloads ten years, 2015 to 2024, unpacks each into its own folder and keeps the three tables.

```python
import pathlib, requests, zipfile
import rawpaths   # scripts/rawpaths.py: raw/<source>/<date> folders
base = "https://static.nhtsa.gov/nhtsa/downloads/FARS/{y}/National/FARS{y}NationalCSV.zip"
root = rawpaths.fetch_dir("fars")
for y in range(2015, 2025):
    d = root / str(y); d.mkdir(parents=True, exist_ok=True)
    z = d / f"FARS{y}NationalCSV.zip"
    if not z.exists():
        with requests.get(base.format(y=y), headers={"User-Agent": "us-county-research/0.1"}, stream=True, timeout=300) as r:
            r.raise_for_status()
            with open(z, "wb") as f:
                for c in r.iter_content(1 << 20): f.write(c)
    with zipfile.ZipFile(z) as zf:
        for n in zf.namelist():
            if n.lower().split("/")[-1] in ("accident.csv", "vehicle.csv", "person.csv") and ".." not in n:
                (d / n.lower().split("/")[-1]).write_bytes(zf.read(n))
    print(y, sorted(p.name for p in d.glob("*.csv")), flush=True)
```

```bash
uv run python scripts/fetch_fars.py
```

The script writes to `raw/fars/<today>/`. Set `RAW_DATE=YYYY-MM-DD` to use another folder name; the build scripts read the newest folder, or `RAW_DATE` if it is set.

**Expect:**

| Year | Crashes (`accident.csv`) | Vehicle rows | Person rows | Deaths |
|---|---|---|---|---|
| 2015 | 32,538 | 49,478 | 81,620 | 35,484 |
| 2024 | 36,297 | 56,011 | 88,326 | 39,254 |

The deaths for 2015 to 2024 add up to 389,190. The post uses 389,141. The difference of 49 deaths is in crashes whose county code is unknown or cannot be mapped, for example parts of Alaska's former Valdez-Cordova area.

**Things that go wrong:**
- **Encoding.** Read the CSV files as Latin-1.
- **The word "None".** Several columns contain the literal category `None` (for example work zone). Pandas turns it into a missing value unless you pass `keep_default_na=False, na_values=[""]`.
- **Case numbers restart every year.** `ST_CASE` is unique only within a year. A crash key that works is `year × 1,000,000 + ST_CASE`.
- **County FIPS** is `STATE` (two digits) plus `COUNTY` (three digits).
- **Codes that are not values.** Times use 88, 98 and 99, latitude and longitude use 77.7777, 88.8888 and 99.9999, and the blood-alcohol column (`ALC_RES`) uses 995 to 999 for "not reported", "test not given" and "unknown". Real readings stop at 940. Treat the codes as missing.
- **Labels change over the years.** The same idea is spelled differently, for example three spellings of "None Used" for restraint use, and two names for some road types. Look at the distinct values before you filter on a label.
- **Fatal crashes only.** FARS tells you who died, not how many people survived.

## 2. Counties, population and rural-urban code

Two small files give the county list and what goes with it.

```bash
mkdir -p raw/rucc/$D raw/gazetteer/$D
UA="road-safety-notes/0.1"

# USDA Economic Research Service: Rural-Urban Continuum Codes 2023
curl -sSL -A "$UA" -o raw/rucc/$D/rucc2023.csv \
  https://www.ers.usda.gov/sites/default/files/_laserfiche/DataFiles/53251/Ruralurbancontinuumcodes2023.csv

# Census Gazetteer 2024: county names, land area, centroids
curl -sSL -A "$UA" -o raw/gazetteer/$D/gaz.zip \
  https://www2.census.gov/geo/docs/maps-data/data/gazetteer/2024_Gazetteer/2024_Gaz_counties_national.zip
unzip -q -o raw/gazetteer/$D/gaz.zip -d raw/gazetteer/$D
```

**What is in them.**
- **RUCC file.** A long table with the columns `FIPS`, `State`, `County_Name`, `Attribute` and `Value`. For each county there are three attributes: `Population_2020`, `RUCC_2023` (1 to 9, where 1 to 3 are metro) and `Description`. Pivot it to one row per county. This file is where the post's 2020 populations come from.
- **Gazetteer file.** A tab-separated text file with the county name, land and water area and the internal point latitude and longitude. Column names have trailing spaces, so strip them.

**Expect:** 3,235 counties in the RUCC file and 3,222 in the gazetteer. Both include Puerto Rico (and the RUCC file other areas). Keep the 50 states plus DC, which gives the **3,144** counties used in the post.

**Things that go wrong:**
- **Host name.** `ers.usda.gov` without `www` stopped resolving while I was working on this. Use `www.ers.usda.gov`. The file is byte-identical.
- **Encoding.** The RUCC file is Latin-1 (it contains names such as Doña Ana).
- **Census region and division** are not in either file. I typed a 51-row table (`ref/state_regions.csv`) by hand.
- **Connecticut** appears as nine planning regions (09110 to 09190), the 2022 geography. See step 5.

## 3. Controls: American Community Survey 5-year, 2024 release

The post controls for poverty, income, age and education. The ACS 2024 5-year release covers 2020 to 2024. One API call returns every county, so you do not need to download a file. This script fetches just that release (it needs `CENSUS_API_KEY` in your environment). The project's own `scripts/fetch_acs.py` fetches every release from 2012 to 2024 for other work and takes about a minute per year.

```python
import json, os, pathlib, requests
KEY = os.environ["CENSUS_API_KEY"]                      # from your .env, never printed
D = pathlib.Path("raw/acs") / os.environ["D"]; D.mkdir(parents=True, exist_ok=True)
rng = lambda t, a, b: [f"{t}_{i:03d}E" for i in range(a, b + 1)]
variables = (["B19013_001E",                                              # median household income
              "B17001_001E", "B17001_002E",                               # poverty: universe, below poverty level
              "B15003_001E"] + rng("B15003", 22, 25) +                    # education: age 25+, bachelor's .. doctorate
             ["B01003_001E"] + rng("B01001", 20, 25) + rng("B01001", 44, 49))   # age: total, men and women 65+
r = requests.get("https://api.census.gov/data/2024/acs/acs5", timeout=120,
                 params={"get": "NAME," + ",".join(variables), "for": "county:*", "in": "state:*", "key": KEY})
r.raise_for_status(); rows = r.json()
(D / "acs5_2024.json").write_text(json.dumps({"cols": rows[0], "rows": rows[1:]}))
print(f"{len(rows) - 1} county rows, {len(rows[0])} columns, saved to {D}/acs5_2024.json")
```

```text
3222 county rows, 24 columns, saved to raw/acs/<date>/acs5_2024.json
```

**The four controls** are computed from those variables:

| Control | Formula |
|---|---|
| Poverty rate | `B17001_002E / B17001_001E` |
| Median household income | `B19013_001E` |
| Share aged 65 and over | (`B01001_020E` to `_025E` + `B01001_044E` to `_049E`) / `B01003_001E` |
| Share with a bachelor's degree or more | (`B15003_022E` to `_025E`) / `B15003_001E` |

**Things that go wrong:**
- The 3,222 rows include 78 Puerto Rico municipios. Dropping state code `72` leaves exactly **3,144**.
- Census codes missing values as large negative numbers such as `-666666666`. Treat anything at or below `-222222222` as missing.
- Older releases (2012 to 2021) use Connecticut's old counties. The post uses only 2024, which matches the planning regions.
- A county can have no value for one measure. One county had no median income.

## 4. Hospitals: CMS Provider of Services

The Provider of Services file lists every Medicare-certified hospital, with its certification date and, if it ended, a termination date. The file name changes every quarter, so find the newest one in the data.gov catalogue.

```python
import json, os, pathlib, requests
D = pathlib.Path("raw/cms") / os.environ["D"]; D.mkdir(parents=True, exist_ok=True)
H = {"User-Agent": "road-safety-notes/0.1"}
catalog = requests.get("https://data.cms.gov/data.json", headers=H, timeout=180).json()["dataset"]
pos = [d for d in catalog if d.get("title", "").startswith("Provider of Services File - Quality Improvement and Evaluation System")]
latest = max(pos, key=lambda d: d["temporal"][0]["endDate"])
csv_url = next(x["downloadURL"] for x in latest["distribution"] if (x.get("format") or "").upper() == "CSV")
print(len(pos), "quarterly releases; newest ends", latest["temporal"][0]["endDate"]); print("CSV:", csv_url); print("layout PDF:", latest["describedBy"]["downloadURL"])
out = D / "pos_latest.csv"; out.write_bytes(requests.get(csv_url, headers=H, timeout=300).content); print("saved", out, f"{out.stat().st_size / 1e6:.1f} MB")
```

```text
39 quarterly releases; newest ends 2026-09-30
CSV: https://data.cms.gov/sites/default/files/2026-10/e5a8afbb-a1f4-4d3b-bdb9-3968e194da0e/Hospital_and_other.DATA.Q3_2026.csv
layout PDF: https://data.cms.gov/sites/default/files/2023-07/0ca58d5d-7914-4532-b22d-41741d3e6151/P.QWB.POSQ.OTHER.LAYOUT.MAR23.pdf
saved raw/cms/<date>/pos_latest.csv 10.8 MB
```

**Columns the post uses:** `PRVDR_NUM` (the CMS certification number), `FAC_NAME`, `CITY_NAME`, `ZIP_CD`, `PRVDR_CTGRY_SBTYP_CD` (hospital type), `GNRL_CNTL_TYPE_CD` (ownership), `BED_CNT`, `CRTFCTN_DT` (certified), `TRMNTN_EXPRTN_DT` (terminated), `PGM_TRMNTN_CD` (termination code), `FIPS_STATE_CD` and `FIPS_CNTY_CD`.

**Expect:** 13,598 rows in the Q3 2026 file, every one with provider category `01` (hospital), and 6,565 of them terminated.

**Things that go wrong:**
- **A termination date is not always a closure.** Code `01` is "voluntary, merger or closure" and `07` is "provider status change". On one day (2023-05-11) 226 hospitals ended at once, which is the end of the COVID-19 emergency. The layout PDF explains every code.
- **The file keeps closed hospitals back to 1963.** That is why you do not need older snapshots.
- **Not all rows are US counties.** Canadian hospitals (state `CN`) and territories drop out when you join to the 3,144 counties.
- **Location** is a legacy county FIPS. For Connecticut that is one of the old counties (step 5).

## 5. Maps and Connecticut: Census boundary files

The maps need county polygons. The Connecticut fix needs both the old and the new boundaries, plus two small point files. Each archive goes into its own directory.

```bash
mkdir -p raw/ct_geo/$D/{new,old,zcta,place}
UA="road-safety-notes/0.1"
get() { curl -sSL -A "$UA" -o "$2/src.zip" "$1" && unzip -q -o "$2/src.zip" -d "$2"; }

# current counties (Connecticut as nine planning regions)
get https://www2.census.gov/geo/tiger/GENZ2023/shp/cb_2023_us_county_500k.zip raw/ct_geo/$D/new
# 2021 counties (Connecticut's eight old counties)
get https://www2.census.gov/geo/tiger/GENZ2021/shp/cb_2021_us_county_500k.zip raw/ct_geo/$D/old
# ZIP-code and place centroids, used to place Connecticut hospitals
get https://www2.census.gov/geo/docs/maps-data/data/gazetteer/2020_Gazetteer/2020_Gaz_zcta_national.zip  raw/ct_geo/$D/zcta
get https://www2.census.gov/geo/docs/maps-data/data/gazetteer/2020_Gazetteer/2020_Gaz_place_national.zip raw/ct_geo/$D/place
```

**Expect:** the 2023 file has 3,235 county polygons (3,144 in the 50 states plus DC, nine of them Connecticut planning regions). The 2021 file has 3,234 polygons, eight of them Connecticut counties. The sizes are 11.1 MB, 11.3 MB, 1.0 MB and 1.2 MB.

**Why Connecticut needs extra work.** In 2022 Connecticut replaced its eight counties with nine planning regions. The county list and the boundaries use the planning regions (09110 to 09190). FARS, CMS (and FEMA and NOAA, not used in this post) still use the old counties (09001 to 09015). The two cannot be joined directly. I built a crosswalk from the boundaries:

```bash
uv run python scripts/build_ct_crosswalk.py     # writes ref/ct_county_to_planning_region.csv
```

How each source uses it:
- **FARS crashes** are placed in a planning region by their GPS point. A crash without a valid point goes to the region that holds most of its old county.
- **CMS hospitals** are placed by the centroid of their ZIP code, then of their city, then by the largest overlap.
- **Everything else** (FEMA declarations, NOAA storm events, climate) is copied to each overlapping region, with a column that says so.

The helper `scripts/ct_geo.py` implements this. The overlap is by area, not by population, so treat anything but the crash and hospital placement as approximate.

**Two county renames** also need fixing before a join (`ref/fips_renames.csv`):

| Old code | New code | Name |
|---|---|---|
| 46113 | 46102 | Shannon County, SD, now Oglala Lakota County |
| 02270 | 02158 | Wade Hampton Census Area, AK, now Kusilvak |

## Check your downloads

Run this once all five steps are done. It prints the counts above, so you can see that nothing was cut short.

```python
import glob, json, os, pandas as pd, geopandas as gpd
D = os.environ["D"]
r = pd.read_csv(f"raw/rucc/{D}/rucc2023.csv", dtype=str, encoding="latin-1"); print("RUCC counties:", r.FIPS.nunique(), "| attributes:", sorted(r.Attribute.unique()))
g = pd.read_csv(glob.glob(f"raw/gazetteer/{D}/*.txt")[0], sep="\t", dtype=str); g.columns = [c.strip() for c in g.columns]; print("Gazetteer counties:", len(g), "| states and territories:", g.USPS.nunique())
a = json.load(open(f"raw/acs/{D}/acs5_2024.json")); st = pd.Series([x[-2] for x in a["rows"]]); print("ACS county rows:", len(st), "| outside Puerto Rico:", int((st != "72").sum()))
p = pd.read_csv(f"raw/cms/{D}/pos_latest.csv", dtype=str, encoding="latin-1", keep_default_na=False, na_values=[""], low_memory=False); print("CMS hospital rows:", len(p), "| provider category:", p.PRVDR_CTGRY_CD.unique().tolist(), "| terminated (code != 00):", int((p.PGM_TRMNTN_CD != "00").sum()))
n = gpd.read_file(glob.glob(f"raw/ct_geo/{D}/new/*.shp")[0]); o = gpd.read_file(glob.glob(f"raw/ct_geo/{D}/old/*.shp")[0])
print("2023 boundary features:", len(n), "| 50 states + DC:", int((n.STATEFP.astype(int) <= 56).sum()), "| Connecticut:", int((n.STATEFP == "09").sum()), "planning regions")
print("2021 boundary features:", len(o), "| Connecticut:", int((o.STATEFP == "09").sum()), "legacy counties")
```

```text
RUCC counties: 3235 | attributes: ['Description', 'Population_2020', 'RUCC_2023']
Gazetteer counties: 3222 | states and territories: 52
ACS county rows: 3222 | outside Puerto Rico: 3144
CMS hospital rows: 13598 | provider category: ['01'] | terminated (code != 00): 6565
2023 boundary features: 3235 | 50 states + DC: 3144 | Connecticut: 9 planning regions
2021 boundary features: 3234 | Connecticut: 8 legacy counties
```

## When a link breaks

- **USDA.** The host name `ers.usda.gov` stopped resolving while I worked on this, and `www.ers.usda.gov` served the same file. If the link fails, open the Rural-Urban Continuum Codes page on `www.ers.usda.gov` and copy the CSV link.
- **CMS.** The catalogue script in step 4 always finds the newest quarter, so a new file name is not a problem. If `data.json` moves, search data.cms.gov for "Provider of Services File - Quality Improvement and Evaluation System".
- **FARS.** Keep the URL pattern. If a new year is missing (NHTSA publishes with a delay), start from the last year that downloads.
- **Census boundaries.** The `GENZ2023` folder names a vintage. A newer vintage is fine as long as it keeps the planning regions.

## What comes next

The download is only the first half. The cleaning scripts turn the raw files into the tables the post uses: `scripts/build_county.py`, `build_demography.py`, `build_fars.py` and `build_hospital.py`. Then `xplain-csv-import --config config/xplain_import.yaml` loads them into Xplain.

This document does not cover the FEMA, NOAA storm, NOAA climate and BLS unemployment data in the project. The post does not use them.
