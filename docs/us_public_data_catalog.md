# US public data for Xplain: sources, usage and stories

Written 2026-12-02. This is the reference list for the US County project. It covers:
- every source we use or might use, and how to get it;
- how the data may be used and how we load it into Xplain;
- the stories each source makes possible.

Step-by-step downloads for the road story are in [getting_the_data.md](getting_the_data.md).

**Status labels**
- **In XOE**: downloaded, built, imported and checked.
- **Checked**: we opened the current download and looked at its contents.
- **Not checked**: known source, not yet opened in this project. Confirm the link, years and terms before building.

---

## 1. Access at a glance

| What you need | For | How |
|---|---|---|
| Nothing | Most sources (FARS, CRSS, FEMA, NOAA, USDA, CMS, Census files, NCES) | Plain download |
| Census API key | ACS through the API | Free at <https://api.census.gov/data/key_signup.html>. Keep it in `.env`. |
| A contact address in the User-Agent | BLS (`download.bls.gov`) | Without it the server answers 403 |
| Accepting terms of use | SEDA, possibly Opportunity Atlas and County Health Rankings | A click on the download page; read the terms first |
| A web form | CDC WONDER | No bulk download; queries are run in the form or its XML API |

None of the sources need payment. US federal data is generally in the public domain. Some university and foundation datasets (SEDA, Opportunity Atlas, County Health Rankings) have their own terms, usually attribution. See section 4.

---

## 2. Sources already in XOE

The tree: County › {DisasterDeclaration, StormEvent › StormFatality, ClimateMonth, LaborMonth, DemographyYear, Crash › Vehicle › Person, Hospital}. About 8.09 million records.

| Object | Source and publisher | Years | Rows | Link | Access |
|---|---|---|---|---|---|
| County | Census Gazetteer 2024 (names, land area, centroids) + USDA ERS Rural-Urban Continuum Codes 2023 (rural-urban code, 2020 population) | 2020 to 2024 | 3,144 | www2.census.gov/geo/docs/maps-data/data/gazetteer/ · www.ers.usda.gov (RUCC 2023 CSV) | Download. Use `www.ers.usda.gov`; the bare host stopped resolving. |
| DisasterDeclaration | FEMA, OpenFEMA Disaster Declarations Summaries v2 | 1953 to 2026 | 65,743 | https://www.fema.gov/api/open/v2/DisasterDeclarationsSummaries | Open API, paged |
| StormEvent, StormFatality | NOAA NCEI Storm Events Database (details and fatalities files) + NWS zone-county correlation file | 1996 to 2025 | 1,796,607 and 23,522 | https://www.ncei.noaa.gov/pub/data/swdi/stormevents/csvfiles/ · weather.gov zone-county file (`bp16ap26`) | Download |
| ClimateMonth | NOAA NCEI nClimDiv county files (temperature, precipitation, heating and cooling degree days, drought index) | 1950 to Oct 2026 | 2,894,464 | https://www.ncei.noaa.gov/pub/data/cirs/climdiv/ | Download; file names carry a version date |
| LaborMonth | BLS Local Area Unemployment Statistics (LAUS) | 1990 to Oct 2026 | 1,380,885 | https://download.bls.gov/pub/time.series/la/ | Download with a contact User-Agent |
| DemographyYear | Census ACS 5-year estimates: income, poverty, education level, housing, commuting, race and ethnicity, age, broadband (from 2017), health insurance | Releases 2012 to 2024 | 40,760 | https://api.census.gov/data/{year}/acs/acs5 | API key |
| Crash, Vehicle, Person | NHTSA Fatality Analysis Reporting System (FARS), every fatal crash | 2015 to 2024 | 358,414, 631,444 and 882,214 | https://static.nhtsa.gov/nhtsa/downloads/FARS/{year}/National/FARS{year}NationalCSV.zip | Download |
| Hospital | CMS Provider of Services file, hospitals and other providers | 2026 Q3 snapshot | 13,168 | https://data.cms.gov/data.json (find the current file in the catalogue) | Download; the file name changes every quarter |
| (maps, Connecticut) | Census cartographic boundary files 2021 and 2023, ZIP and place gazetteers 2020 | | | www2.census.gov/geo/tiger/GENZ2023/shp/ | Download |

**What we learned about each source** (details in [dataset_notes_us_county.md](dataset_notes_us_county.md)):
- **Connecticut.** Since 2022 it has 9 planning regions instead of 8 counties. FEMA, NOAA, FARS and CMS still use the old counties. Crashes are placed by GPS point and hospitals by ZIP and place centroid. Events are copied to each overlapping region with a `geo_basis` flag. Climate values are area-weighted.
- **FEMA.** A declaration can list a county more than once. A few retired county codes need renaming (46113 → 46102, 02270 → 02158).
- **NOAA Storm Events.** Zone events are copied to every county in the zone; divide sums by `zone_county_count`. Retired zones are matched by name. About 90% of storm deaths are placed in a county.
- **nClimDiv.** It uses its own state codes and fills missing values with sentinels.
- **LAUS.** The header has padded spaces.
- **ACS.** The uninsured share for the 2013 and 2014 releases means something else and is left blank. Puerto Rico is dropped. A 5-year release describes the five years before it, so it is not a single-year snapshot.
- **FARS.**
  - The files are Latin-1 encoded.
  - The text "None" is a real category, so don't read it as missing.
  - Blood-alcohol values 995 to 999 are codes, not readings.
  - Case numbers restart every year, so the key is year × 1,000,000 + case number.
  - Pedestrians get a placeholder vehicle.
- **CMS.** A termination is not always a closure. Code 01 means "merger or closure". 226 hospitals ended on 2023-05-11, the end of the COVID-19 emergency.

---

## 3. Candidate sources by theme

All of these are **not checked** unless marked otherwise. Sizes are rough.

### Traffic and transport
| Source | What it has | Level | Why we want it |
|---|---|---|---|
| **NHTSA CRSS** (Crash Report Sampling System), 2016 to 2024. **Checked.** | A national sample of police-reported crashes of every severity, with crash, vehicle and person tables, and weights. The 2024 file: 51,658 crashes, 90,641 vehicles, 126,159 people. | Region and sampling unit, **no county** | Fatal and non-fatal crashes side by side, which is the outcome variation Causal AI needs. A separate national dataset, not under County. |
| FHWA Highway Statistics / HPMS (vehicle-miles travelled) | Miles driven | State; county coverage to check | Deaths per mile instead of per resident |
| FHWA National Bridge Inventory | Every bridge: age, condition, traffic | Bridge, with county code | Infrastructure decay, detours for ambulances |
| ACS commuting (already in XOE) | Drive alone, transit, work from home | County | Already there |

### Economy and work
| Source | What it has | Level |
|---|---|---|
| BLS QCEW | Jobs and wages by industry | County, quarterly |
| BEA regional accounts | GDP and personal income | County, yearly |
| Census SAIPE | Poverty and median income, single-year model estimates | County and school district |
| IRS SOI county-to-county migration | Households and income moving between counties | County pairs, yearly |
| Census LEHD (LODES, QWI) | Where people live and work; hiring and separations | Block and county |
| Opportunity Atlas (Opportunity Insights) | Adult outcomes of children by where they grew up | County and tract |

### Education
| Source | What it has | Level | Access |
|---|---|---|---|
| ACS education (already in XOE) | Share with a bachelor's degree, share without a high-school diploma | County | In DemographyYear |
| NCES Common Core of Data (CCD) | Every public school and district: enrollment, teachers, free or reduced-price lunch, school type, location, county code | School, yearly | Free download |
| Stanford Education Data Archive (SEDA) | Grade 3 to 8 test scores on one scale across states | District and county | Free, terms of use |
| Civil Rights Data Collection (CRDC) | Discipline, chronic absence, AP courses, counselors | School, every two years | Free download |
| EDFacts | Graduation rates, share meeting state standards | School and district; small groups suppressed | Free download |
| Census school finance survey (F-33) | Spending and revenue per pupil | District, yearly | Free download |
| IPEDS and College Scorecard | Colleges: enrollment, tuition, graduation, graduates' earnings | Institution | Free download or API |

**Traps in education data:**
- **Districts don't fit inside counties.** Many cross county lines, so place schools by their own county code.
- **Test scores can't be compared across states,** except in SEDA.
- **The free-lunch share stopped working as a poverty measure** after many schools began serving free meals to every student.

### Health and health care
| Source | What it has | Level |
|---|---|---|
| CDC WONDER mortality | Deaths by cause, age and year; counts under 10 suppressed | County |
| CDC PLACES | Model estimates of chronic disease and risk factors | County and tract |
| County Health Rankings | A yearly bundle of health measures | County |
| UNC Sheps Center rural hospital closures | A curated list of closures and conversions | Hospital |
| HRSA shortage areas and Area Health Resources File | Doctor shortages, workforce | County |
| CMS Medicare geographic variation | Spending and use per beneficiary | County |

### Environment and risk
| Source | What it has | Level |
|---|---|---|
| EPA Air Quality System (annual summaries) | Fine particles, ozone and other pollutants | Monitor, with county code |
| FEMA National Risk Index | Expected losses from 18 hazards, social vulnerability, resilience | County and tract |
| CDC/ATSDR Social Vulnerability Index | Vulnerability scores | County and tract |
| NIFC wildfire perimeters, USGS streamflow | Fire areas, floods | Point and polygon |

### Infrastructure
| Source | What it has | Level |
|---|---|---|
| FCC National Broadband Map | Available speeds by provider | Location, summarised to county |
| National Bridge Inventory | See traffic above | Bridge |

---

## 4. Usage: terms, rules and how we load the data

### Terms and attribution
- **Federal data** (Census, BLS, NOAA, NHTSA, FEMA, CMS, NCES, CDC) is generally in the public domain. Cite the source and the download date, and don't suggest an agency endorses the analysis. OpenFEMA asks for this in its terms.
- **University and foundation data** (SEDA, Opportunity Atlas, County Health Rankings) is free but has its own terms, usually attribution. Read them before publishing a derived dataset.
- **Suppressed data stays suppressed.** Never try to recover small counts that WONDER, EDFacts or CRDC have hidden.
- **FARS and storm fatality records describe real deaths.** They carry no names, but stories about one crash or one victim in a small county can identify people. Report rates and groups, not single cases, unless the event was already in the news.

### Rules for publishing numbers
- Every published number is computed twice, in Xplain and in pandas, and compared by script. The road story: 209 of 209 identical.
- Numbers in a text are generated from results, never typed.
- Rates per resident are not rates per mile, per patient or per student. Say which.
- County comparisons show associations. A Causal AI model proposes drivers; it does not prove them.
- Small counties give noisy rates. Grey them out on maps or pool years.

### Loading into Xplain
- **Shape.** One CSV per object, with the county code (`fips`) as the first key column. Children carry their parent's keys too (Person has `fips`, `crash_id`, `veh_no`, `per_no`). The import is described in `config/xplain_import.yaml` and run with `xplain-csv-import`.
- **Types.** Dimensions are INT, LONG or categorical. Scale decimals (`unemp_rate_x10`). Use integer keys, never dates (dates before 1970 fail the import).
- **Names.** A dimension's display name must not equal one of its own values. Run `scripts/check_names.py` before every import.
- **New source checklist:**
  1. A fetch script that saves the raw file under `raw/<source>/<date>/`.
  2. A build script with a Connecticut decision and a coverage log in `logs/`.
  3. A check against published totals.
  4. `check_names.py`, then the import, then row counts in XOE.
- **One dataset, one startup per story.** All sources go into one consolidated import. Each story gets its own startup (or setup script) that opens with only the objects and prepared dimensions it needs.
- **Size.** The Community Edition allows 30 million records. Today's tree has about 8.1 million. Schools (about 100,000 a year) or bridges (about 620,000) fit. Monthly series of every school would not, so pick the yearly level.

---

## 5. Stories

**Shows off** says which Xplain feature a story demonstrates. That matters for getting people to try Xplain.

### Done
| Story | Finding | Data | Shows off |
|---|---|---|---|
| **Are rural roads deadlier?** ([post](story_xplain_community_edition.md)) | Nonmetro counties hold 13.8% of residents and 24.8% of road deaths. The death rate is 10.3 per 100,000 in metro counties against 21.0 in nonmetro counties, higher in 47 of 48 states. | FARS, County, ACS, Hospital | Object tree, lifting, Python driving a live session |

### Ready with the data in XOE
| Story | Question or hook | Data | Shows off |
|---|---|---|---|
| **Two joins too many** | Joining crash, vehicle and person tables counts the same crash several times. How far off do you get? | FARS | Why an object tree beats joins |
| **Who closes a hospital?** | Which hospitals end: small, private, rural, in poor counties? | Hospital, County, ACS | Causal AI. Closures and mergers are mixed; check against the Sheps list. |
| **Heat is the quiet killer** | Heat caused 29% of storm deaths since 1996, almost three times as many as tornadoes. Who dies, where? | StormEvent, StormFatality, ClimateMonth | Counts at the grandchild level |
| **Every county got warmer** | The average county is 1.7 °F warmer in 1996 to 2025 than in 1951 to 1980. None of the 3,137 counties with data got cooler. | ClimateMonth | Calendar time, maps |
| **The disaster capital** | Owsley and Clay County, Kentucky, had 29 major disaster declarations each since 2000. What follows what? | DisasterDeclaration | Sequence analysis |
| **The pandemic job shock** | Maui's unemployment rate rose 32 points from January 2020 to its peak. Which counties recovered fastest? | LaborMonth, County | Calendar time |
| **Did education cushion the shock?** | Did counties with more college graduates lose fewer jobs in 2020? | LaborMonth, ACS education | Lifting, comparison |
| **Broadband and working from home** | Do counties with better broadband (in ACS since 2017) have more people working from home, rural and urban? | ACS | Two attributes, one tree |
| **When the storm hits the paycheck** | Months after a disaster, which counties lose jobs? | DisasterDeclaration, LaborMonth | Relative time and Causal AI. **Blocked** until relative time can be grouped. |
| **Drought and farm counties** | Do long droughts show up in rural unemployment? | ClimateMonth (drought index), LaborMonth | Two time series |
| **Night, rain, rural road** | When and where is the night deadliest? Not computed yet. | FARS | Breakdowns over several attributes |
| **Your county, honestly** | How does my county compare with counties like it? | Everything | Selections that carry through the tree |
| **Beat the odds** (challenge) | Which rural counties have low road death rates, and what do they share? | FARS, County, ACS, Hospital | Exploration, then Causal AI |
| **Python and Xplain side by side** | Your notebook opens windows in the live session. | Any | Developer workflow |

### Need new data
| Story | Question | New data | Shows off |
|---|---|---|---|
| **What makes a crash deadly?** | Out of about 6 million police-reported crashes a year, which ones kill? | CRSS (checked) | Causal AI with real outcome variation |
| **Deadly per mile** | Are rural roads still deadlier per mile driven? | FHWA vehicle-miles | Fixes the road story's main caveat |
| **COVID learning loss** | Did rural or urban districts fall further behind, and did the 2020 job shock matter? | SEDA, CCD | Lifting school data onto County |
| **The last school in the county** | Where did schools close, and who now travels furthest? | CCD (several years) | Object tree with a new branch |
| **Bridges at risk** | Where are the oldest bridges in poor condition, and do crashes cluster there? | National Bridge Inventory | Infrastructure accountability |
| **After the hospital closes** | Do deaths and ambulance times change after a closure? | WONDER, Sheps list | Relative time around an event |
| **Who leaves after a disaster** | Do people move away after repeated disasters? | IRS migration | Two events in sequence |
| **Air, heat and health** | Do counties with worse air or more hot days have more asthma or heart disease? | EPA AQS, PLACES | Many factors at once |
| **Where opportunity lives** | Do children from counties with good schools and hospitals earn more as adults? | Opportunity Atlas, SEDA | Causal AI across themes |

### Ways to tell them
- One forum post per story, each ending with a question readers can answer in Xplain, and the expected number.
- A starter kit (data, import file, five guided questions with answers) so a reader reproduces one number in their first hour.
- A short video of Python changing the live session.
- Entry points by reader: journalists (your county, maps, caveats), researchers (controls, causal models), data scientists (joins against the tree, Python).
