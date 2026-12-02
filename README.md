# US County Open-Data Universe for Xplain

Public US statistics in **one dataset with the county at the root**. Every source hangs below it as its own object, so a question about people, crashes, hospitals or weather is one query instead of a chain of joins.

- 9 datasets from 7 federal agencies (NHTSA, Census, USDA, CMS, FEMA, NOAA, BLS)
- 11 objects, about 8.1 million records, 3,144 counties (50 states and DC)
- loaded into **Xplain Data ObjectAnalytics**, where Python (`xplain` package) and the ObjectExplorer UI share one session

```
County
├── DemographyYear         Census ACS 5-year
├── DisasterDeclaration    FEMA
├── StormEvent ── StormFatality    NOAA
├── ClimateMonth           NOAA nClimDiv
├── LaborMonth             BLS LAUS
├── Crash ── Vehicle ── Person     NHTSA FARS
└── Hospital               CMS Provider of Services
```

## The first story: are rural roads deadlier?

Ten years of US fatal crashes (2015 to 2024) by county: [docs/story_xplain_community_edition.md](docs/story_xplain_community_edition.md).

- Per resident, nonmetro counties have about twice the road-death rate of metro counties (21.0 against 10.3 per 100,000 a year), and the rural rate is higher in 47 of 48 states.
- Alcohol involvement is the same (15.3% against 15.0%). Rollovers are not (12.8% against 5.8%), and EMS arrives later (median 14 against 8 minutes).
- Every figure was computed twice, in pandas and in Xplain: 209 of 209 are identical ([docs/xoe_vs_pandas.md](docs/xoe_vs_pandas.md)).

The code behind the story: [scripts/xoe_road_safety.py](scripts/xoe_road_safety.py) (analysis in Xplain), [scripts/story_road_safety.py](scripts/story_road_safety.py) (the same in pandas), [scripts/story_geo_data.py](scripts/story_geo_data.py) and [scripts/story_maps.py](scripts/story_maps.py) (maps), [scripts/story_live_session.py](scripts/story_live_session.py) (Python driving the ObjectExplorer session you watch in the browser).

## What you need

- Python 3.12 and [uv](https://docs.astral.sh/uv/)
- An Xplain Data ObjectAnalytics server on `localhost:8080` (Community Edition, free for up to 30 million records; [getting started](https://xplain-data.de/getting-started/)) to import the data and run the stories. The download and build steps need no server.
- A free [Census API key](https://api.census.gov/data/key_signup.html) and a contact address for the BLS User-Agent, both in `.env` (copy `.env.example`; `.env` is git-ignored)
- About 3.5 GB of disk for the raw downloads and 0.7 GB for the built tables

## Quick start

```bash
uv sync
cp .env.example .env          # then fill in CENSUS_API_KEY and BLS_CONTACT_EMAIL
mkdir -p data/xplain logs
```

**1. Fetch.** Scripts write to `raw/<source>/<today>/` and never edit a downloaded file. Set `RAW_DATE=YYYY-MM-DD` to use another folder name.

```bash
uv run python scripts/fetch_fars.py      # NHTSA FARS 2015-2024, 305 MB
uv run python scripts/fetch_acs.py       # Census ACS (needs the API key)
uv run python scripts/fetch_fema.py      # OpenFEMA declarations
uv run python scripts/fetch_storms.py    # NOAA storm events
uv run python scripts/fetch_laus.py      # BLS unemployment (needs the contact address)
```

The USDA rural-urban codes, Census gazetteer and boundary files, the CMS hospital file, NOAA nClimDiv and the NWS zone table are downloaded by hand for now. [docs/getting_the_data.md](docs/getting_the_data.md) lists the exact URLs for the road story, and [docs/us_public_data_catalog.md](docs/us_public_data_catalog.md) covers every source.

**2. Build** one clean CSV per object in `data/xplain/`, keyed by county FIPS code. Run `build_county.py` first (the root), then the others in any order.

```bash
uv run python scripts/build_county.py
uv run python scripts/build_ct_crosswalk.py && uv run python scripts/build_fars.py && uv run python scripts/build_hospital.py
uv run python scripts/build_demography.py && uv run python scripts/build_declaration.py
uv run python scripts/build_storms.py && uv run python scripts/build_climate.py && uv run python scripts/build_labor.py
```

Build scripts read the newest folder under `raw/<source>/` (see `scripts/rawpaths.py`). Connecticut needs the crosswalk because its eight counties became nine planning regions in 2022; `build_ct_crosswalk.py` and `build_hospital.py` also read the manually downloaded Census boundary and gazetteer files.

**3. Import** into the server. `--dry-run` prints the plan without writing.

```bash
XPLAIN_SESSION_ID=<your session> uv run xplain-csv-import --config config/xplain_import.yaml --dry-run
XPLAIN_SESSION_ID=<your session> uv run xplain-csv-import --config config/xplain_import.yaml
```

The session ID is shown in ObjectExplorer (developer mode: menu, All settings, Session). Keep it in an environment variable, never in a file.

**4. One startup per story.** [config/startups/road_safety.xstartup](config/startups/road_safety.xstartup) keeps six of the eleven objects and builds the 15 derived dimensions of the road story. To rebuild it for your server:

```bash
XPLAIN_STARTUP_DIR=<xplain data folder>/config/startup uv run python scripts/build_road_safety_startup.py
```

**5. Run the story.** The scripts that open their own session (`xoe_road_safety.py`, `story_geo_data.py`) use a profile named `local` in `~/.xplainpyrc` for your server's URL and login, see the [xplain package docs](https://docs.xplain-data.de/). `xoe_road_safety.py` recomputes every number into `docs/story_road_safety_xoe.json`. To watch the story in ObjectExplorer instead, attach to your browser session: `XPLAIN_SESSION_ID=<your session> uv run python scripts/story_live_session.py startup`, then `rates`, `select`, `clear` and `help` (see the script's header).

## Layout

| Folder | What is in it |
|---|---|
| `scripts/` | `fetch_*`, `build_*`, `verify_*` (pipeline), `story_*` and `xoe_road_safety.py` (stories) |
| `config/` | the import definition and the startup files |
| `ref/` | the Connecticut county-to-planning-region crosswalk (built by `build_ct_crosswalk.py`) |
| `docs/` | the story, the data guide and catalog, dataset notes, build notes |
| `raw/`, `data/`, `logs/` | created by the scripts, git-ignored |

## Status and limits

- Built and checked against a local Xplain Data development server. The startup file has not yet been tested on a fresh Community Edition install.
- The downloads for USDA, Census files, CMS and NOAA climate are not scripted yet.
- Rates are per resident, not per mile driven, and FARS covers only fatal crashes. County comparisons show associations, not causes.

## Data and licence

All data comes from public sources and keeps its own terms, listed in [docs/us_public_data_catalog.md](docs/us_public_data_catalog.md). The data itself is not in this repository; the scripts download it.

Code (`scripts/`, `config/`): [MIT](LICENSE). Story text, screenshots and maps: [CC BY 4.0](LICENSE-docs.md). The data is not covered by either.
