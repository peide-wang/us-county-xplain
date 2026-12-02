"""Fetch ACS 5-year county estimates 2012-2024 into raw/acs/<date>/acs5_<year>.json  (key from .env; never printed).
Variables missing in a given vintage are skipped individually. Subject table S2701 is fetched from /acs5/subject."""
import rawpaths  # scripts/rawpaths.py: raw/<source>/<date> folders
import json, os, pathlib, requests
from dotenv import load_dotenv
load_dotenv(".env"); K = os.environ["CENSUS_API_KEY"]
out = rawpaths.fetch_dir("acs"); out.mkdir(parents=True, exist_ok=True)
rng = lambda t, a, b: [f"{t}_{i:03d}E" for i in range(a, b + 1)]
DET = (["B01003_001E","B01002_001E","B19013_001E","B19013_001M","B19301_001E","B17001_001E","B17001_002E","B15003_001E"]
       + rng("B15003", 2, 16) + rng("B15003", 22, 25)
       + ["B25077_001E","B25064_001E","B25002_001E","B25002_003E","B25003_001E","B25003_003E",
          "B08301_001E","B08301_003E","B08301_010E","B08301_021E","B03002_003E","B03002_004E","B03002_006E","B03002_012E",
          "B28002_001E","B28002_004E","B19083_001E"]
       + rng("B01001", 3, 6) + rng("B01001", 20, 25) + rng("B01001", 27, 30) + rng("B01001", 44, 49))
SUB = ["S2701_C01_001E", "S2701_C04_001E"]

def call(year, kind, vs):
    url = f"https://api.census.gov/data/{year}/acs/acs5" + ("/subject" if kind == "subject" else "")
    try:
        r = requests.get(url, params={"get": "NAME," + ",".join(vs), "for": "county:*", "in": "state:*", "key": K}, timeout=120)
    except requests.RequestException as e:
        return None, type(e).__name__
    return (r.json() if r.status_code == 200 else None), r.status_code

def fetch(year, kind, vs):
    data, st = call(year, kind, vs)
    if data: return {"cols": data[0], "rows": data[1:]}, []
    # fall back per variable (some are absent in early vintages)
    got, missing = {}, []
    for v in vs:
        d, _ = call(year, kind, [v])
        if d: got[v] = {(r[-2] + r[-1]): r[1] for r in d[1:]}
        else: missing.append(v)
    keys = sorted(set().union(*[set(g) for g in got.values()])) if got else []
    cols = ["NAME"] + list(got) + ["state", "county"]
    rows = [["", *[got[v].get(k) for v in got], k[:2], k[2:]] for k in keys]
    return {"cols": cols, "rows": rows}, missing

for y in range(2012, 2025):
    res = {}
    for kind, vs in (("detail", DET), ("subject", SUB)):
        res[kind], miss = fetch(y, kind, vs)
        if miss: print(y, kind, "unavailable:", miss)
    (out / f"acs5_{y}.json").write_text(json.dumps(res))
    print(y, "detail rows", len(res["detail"]["rows"]), "| subject rows", len(res["subject"]["rows"]), flush=True)
