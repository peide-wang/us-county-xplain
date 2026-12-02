"""Build the XOE startup 'road_safety' from the consolidated 'county_import' startup.

A startup file (.xstartup) is a JSON tree of objects (xtable file, object name, attributes, children). It may also carry a
top-level "script": a list of web-API calls that XOE runs right after loading (XplainSession.runStartupScriptAndSetClientInfos).
This script uses both:
  1. the object tree of county_import, reduced to County > {DemographyYear, Crash > Vehicle > Person, Hospital}.
     The same .xtable files are used, so no data is copied.
  2. a startup script with the derived dimensions of the road story. To get calls the server accepts, they are recorded
     while build_dimensions() from xoe_road_safety.py runs in a fresh session on county_import.

Writes config/startups/road_safety.xstartup (versioned copy) and the server's startup folder (set XPLAIN_STARTUP_DIR to it;
there is no default). An existing road_safety.xstartup on the server is backed up first; county_import is never changed.
Run:  .venv/bin/python scripts/build_road_safety_startup.py
"""
import copy, json, os, shutil, sys, time
from pathlib import Path

import xplain

sys.path.insert(0, str(Path(__file__).parent))
from xoe_road_safety import build_dimensions  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
if "XPLAIN_STARTUP_DIR" not in os.environ:
    sys.exit("Set XPLAIN_STARTUP_DIR to the startup folder of your XOE server (the folder that holds county_import.xstartup), e.g.\n"
             "  XPLAIN_STARTUP_DIR=<xplain data folder>/config/startup .venv/bin/python scripts/build_road_safety_startup.py")
SERVER_DIR = Path(os.environ["XPLAIN_STARTUP_DIR"])
BASE, NAME = "county_import", "road_safety"
KEEP = {"DemographyYear", "Crash", "Hospital"}          # children of County kept; Crash keeps Vehicle > Person


def record_calls():
    """Run build_dimensions in a fresh session and return the web-API calls it sent."""
    calls, steps = [], []
    with xplain.connect("local", startup=BASE) as s:
        xs = s._client._xsession
        original = xs.run
        def recording_run(method):
            original(method)                 # the server must accept the call before it is recorded
            calls.append(copy.deepcopy(method))
        xs.run = recording_run
        build_dimensions(s, steps)
        xs.run = original
    if len(calls) != len(steps):
        sys.exit(f"recorded {len(calls)} calls for {len(steps)} steps; the xplain client may route calls differently")
    return calls, steps


def main():
    base = json.loads((SERVER_DIR / f"{BASE}.xstartup").read_text())
    tree = copy.deepcopy(base)
    tree["children"] = [c for c in base["children"] if c["objectName"] in KEEP]
    missing = KEEP - {c["objectName"] for c in tree["children"]}
    if missing:
        sys.exit(f"{BASE}.xstartup has no {missing}")
    calls, steps = record_calls()
    tree["script"] = calls

    text = json.dumps(tree, indent=4, ensure_ascii=False) + "\n"
    local = ROOT / "config" / "startups" / f"{NAME}.xstartup"
    local.parent.mkdir(parents=True, exist_ok=True)
    local.write_text(text)

    target = SERVER_DIR / f"{NAME}.xstartup"
    if target.exists():
        backup = target.with_name(f"{NAME}.xstartup.bak-{time.strftime('%Y%m%d-%H%M%S')}")
        shutil.copy2(target, backup)
        print("backup:", backup.name)
    target.write_text(text)

    print(f"objects: County > {sorted(KEEP)} (Crash > Vehicle > Person)")
    print(f"startup script: {len(calls)} calls")
    for st in steps:
        print("  -", st)
    print("written:", local.relative_to(ROOT), "and", target)


if __name__ == "__main__":
    main()
