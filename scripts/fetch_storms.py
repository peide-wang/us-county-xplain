"""Fetch NOAA Storm Events details + fatalities 1996-2025 (latest compile per year) into raw/storms/<date>/."""
import rawpaths  # scripts/rawpaths.py: raw/<source>/<date> folders
import re, pathlib, requests
base = "https://www.ncei.noaa.gov/pub/data/swdi/stormevents/csvfiles/"
H = {"User-Agent": "us-county-research/0.1"}
out = rawpaths.fetch_dir("storms"); out.mkdir(parents=True, exist_ok=True)
idx = requests.get(base, headers=H, timeout=60).text
latest = {}
for kind, yr, comp in re.findall(r"StormEvents_(details|fatalities)-ftp_v1\.0_d(\d{4})_c(\d+)\.csv\.gz", idx):
    if 1996 <= int(yr) <= 2025:
        latest[(kind, yr)] = max(comp, latest.get((kind, yr), "0"))
for (kind, yr), comp in sorted(latest.items()):
    name = f"StormEvents_{kind}-ftp_v1.0_d{yr}_c{comp}.csv.gz"
    p = out / name
    if p.exists(): continue
    r = requests.get(base + name, headers=H, timeout=120); r.raise_for_status()
    p.write_bytes(r.content); print(name, len(r.content)//1024, "KB", flush=True)
