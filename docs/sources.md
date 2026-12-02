# Source reachability (probed 2026-12-01)

| Source | Probe | Status |
|---|---|---|
| Census Gazetteer counties 2024 | www2.census.gov zip | 200 |
| USDA RUCC 2023 | ers.usda.gov csv | 200 |
| OpenFEMA DisasterDeclarationsSummaries | fema.gov/api/open/v2 | 200 |
| NOAA Storm Events csvfiles | ncei.noaa.gov/pub/data/swdi/stormevents/csvfiles/ | 200 |
| NOAA nClimDiv | ncei.noaa.gov/pub/data/cirs/climdiv/ | 301 (follow redirect / find new path) |
| NHTSA FARS | static.nhtsa.gov/nhtsa/downloads/FARS/ | 404 (find current URL or use the FARS API) |
| BLS LAUS | download.bls.gov/pub/time.series/la/ | 403 (needs descriptive User-Agent with contact) |
| Census API (ACS) | api.census.gov | 302 (follow redirect, API key needed for volume) |

To resolve before building: FARS URL, BLS User-Agent, nClimDiv path.
