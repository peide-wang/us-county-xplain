# Dataset notes: US county universe in XOE

Known traps, in the style of the skills' `references/datasets/*.md`. Check before presenting a result.

1. **Dates shift at New Year.** Date-only values are stored in the server's local time zone, so grouping by the `Crash Date` hierarchy puts New Year's Day crashes in the previous year (113 deaths land in "2014", and 2015 reads 35,471 instead of 35,481). Group years on the integer `Crash Year` with `add_number_ranges_attribute`, bounds 2014..2024.
2. **INT dimensions are binned coarsely by default.** The rural-urban code reads as ]0,1] ]1,2] ]2,5] ]5,10]; `Crash Year` falls in one bin. Add a one-per-value attribute before grouping. Band labels are `]a,b]` for INT and `]a.0,b.0]` for DOUBLE dimensions (Hours to Death, Termination Year): parse the bounds, do not match text.
3. **FARS label drift.** The same idea has several spellings across years: restraint use ("None Used", "None Used / Not Applicable", "None Used/Not Applicable"), road function ("Principal Arterial - Other" vs "Other Principal Arterial", freeway variants), person type (several personal-conveyance and cyclist variants). `Interstate` is stable. Harmonise with explicit label rules and print the states first.
4. **Siblings cannot be grouped by.** DemographyYear, Hospital, ClimateMonth, LaborMonth hang under County, so a Crash query cannot group by them. Lift onto County with `add_aggregation_dimension` (select `ACS 5-Year Period = "2020-2024"`; `release_year` is a key with no attribute), then group or export.
5. **Rural / Urban** has extra states (Not Reported, Unknown, Trafficway Not in State Inventory); the story uses Rural and Urban only.
6. **Placeholder vehicles.** `Vehicle Record = placeholder` rows exist only so pedestrians have a parent; select `listed` for vehicle shares. Their vehicle attributes are null.
7. **Replicated geography.** Connecticut records are copied to every overlapping planning region (`Geography Basis`); storm zone events are repeated per county (divide by `Counties in NWS Zone`). Do not sum them naively.
8. **Subtotals and quantiles.** Multi-group-by results contain subtotal rows (use `leaves_only=True`). `QUANTILE` is nearest-rank; for the EMS medians and 90th percentiles it equals the pandas value after rounding.
9. **Sentinels were removed at import** (unknown ages, BAC codes 995-999, EMS 88/98/99): nulls mean "not recorded". Denominators must exclude them, and the page states the coverage.
10. **FARS lists fatal crashes only**; rates are per resident, not per mile driven.
