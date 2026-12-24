"""Stage 4: bundle the results into site/data.js so the site works with no server."""
from pathlib import Path
import csv
import json

ROOT = Path(__file__).resolve().parent.parent
R = ROOT / "results"
read = lambda n: json.loads((R / f"{n}.json").read_text())

REPO = "https://github.com/Danboy909/transfer-desk"
meta = json.loads((ROOT / "predictions" / "january_2027_meta.json").read_text())
prices = {int(r["player_id"]): r for r in csv.DictReader((ROOT / "predictions" / "january_2027.csv").open())}
watch = []
for w in json.loads((ROOT / "predictions" / "watchlist.json").read_text()):
    r = prices[w["player_id"]]
    assert r["name"] == w["name"], w["name"]
    watch.append({"name": w["name"], "club": w["club"], "linked": w["linked"], "source": w["source"], "outlet": w["outlet"],
                  "fee": float(r[f"fee_{w['buyer_type']}_m"]), "june": float(r["june_2026_value_m"])})
january = {"fixed_on": "23 December 2026", "players": meta["players"], "replay": meta["replay_of_past_januaries"], "repo": REPO,
           "live": read("january_live"), "rehearsal": read("january_rehearsal"),
           "watchlist": sorted(watch, key=lambda w: -w["fee"])}

graded = read("directors")
years = {}
for r in graded["spells"]:
    years.setdefault(r["name"], []).append({"club": r["club"], "from": r["from"], "to": r["to"]})
KEEP = ["name", "signings", "score", "est", "lo", "hi", "beats_stretches", "play_est", "play_lo", "play_hi", "spent_m", "back_m", "similar_m", "paid", "best", "worst"]
directors = {**{k: graded[k] for k in ("signings", "persistence", "group", "same_clubs", "travel", "floor_m")}, "moved": len(graded["moves"]),
             "people": [{**{k: p[k] for k in KEEP}, "spells": years[p["name"]]} for p in graded["people"]]}

data = {"believe": read("worth_page"), "directors": directors, "myths": read("myths"), "market": read("market"), "january": january, "econ": read("econometrics"), "models": read("models"), "clubs": read("clubs"), "players": read("players")}
text = json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
(ROOT / "site" / "data.js").write_text("window.DATA=" + text + ";\n")
print(f"site/data.js {len(text) / 1e3:.0f} KB")
