"""Pre-import check: XOE rejects a dimension whose display name equals one of its own states (e.g. 'Rollover'). Lists any such clash across config/xplain_import.yaml."""
import yaml, pandas as pd
cfg = yaml.safe_load(open("config/xplain_import.yaml")); bad = []
for o in cfg["objects"]:
    df = pd.read_csv(o["file"], dtype=str, keep_default_na=False, na_values=[""], low_memory=False)
    for col in df.columns:
        disp = o.get("dimension_names", {}).get(col, col)
        if disp in set(df[col].dropna().unique()): bad.append((o["name"], col, disp))
print("name clashes:", bad or "none"); raise SystemExit(1 if bad else 0)
