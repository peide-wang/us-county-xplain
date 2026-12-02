# MVP build notes (2026-12-01)

## Built (data/xplain/, all INT/categorical/ISO-date, FIPS-keyed)
| Object | File | Rows | Notes |
|---|---|---|---|
| County (root) | county.csv | 3,144 | Gazetteer 2024 + RUCC 2023. 50 states + DC. CT = 9 planning regions (2022 geography) |
| DisasterDeclaration | declaration.csv | 65,411 | OpenFEMA, 1953-2026. Dropped (logs/declaration_dropped.csv): 1,617 statewide/tribal, 2,782 FIPS not in root (PR/territories 2,400+, CT old counties 244, legacy AK/VA/SD codes), 810 duplicates |
| StormEvent | storm_event.csv | 1,781,869 | NOAA 1996-2025. Zone events are repeated for every county of the NWS zone: divide sums by `zone_county_count`. `geo_type` = county / zone / zone_name_match |
| StormFatality | storm_fatality.csv | 23,396 | Child of StormEvent, key [fips, event_id, fatality_id]. 89.8% of NOAA fatality events kept (21,463 of 23,890). Lost: marine, territories, multi-county metro zones with retired codes |
| ClimateMonth | climate_month.csv | 2,886,166 | nClimDiv 1950-2026-10, 3,133 counties. No data: CT planning regions, DC, Lexington city VA. Units: degF x10, inches x100, PDSI x100 |

## Known geography limits (decide before story work)
- Connecticut: FEMA, NOAA and older data use the 8 old counties; the root uses 9 planning regions, so CT is absent from event/climate joins. Needs a crosswalk or a root on 2020 geography.
- Puerto Rico / territories excluded (2,112 FEMA rows are PR; relevant for hurricane stories).
- Retired NWS zones: current zone table (bp16ap26) applied to 1996-2025; 100,649 zone events unresolved.

## Not built yet
- ACS DemographyYear: needs a Census API key.
- BLS LAUS LaborMonth: bls.gov returns 403 without a User-Agent that has a contact email.
- FARS Crash > Vehicle > Person: file URL works (static.nhtsa.gov/nhtsa/downloads/FARS/<year>/National/FARS<year>NationalCSV.zip).
- CMS Hospital (closure dates).

## Import
`uv run xplain-csv-import --config config/xplain_import.yaml --dry-run` passes (5 objects, keys OK).
The real import is blocked on an XOE session id (--session-id / XPLAIN_SESSION_ID); not run.

## Import status (updated)
- Imported into local XOE (localhost:8080) with `xplain-csv-import`. Row counts in XOE match the CSVs for all 5 objects (3,144 / 65,411 / 1,781,869 / 23,396 / 2,886,166).
- First attempt failed on ClimateMonth: a date primary key before 1970 is a negative epoch ("Negative Key"). Fixed with an INT key `year_month` (e.g. 195001).
- Smoke test `scripts/verify_xoe.py` (needs XPLAIN_SESSION_ID): declarations by metro/nonmetro = 26,993 / 38,418 (sum 65,411).
- Relative-time test (unemployment +-24 months around a declaration) NOT run: LAUS is not built.

## Update: LAUS + ACS built and imported (7 objects in XOE)
| Object | File | Rows | Notes |
|---|---|---|---|
| LaborMonth | labor_month.csv | 1,380,885 | BLS LAUS 1990-01..2026-10, 3,143 counties (Kalawao HI missing). Rates x10. CT is on planning regions throughout. Dropped: Alaska legacy areas, Puerto Rico (141,288 rows). Checked: employed+unemployed = labor force and rate = unemployed/labor force on every row. Max rate 59% = San Juan Co. CO, 1992 (351 workers), real |
| DemographyYear | demography_year.csv | 40,760 | ACS 5-year, release years 2012-2024, 25 derived measures. Releases overlap (compare non-overlapping ones). 2012-2016 have no broadband (table not published), 2012-2014 uninsured blanked (S2701_C04 means something else in those vintages: values ~85%). CT only matches the root from 2022 on (older releases use old counties) |
XOE row counts match all 7 CSVs. Both new objects use INT primary keys (year_month, release_year).

## Temporal test: NOT verified inside XOE
- `scripts/verify_temporal.py` builds a relative-time dimension (months from the nearest hurricane DR declaration, base=County) successfully.
- Reading it fails with 500 "Relative time dimensions are of type LONG. No conversion to short possible", for group-by, bucketed attribute and even AVG. The skill's fix is a `bins` option at creation time, which xplain client 0.0.45 (latest on PyPI) does not expose. Needs a client/server version with bins, or the `run-longitudinal-analysis` config route.
- `scripts/check_hurricane_curve.py` is a pandas cross-check only: 1,221 counties, unemployment vs each county's own -24..-13 month baseline falls (about -0.7 pp at month 0, -1.0 pp at +12). Do NOT read this as an effect: no control group, the set of counties changes with relative month (n 2,582 at -24 vs 4,717 at 0), and it mixes calendar eras (national unemployment fell through 2010-2019).

## Secrets
Keys live in `.env` (gitignored, mode 600). The XOE session id is passed per command through the environment and was redacted from logs/import*.log.

## Update: FARS crashes built and imported (10 objects in XOE)
| Object | File | Rows | Notes |
|---|---|---|---|
| Crash | crash.csv | 355,616 | NHTSA FARS 2015-2024, key [fips, crash_id], crash_id = year*1e6 + ST_CASE. Includes EMS notified/arrival/hospital minutes after the crash (wrapped over midnight, gaps > 12 h blanked; available for only 39% / 44% / 24% of crashes) |
| Vehicle | vehicle.csv | 626,576 | Key [fips, crash_id, veh_no]. 79,988 are placeholder rows (`vehicle_record = placeholder`) so that pedestrians/cyclists/unlisted vehicles have a parent |
| Person | person.csv | 875,625 | Key [fips, crash_id, veh_no, per_no]. `fatal` yes/no, BAC x1000, hours to death |
- Kept 99.1-99.3% of fatalities in every year (raw vs kept in `scripts/build_fars.py` output). Lost: Connecticut (FARS still uses the 8 old counties in 2024), unknown county codes (999), Valdez-Cordova AK. Fixed 1:1 renames via `ref/fips_renames.csv` (Shannon -> Oglala Lakota, Wade Hampton -> Kusilvak); not yet applied to the FEMA and Storm Events builds.
- Within FARS, crash-level fatalities equal person-level fatal injuries in every year. Raw totals for 2016-2021 equal NHTSA's published figures (from memory, not re-checked).
- Pitfalls hit: pandas turned the literal category "None" into null (fixed with keep_default_na=False); XOE rejects a dimension whose display name equals one of its own states (a "Rollover" value): renamed to "Rollover Status". Check any new column with the clash test before importing.
- Smoke test `scripts/verify_fars.py`: traffic deaths per 100k per year, metro 10.2 vs nonmetro 21.0 (2015-2024 deaths / 2020 population; CT deaths missing, CT population included, so both slightly low). Average EMS arrival after crash: rural 21.4 min vs urban 12.4 min, among crashes with a recorded arrival time (selection caveat).

## Update: CMS hospitals built and imported (11 objects in XOE = MVP complete)
| Object | File | Rows | Notes |
|---|---|---|---|
| Hospital | hospital.csv | 13,095 | CMS Provider of Services (hospitals), 2026 Q3 snapshot, which still holds terminated hospitals back to 1963. 6,625 active, 6,470 terminated. Key hospital_id (surrogate INT; CCN kept as a column). Dropped 503: Canadian (263), Puerto Rico (123), Connecticut old counties (73), legacy AK, no-county FL (logs/hospital_dropped.csv) |
- A termination date is NOT a closure. CMS code 01 = "voluntary - merger, closure" (cannot separate the two), 07 = "other - provider status change". Use `termination_class`: Closure or merger (4,385) / Status change (1,859) / Mass termination day (226) / Active.
- 226 hospitals terminated on 2023-05-11 (median 1 bed), the day the COVID-19 public health emergency ended: temporary sites, not closures. Flagged data-driven (any day with >= 50 terminations). Without this flag 2023 looks like a 4x closure spike.
- Closure-or-merger terminations per year 2010-2025: 51-105, no spike.
- XOE query (termination class x metro/nonmetro) equals the pandas pivot cell for cell. 2,448 of 3,144 counties have at least one active hospital in the file (includes psychiatric/rehab/long-term/critical access).
- To isolate real rural closures later: cross-check against the UNC Sheps Center rural hospital closure list, filter subtype (e.g. Short Term, Critical Access) and exclude status changes.
- `scripts/check_names.py` runs the display-name/state clash test before an import.

## Open items after the MVP
1. Connecticut crosswalk (FEMA, Storm Events, FARS, hospitals, older ACS all use the 8 old counties; the root has 9 planning regions). Apply `ref/fips_renames.csv` to FEMA and Storm builds.
2. Relative-time curves inside XOE need a client with bins (xplain 0.0.45 lacks it).
3. Phase 2 sources (bridges, QCEW, CDC PLACES, IRS migration, EPA, schools, broadband).

## Update: Connecticut fixed (root unchanged: 9 planning regions)
CT data from FEMA, NOAA, FARS, CMS and nClimDiv uses the 8 legacy counties; the root uses the 2022+ planning regions. Method per source (all rows carry `geo_basis`; crosswalk `ref/ct_county_to_planning_region.csv`, built by `scripts/build_ct_crosswalk.py` from Census 2021 county and 2023 planning-region boundaries by area overlap; slivers under 5% of a county dropped; helper `scripts/ct_geo.py`):
| Source | Method | CT result |
|---|---|---|
| FARS crashes | GPS point in planning region polygon; largest-overlap region only without a valid point | 2,798 crashes (2,796 by point, 2 fallback). Fatalities kept now 99.97-100% per year (was 99.2%) |
| Hospitals | ZIP centroid (2020 ZCTA gazetteer), else city centroid (Census place gazetteer), else largest-overlap region | 73 hospitals (61 ZIP, 11 city, 1 fallback) |
| Storm Events | each legacy-county event replicated to every overlapping region (`geo_basis = ct_legacy_county_overlap`); `zone_county_count` now = counties an event is attributed to | 14,738 rows, 6,534 unique events |
| FEMA | same replication | 307 rows in all 9 regions |
| Climate (nClimDiv) | area-weighted mean of overlapping legacy-county values (`ct_area_weighted_legacy_counties`) | 8,298 rows |
| LAUS | already on planning regions | unchanged |
| ACS | 2022-2024 releases are on planning regions; 2012-2021 are legacy counties and NOT allocated (medians cannot be split) | CT has 27 rows (9 regions x 3 releases) |
- Replication means a statewide event counts once per overlapping region. Divide sums by `zone_county_count` (storms) or filter `geo_basis = county` to avoid double counting; for declarations count distinct disaster numbers. Verified: storm deaths / zone_county_count sum to the unique-event total (17,241).
- Area overlap is not population overlap: FEMA/storm/climate assignments for CT are approximations at the planning-region level. Crashes and hospitals are placed by location and are the reliable ones.
- Also applied now: `ref/fips_renames.csv` (Shannon -> Oglala Lakota, Wade Hampton -> Kusilvak) to FEMA and Storm Events.
- Final XOE counts (all match the CSVs): County 3,144; DisasterDeclaration 65,743; StormEvent 1,796,607; StormFatality 23,522; ClimateMonth 2,894,464; LaborMonth 1,380,885; DemographyYear 40,760; Crash 358,414; Vehicle 631,444; Person 882,214; Hospital 13,168. `scripts/verify_ct.py` re-runs this check.
- Still not placed: Valdez-Cordova AK (02261, split in 2019), unknown county codes (xx999), Puerto Rico/territories.

## Update: road-safety story computed in XOE
`scripts/xoe_road_safety.py` recomputes the whole "Rural road deaths" story inside XOE with the xplain package; 209 of 209 figures equal the pandas reference (`docs/xoe_vs_pandas.md`). Traps found are in `docs/dataset_notes_us_county.md` (time-zone shift of New Year dates, coarse INT bins, FARS label drift, sibling-object lifts). The published page's datasets now come from XOE and carry that script as their source.

## Update: road_safety startup (2026-12-02)
- `scripts/build_road_safety_startup.py` writes `road_safety.xstartup` to the server's startup folder (set `XPLAIN_STARTUP_DIR`; no default) and a copy to `config/startups/`. An existing server file is backed up first; `county_import.xstartup` is only read.
- Format learned from the XOE source (`StartupConfiguration`, `XplainSession.runStartupScriptAndSetClientInfos`): a startup is a JSON tree of objects (`tableFileName`, `objectName`, `sessionAttributes`, `children`) plus optional top-level `script` (web-API calls run after loading) and `clientInfos`. Only the top-level script runs. A failing script call stops the startup.
- Contents: County › {DemographyYear, Crash › Vehicle › Person, Hospital}, same xtables as `county_import`; script with the 15 calls of `build_dimensions` (recorded from a live session, so every call was accepted by the server).
- Test: fresh session `xplain.connect("local", startup="road_safety")` shows the six objects; `analyse()` from `xoe_road_safety.py`, run without building dimensions, gives 209 of 209 figures identical to `docs/story_road_safety_xoe.json`.
- Tested in the ObjectExplorer interface (2026-12-02): `scripts/story_live_session.py startup` loads road_safety into the logged-in UI session; after a reload the tree shows the six objects with the lifted dimensions, and the story windows give the same totals (389,141 deaths; 169,621 rural). Not tested: picking the startup from a menu in the interface; Community Edition.
