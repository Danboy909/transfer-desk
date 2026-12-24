"""Numbers behind the "What would you have to believe?" page: twelve signings, expected and real. Writes results/worth_page.json."""
from pathlib import Path
import json

import numpy as np
import pandas as pd

import worth as W

ROOT = Path(__file__).resolve().parent.parent
GRID = np.arange(0, 20.5, 0.5)      # extra league points a season


def what_happened(c, r):
    """First three full seasons: EA rating each autumn and league minutes. Then the sale fee, or Transfermarkt's value three years on."""
    pid, club, deal = int(r.player_id), int(r.club_id), int(r.transfer_id)
    first = int(r.season) + int(r.is_winter)
    seasons = [first, first + 1, first + 2]
    ov = c.execute("SELECT avg(ov) FROM er WHERE player_id = ? AND season IN (?, ?, ?)", [pid, *seasons]).fetchone()[0]
    mins = c.execute("""SELECT coalesce(sum(a.minutes_played), 0) FROM raw.appearances a JOIN raw.games g USING (game_id)
                        WHERE g.competition_id = 'GB1' AND a.player_id = ? AND a.player_club_id = ? AND g.season IN (?, ?, ?)""", [pid, club, *seasons]).fetchone()[0]
    when = c.execute("SELECT transfer_date FROM transfers WHERE transfer_id = ?", [deal]).fetchone()[0]
    sale = c.execute("""SELECT fee_eur / 1e6, transfer_date FROM transfers WHERE player_id = ? AND from_club_id = ? AND move_type = 'paid' AND transfer_date > ?
                        AND transfer_date <= make_date(?, 9, 30) ORDER BY transfer_date LIMIT 1""", [pid, club, when, first + 3]).fetchone()
    value = c.execute("SELECT value_eur / 1e6, valued_on FROM valuations WHERE player_id = ? AND valued_on <= ?::DATE + INTERVAL 3 YEAR + INTERVAL 45 DAY ORDER BY valued_on DESC LIMIT 1", [pid, when]).fetchone()
    return {"rating": round(ov, 1), "share": round(mins / 3 / 3420, 3), "resale": round(sale[0] if sale else value[0], 1), "sold": bool(sale), "on": str(sale[1] if sale else value[1])[:7],
            "seasons": f"{first}/{(first + 1) % 100:02d} to {first + 2}/{(first + 3) % 100:02d}"}


def main():
    from worth_fame import SHOWCASE
    c = W.con()
    t = W.tables(c)
    money = pd.read_csv(ROOT / "data/ref/pl_money.csv").assign(i=lambda d: d.season).set_index("i")
    d = pd.read_csv(ROOT / "data" / "worth.csv")
    income = {(x["player"], x["season"]): x["income"] for x in json.loads((ROOT / "results" / "worth.json").read_text())["showcase"]}
    out = []
    for name, s in SHOWCASE:
        r = d[(d.player == name) & (d.season == s)].iloc[0]
        curve = W.money_curve(t[t.season < s], money.loc[s])
        gain = W.expected_money(r.club_points + GRID, r.spread, curve) - W.expected_money(np.array([r.club_points]), r.spread, curve)
        out.append({"player": name, "club": r.club, "season": int(s), "winter": bool(r.is_winter), "age": round(r.age, 1), "fee": round(r.fee, 1), "club_points": round(r.club_points),
                    "backup": round(r.backup, 1), "rate": round(r.point_rate, 4), "gain": [round(float(x), 2) for x in gain], "wages": round(r.wages, 2), "income": round(income[name, s], 1),
                    "model": {"worth": round(r.worth, 1), "lo": round(r.lo, 1), "hi": round(r.hi, 1), "results": round(r.results, 1)},
                    "expected": {"rating": round(r.rating_avg, 1), "share": round(r.minutes_share, 3), "resale": round(r.resale * (1 + W.RATE) ** W.HOLD, 1)}, "real": what_happened(c, r)})
    test, sense = (json.loads((ROOT / "results" / f"{n}.json").read_text()) for n in ("worth_test", "worth_sense"))
    cases = sense["cases"]
    page = {"rate": W.RATE, "years": W.HOLD, "step": 0.5, "deals": out, "signings": test["signings"], "test": test["edge"]["money_back"],
            "point": {"earned": cases["base"]["earned_per_point_m"], "needed": cases["base"]["needed_per_point_m"],
                      "ratio": [round(f(x["needed_per_point_m"] / x["earned_per_point_m"] for x in cases.values()), 1) for f in (min, max)]}}
    (ROOT / "results" / "worth_page.json").write_text(json.dumps(page, indent=1, ensure_ascii=False))
    ann = sum(1 / 1.1 ** k for k in (1, 2, 3))
    for x in out:
        def val(v):
            g = np.interp(max(0, v["rating"] - x["backup"]) * v["share"] * x["rate"], GRID, x["gain"]) * ann
            return round(g, 1), round(g - x["wages"] + v["resale"] / 1.331, 1)
        print(x["player"], x["fee"], "model", x["model"], "| page", val(x["expected"]), x["expected"], "| real", val(x["real"]), x["real"])
    print(page["point"], page["test"])


if __name__ == "__main__":
    main()
