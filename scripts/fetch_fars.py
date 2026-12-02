"""Download NHTSA FARS national CSV zips 2015-2024 into raw/fars/<date>/<year>/ (one directory per year; archives are untrusted data)."""
import rawpaths  # scripts/rawpaths.py: raw/<source>/<date> folders
import pathlib, requests, zipfile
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
