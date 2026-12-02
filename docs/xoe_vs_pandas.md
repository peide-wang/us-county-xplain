# Rural road deaths: Xplain Data ObjectAnalytics (XOE) vs pandas

`scripts/xoe_road_safety.py --compare` computes every figure of the story page inside Xplain Data ObjectExplorer with the `xplain` Python package (0.0.45, fresh session from the saved `county_import` startup, profile `local`) and diffs it against the pandas reference `scripts/story_road_safety.py`.

**Result: 209 figures compared, 209 identical** (same rounded digits, not just within tolerance). The controlled regression uses the same 2,823 counties with no missing controls.

| Chapter | How XOE gets it | Headline |
|---|---|---|
| Overall | SUM Crash `Fatalities in Crash`, SUM County `Population 2020` by `Metro / Nonmetro` | 10.3 vs 21.0 per 100,000 a year, ratio 2.05 |
| Gradient | `add_number_ranges_attribute` on RUCC (one bin per code) | 8.9 (code 1) to 27.0 (code 9) |
| Within state | State x Metro queries, ratio in pandas | 47 of 48 states, median 1.84 |
| Controls | county dimensions lifted with `add_aggregation_dimension`, export with `get_instance_as_dataframe`, WLS in statsmodels | 2.36 -> 1.46 (most rural) |
| Trend | integer `Crash Year` bins x Metro | 2.25 -> 1.93 |
| Mechanisms | Person / Vehicle / Crash counts by state label x Metro, label rules in the script | pedestrians 23.0% vs 8.8%, rollovers 5.8% vs 12.8% |
| EMS | `QUANTILE` [0.5, 0.9] by `Rural / Urban` | median 14 vs 8, p90 35 vs 19 |
| Hospitals | active-hospital count lifted onto County, binned at 0 | 26.5 vs 20.4 per 100,000 |
| Worst counties | county export, interstate share from a lifted COUNT | Jasper SC 61.8; Cibola NM 59% interstate |

Derived dimensions are session state. The script rebuilds all 15 on each run and records the steps in `docs/story_road_safety_xoe.json` under `_provenance`.
