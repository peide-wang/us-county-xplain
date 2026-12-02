"""Charts for the story, drawn from docs/story_road_safety_xoe.json (the numbers computed in XOE) in the same dark style as the maps.
Writes docs/story_images/chart_*.png and tree_diagram.png. Nothing is typed by hand: every plotted value is read from the JSON."""
import json, numpy as np, matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch

R = json.load(open("docs/story_road_safety_xoe.json")); OUT = "docs/story_images/"
BG, PANEL, FG, MUTED, GRID = "#0c1117", "#151d27", "#f2f5f8", "#8b98a6", "#26313d"
RURAL, URBAN, GOOD = "#ff8a3d", "#4cc9f0", "#7bd88f"
RUCC = {1: "Metro, 1 million or more", 2: "Metro, 250,000 to 1 million", 3: "Metro, under 250,000", 4: "Nonmetro, urban 20,000+, next to metro", 5: "Nonmetro, urban 20,000+, not next to metro",
        6: "Nonmetro, urban 5,000-20,000, next to metro", 7: "Nonmetro, urban 5,000-20,000, not next to metro", 8: "Nonmetro, rural, next to metro", 9: "Nonmetro, rural, not next to metro"}

def fig_(w, h, title, sub):
    f = plt.figure(figsize=(w, h), dpi=170, facecolor=BG); f.text(0.04, 0.975, title, color=FG, fontsize=17, fontweight="bold", va="top"); f.text(0.04, 0.975 - 0.055 * 7.2 / h, sub, color=MUTED, fontsize=10, va="top")
    return f

def style(ax):
    ax.set_facecolor(BG); [s.set_visible(False) for s in ax.spines.values()]; ax.tick_params(colors=MUTED, labelsize=9.5, length=0); ax.xaxis.grid(True, color=GRID, lw=0.7); ax.set_axisbelow(True)

def save(f, n): f.savefig(OUT + n, facecolor=BG); plt.close(f); print("wrote", OUT + n)

# 1. gradient by rural-urban code
d = R["by_rucc"]; f = fig_(10, 6.4, "The more rural the county, the deadlier its roads", "Traffic deaths per 100,000 residents a year, 2015-2024, by USDA rural-urban code")
ax = f.add_axes([0.40, 0.08, 0.55, 0.74]); style(ax); y = np.arange(len(d))[::-1]
ax.barh(y, [r["rate"] for r in d], color=[URBAN if r["code"] <= 3 else RURAL for r in d], height=0.62)
for yy, r in zip(y, d): ax.text(r["rate"] + 0.5, yy, f'{r["rate"]:.1f}', color=FG, va="center", fontsize=10, fontweight="bold")
ax.set_yticks(y); ax.set_yticklabels([f'{r["code"]}  {RUCC[r["code"]]}' for r in d], color=FG, fontsize=9.5); ax.set_xlim(0, 32)
save(f, "chart_gradient.png")

# 2. within-state ratio
ws = R["within_state"]["ratios"]; items = sorted(ws.items(), key=lambda kv: kv[1]); f = fig_(7.6, 9.4, "It is not just a few states", f'Rural-county rate divided by metro-county rate, within each state. {R["within_state"]["nonmetro_higher"]} of {R["within_state"]["states"]} are above 1.')
ax = f.add_axes([0.10, 0.04, 0.80, 0.86]); style(ax); y = np.arange(len(items)); ax.xaxis.grid(True, color=GRID); ax.yaxis.grid(False)
ax.hlines(y, 1, [v for _, v in items], color=[RURAL if v > 1 else URBAN for _, v in items], lw=2); ax.scatter([v for _, v in items], y, c=[RURAL if v > 1 else URBAN for _, v in items], s=34, zorder=3)
ax.axvline(1, color=MUTED, ls=(0, (3, 3)), lw=1); ax.set_yticks(y); ax.set_yticklabels([k for k, _ in items], color=FG, fontsize=8.5); ax.set_xlim(0, 4); ax.set_ylim(-1, len(items))
ax.set_xticks([0, 1, 2, 3, 4]); ax.set_xticklabels(["0x", "1x (same)", "2x", "3x", "4x"])
for yy, (k, v) in zip(y, items): ax.text(v + (0.07 if v > 1 else -0.07), yy, f"{v:.1f}x", color=MUTED, va="center", ha="left" if v > 1 else "right", fontsize=8)
save(f, "chart_states.png")

# 3. mechanisms dumbbell
M = R["mechanisms"]; rows = [("unrestrained_occupant_pct", "Occupants killed without a seat belt", 0), ("alcohol_involved_pct", "Deaths with alcohol involved", 0), ("speeding_related_vehicle_pct", "Vehicles with speeding involved", 0), ("driver_bac_over_08_pct_of_tested", "Tested drivers killed over 0.08 BAC", 0),
        ("pedestrian_cyclist_pct", "Deaths that were pedestrians or cyclists", 1), ("rollover_crash_pct", "Fatal crashes with a rollover", 1), ("ejected_occupant_pct", "Occupants killed who were ejected", 1), ("dark_crash_pct", "Fatal crashes in the dark", 1), ("died_within_1h_pct", "Victims who died within one hour", 1)]
f = fig_(10, 6.6, "The extra deaths are not more drinking or speeding", "Share of deaths or fatal crashes (%), metro vs nonmetro counties. Same on top, different below.")
ax = f.add_axes([0.40, 0.14, 0.55, 0.68]); style(ax); y = np.arange(len(rows))[::-1] + np.r_[np.zeros(4), np.full(5, -0.6)]
for yy, (key, lab, g) in zip(y, rows):
    a, b = M["metro"][key], M["nonmetro"][key]; ax.hlines(yy, min(a, b), max(a, b), color=MUTED, lw=3); ax.scatter([a], [yy], s=90, c=URBAN, zorder=3); ax.scatter([b], [yy], s=90, c=RURAL, zorder=3)
    for v, left in ((a, a < b), (b, b < a)):
        if left and v < 10: ax.text(v, yy + 0.34, f"{v:.1f}", color=FG, va="center", ha="center", fontsize=9, fontweight="bold")   # keep clear of the axis labels
        else: ax.text(v + (-2.2 if left else 2.2), yy, f"{v:.1f}", color=FG, va="center", ha="right" if left else "left", fontsize=9, fontweight="bold")
ax.set_yticks(y); ax.set_yticklabels([r[1] for r in rows], color=FG, fontsize=9.5); ax.set_xlim(0, 100); ax.set_ylim(-1.2, len(rows))
ax.text(101, y[3] - 0.65, "", color=MUTED); f.text(0.40, 0.085, "(blue = metro, orange = nonmetro)", color=MUTED, fontsize=9)
f.text(0.04, 0.60, "ABOUT THE SAME", color=GOOD, fontsize=9, fontweight="bold", rotation=90, va="center"); f.text(0.04, 0.30, "CLEARLY DIFFERENT", color=RURAL, fontsize=9, fontweight="bold", rotation=90, va="center")
save(f, "chart_mechanisms.png")

# 4. EMS
E = R["ems_arrival_min"]; f = fig_(10, 5.2, "Help takes longer to arrive", f'Minutes from crash to EMS at the scene, where police recorded it ({E["Rural"]["coverage_pct"]:.0f}% of rural and {E["Urban"]["coverage_pct"]:.0f}% of urban crashes)')
panels = [("median", "Median minutes", "{:.0f}"), ("p90", "Minutes within which 9 in 10 had EMS", "{:.0f}"), ("over30_pct", "Crashes with EMS 30+ minutes away (%)", "{:.1f}")]
for i, (k, lab, fm) in enumerate(panels):
    ax = f.add_axes([0.05 + i * 0.32, 0.12, 0.27, 0.62]); style(ax); ax.yaxis.grid(False); ax.xaxis.grid(False)
    vals = [E["Rural"][k], E["Urban"][k]]; ax.bar([0, 1], vals, color=[RURAL, URBAN], width=0.6)
    for x, v in enumerate(vals): ax.text(x, v + max(vals) * 0.03, fm.format(v), ha="center", color=FG, fontsize=13, fontweight="bold")
    ax.set_xticks([0, 1]); ax.set_xticklabels(["Rural", "Urban"], color=FG, fontsize=10.5); ax.set_yticks([]); ax.set_ylim(0, max(vals) * 1.22); ax.set_title(lab, color=MUTED, fontsize=9.5, loc="left")
save(f, "chart_ems.png")

# 5. controls
C = R["regression"]; f = fig_(10, 4.8, "Poverty, income, age and education explain part of it, not all", f'Death rate of the most remote counties as a multiple of metro counties, {C["counties"]:,} counties with 5,000+ people')
ax = f.add_axes([0.28, 0.12, 0.66, 0.62]); style(ax); y = [1, 0]; labels = ["Adjusted for\nthe state only", "Also adjusted for poverty,\nincome, age 65+, education"]; vals = [C["state_fe"]["most_rural"], C["state_fe_plus_controls"]["most_rural"]]
ax.barh(y, vals, color=[RURAL, "#c96a2a"], height=0.5); ax.axvline(1, color=MUTED, ls=(0, (3, 3)), lw=1); ax.text(1.02, 1.42, "metro = 1", color=MUTED, fontsize=9)
for yy, v in zip(y, vals): ax.text(v + 0.04, yy, f"{v:.2f}x", color=FG, va="center", fontsize=13, fontweight="bold")
ax.set_yticks(y); ax.set_yticklabels(labels, color=FG, fontsize=10); ax.set_xlim(0, 3); ax.set_ylim(-0.5, 1.6)
save(f, "chart_controls.png")

# 6. object tree diagram (row counts read from the XOE export numbers where available, others from the import log)
S = R["scope"]; N = {n: sum(1 for _ in open(f"data/xplain/{n}.csv")) - 1 for n in ("demography_year", "hospital", "crash", "vehicle", "person")}   # row counts read from the imported files
f = plt.figure(figsize=(10, 5.8), dpi=170, facecolor=BG); ax = f.add_axes([0, 0, 1, 1]); ax.set_xlim(0, 100); ax.set_ylim(0, 58); ax.axis("off")
def box(x, y, w, h, t, sub, c=PANEL, ec=MUTED):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.3,rounding_size=1.2", fc=c, ec=ec, lw=1.2)); ax.text(x + w / 2, y + h * 0.62, t, color=FG, ha="center", va="center", fontsize=13, fontweight="bold"); ax.text(x + w / 2, y + h * 0.25, sub, color=MUTED, ha="center", va="center", fontsize=9.5)
def link(x0, y0, x1, y1): ax.plot([x0, x0, x1, x1], [y0, (y0 + y1) / 2, (y0 + y1) / 2, y1], color=MUTED, lw=1.2)
ax.text(3, 54, "One tree, no joins", color=FG, fontsize=18, fontweight="bold", va="top"); ax.text(3, 50, "How the public tables became an Xplain ObjectTree", color=MUTED, fontsize=10, va="top")
box(38, 38, 24, 8, "County", f'{S["counties"]:,} objects (the root)', ec=URBAN)
box(4, 20, 22, 8, "DemographyYear", f'{N["demography_year"]:,} ACS records'); box(30, 20, 18, 8, "Hospital", f'{N["hospital"]:,} CMS records'); box(52, 20, 22, 8, "Crash", f'{N["crash"]:,} fatal crashes', ec=RURAL)
box(52, 8, 22, 8, "Vehicle", f'{N["vehicle"]:,} vehicles', ec=RURAL); box(78, 8, 20, 8, "Person", f'{N["person"]:,} people', ec=RURAL)
for x in (15, 39, 63): link(50, 38, x, 28)
link(63, 20, 63, 16); ax.plot([74, 78], [12, 12], color=MUTED, lw=1.2)
ax.text(3, 6, "A question about Person can be grouped by a County attribute directly,\nbecause every person sits under a vehicle, a crash and a county.", color=FG, fontsize=10.5, va="top")
ax.plot([95, 95, 62.3], [16.6, 42, 42], color=RURAL, lw=1.4, ls=(0, (4, 3))); ax.text(93.2, 31, "Group Person by a\nCounty attribute:\nno join needed", color=RURAL, fontsize=10.5, va="center", ha="right")
save(f, "tree_diagram.png")
