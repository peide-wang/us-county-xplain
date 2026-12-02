"""Fetch BLS LAUS county bulk files into raw/laus/<date>/. Needs BLS_CONTACT_EMAIL in .env (BLS blocks anonymous clients)."""
import rawpaths  # scripts/rawpaths.py: raw/<source>/<date> folders
import os, pathlib, requests
from dotenv import load_dotenv
load_dotenv(".env")
ua = f"us-county-research/0.1 ({os.environ['BLS_CONTACT_EMAIL']})"
base = "https://download.bls.gov/pub/time.series/la/"
out = rawpaths.fetch_dir("laus"); out.mkdir(parents=True, exist_ok=True)
for name in ["la.measure", "la.area", "la.data.64.County"]:
    p = out / name
    if p.exists(): continue
    with requests.get(base + name, headers={"User-Agent": ua}, stream=True, timeout=120) as r:
        r.raise_for_status()
        with open(p, "wb") as f:
            for chunk in r.iter_content(1 << 20): f.write(chunk)
    print(name, p.stat().st_size // 1024, "KB", flush=True)
