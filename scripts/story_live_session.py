"""Drive the road-safety story in the XOE session you are logged into, so every step shows up in ObjectExplorer.
Python and the UI share one session: attach with the session ID from the environment (XPLAIN_SESSION_ID, shown in ObjectExplorer
under menu > All settings > Session in developer mode). The ID is never printed or written to disk.

    XPLAIN_SESSION_ID=<32 characters> .venv/bin/python scripts/story_live_session.py <step>

Steps, in story order:
    startup     load the road_safety startup into this session: six objects plus the 15 derived dimensions of the story
    rates       Q1: deaths and residents by county type and by rural-urban code; Q4: who dies, rollovers
    help        Q5: EMS arrival and hospitals (closes the Q1/Q4 windows first, so the canvas never overlaps)
    select      select rural crashes: every open window recomputes
    clear       remove the selection again
    close       close every window this script opened
Reload the ObjectExplorer page after 'startup'; windows opened later appear without a reload.
"""
import os, sys, xplain

s = xplain.connect(url=os.environ.get("XPLAIN_URL", "http://localhost:8080"), http_session_id=os.environ["XPLAIN_SESSION_ID"])
att = lambda o, d: {"object": o, "dimension": d, "attribute": d}

RATES = ["Deaths and residents by county type", "Deaths and residents by rural-urban code", "Who dies, by county type", "Rollovers by county type"]
HELP = ["EMS arrival, rural vs urban crashes", "Nonmetro counties: deaths and residents by hospitals"]


def window(name, aggs, gbs, sels=()):
    """Open a dynamic request: ObjectExplorer shows it as a window and recomputes it when selections change.
    aggs: (object, dimension, type, label); gbs: (object, dimension, attribute); sels: (object, dimension, states).
    Extra command-line words restrict the step to windows whose name contains one of them (to reopen one window in place)."""
    if sys.argv[2:] and not any(w.lower() in name.lower() for w in sys.argv[2:]): return
    q = xplain.QueryConfig(); q.set_name(name)
    for o, d, t, n in aggs: q.add_aggregation(object_name=o, dimension_name=d, type=t, aggregation_name=n)
    for o, d, a in gbs: q.add_groupby(attribute_name=a, object_name=o, dimension_name=d)
    for o, d, st in sels: q.add_selection(attribute_name=d, object_name=o, dimension_name=d, selected_states=st)
    s.query.open_request(q.request, delete_if_exists=True)
    print("opened:", name)


def close(names):
    for n in names:
        try: s.query.delete_request(n); print("closed:", n)
        except Exception: pass


deaths = ("Crash", "Fatalities in Crash", "SUM", "deaths")
residents = ("County", "Population 2020", "SUM", "residents")
step = sys.argv[1]

if step == "startup":
    s.startup("road_safety")
    print("startup loaded: road_safety")
elif step == "rates":
    if not sys.argv[2:]: close(HELP)
    window(RATES[0], [deaths, residents], [("County", "Metro / Nonmetro", "Metro / Nonmetro")])
    window(RATES[1], [deaths, residents], [("County", "Rural-Urban Continuum Code 2023", "RUCC code")])   # one bin per code, from the startup
    window(RATES[2], [("Person", "Age", "COUNT", "deaths")], [("Person", "Person Type", "Person Type"), ("County", "Metro / Nonmetro", "Metro / Nonmetro")],
           [("Person", "Fatal", ["yes"])])
    window(RATES[3], [("Vehicle", "Model Year", "COUNT", "vehicles")], [("Vehicle", "Rollover Status", "Rollover Status"), ("County", "Metro / Nonmetro", "Metro / Nonmetro")],
           [("Vehicle", "Vehicle Record", ["listed"])])
elif step == "help":
    if not sys.argv[2:]: close(RATES)
    window(HELP[0], [("Crash", "EMS Arrival (min after crash)", "AVG", "avg minutes"), ("Crash", "EMS Arrival (min after crash)", "COUNT", "crashes")],
           [("Crash", "Rural / Urban", "Rural / Urban")])
    # 'Active hospitals' is lifted from Hospital onto County by the startup; ]-1,0] means none
    window(HELP[1], [deaths, residents], [("County", "Active hospitals", "Hospital band")], [("County", "Metro / Nonmetro", ["nonmetro"])])
elif step == "select":
    s.select.select(selection={"attribute": att("Crash", "Rural / Urban"), "selectedStates": ["Rural"]})
    print("selected: Crash / Rural / Urban = Rural")
elif step == "clear":
    s.select.clear_all_selections(); print("selections cleared")
elif step == "close":
    close(RATES + HELP)
else:
    sys.exit(__doc__)
