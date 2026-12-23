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
           "watchlist": sorted(watch, key=lambda w: -w["fee"])}

data = {"myths": read("myths"), "market": read("market"), "january": january, "econ": read("econometrics"), "models": read("models"), "clubs": read("clubs"), "players": read("players")}
text = json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
(ROOT / "site" / "data.js").write_text("window.DATA=" + text + ";\n")
print(f"site/data.js {len(text) / 1e3:.0f} KB")
