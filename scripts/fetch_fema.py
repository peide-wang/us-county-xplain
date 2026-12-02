"""Fetch OpenFEMA DisasterDeclarationsSummaries (v2) into raw/fema/<date>/."""
import rawpaths  # scripts/rawpaths.py: raw/<source>/<date> folders
import json, pathlib, requests
out = rawpaths.fetch_dir("fema"); out.mkdir(parents=True, exist_ok=True)
url = "https://www.fema.gov/api/open/v2/DisasterDeclarationsSummaries"
rows, skip = [], 0
while True:
    r = requests.get(url, params={"$top": 1000, "$skip": skip, "$orderby": "id"},
                     headers={"User-Agent": "us-county-research/0.1"}, timeout=60)
    r.raise_for_status()
    batch = r.json()["DisasterDeclarationsSummaries"]
    if not batch: break
    rows += batch; skip += 1000
    print(skip, end=" ", flush=True)
(out / "declarations.json").write_text(json.dumps(rows))
print("\n", len(rows), "rows")
