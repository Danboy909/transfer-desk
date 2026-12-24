"""How much do the totals depend on the assumptions, and do the parts forecast well on their own? Added after the main test."""
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import json
import warnings

import numpy as np
import pandas as pd

import worth as W

ROOT = Path(__file__).resolve().parent.parent
CASES = {"base": {}, "5% discount rate": {"RATE": .05}, "15% discount rate": {"RATE": .15}, "Wages a quarter lower": {"PLAYER_SHARE": .6},
         "European money doubled": {"UEFA": {k: tuple(2 * x for x in v) for k, v in W.UEFA.items()}},
         "Compared with the fringe player, not the backup": {"fringe": True}, "Every signing plays 80% of minutes": {"minutes": .8}}
BASE = {k: getattr(W, k) for k in ("RATE", "PLAYER_SHARE", "UEFA")}


def run(item):
    warnings.filterwarnings("ignore")
    name, change = item
    for k, v in {**BASE, **{k: v for k, v in change.items() if k.isupper()}}.items():   # a worker may still hold the last case
        setattr(W, k, v)
    c = W.con()
    L, d = W.load(c), W.signings(c)
    if change.get("fringe"):
        L["levels"]["backup"] = L["levels"].fringe
    if "minutes" in change:
        L["minutes"]["share"] = change["minutes"] + np.random.default_rng(0).normal(0, .02, len(L["minutes"]))
    d = d[d.ov.notna() & d.club_id.isin(L["tables"].club) & (d.season <= 2024)]
    o = pd.concat([W.value_season(s, g.reset_index(drop=True), L) for s, g in d.groupby("season")])
    return name, {"fee_m": round(o.fee.sum()), "results_m": round(o.results.sum()), "wages_m": round(o.wages.sum()), "resale_m": round(o.resale.sum()), "points": round(o.points_total.sum()),
                  "worth_per_euro": round(o.worth.sum() / o.fee.sum(), 2), "earned_per_point_m": round(o.results.sum() / o.points_total.sum(), 1), "needed_per_point_m": round(o.need.sum() / o.points_total.sum(), 1)}


def parts():
    c, w = W.con(), pd.read_csv(ROOT / "data" / "worth.csv")
    a = c.execute("""SELECT t.transfer_id, y.k, sum(a.minutes_played) FILTER (g.competition_id = 'GB1') / 3420.0 AS share, any_value(r.ov) AS ov FROM paid_transfers t CROSS JOIN (VALUES (0), (1), (2)) y(k)
        LEFT JOIN er r ON r.player_id = t.player_id AND r.season = t.season + y.k
        LEFT JOIN raw.games g ON g.season = t.season + y.k AND g.competition_id = 'GB1' AND t.to_club_id IN (g.home_club_id, g.away_club_id)
        LEFT JOIN raw.appearances a ON a.game_id = g.game_id AND a.player_id = t.player_id AND a.player_club_id = t.to_club_id
        WHERE t.to_league = 'GB1' AND t.season BETWEEN 2016 AND 2023 GROUP BY ALL""").df()
    first = a[a.k == 0].merge(w, on="transfer_id")
    first = first[~first.is_winter].fillna({"share": 0})
    back = c.execute("SELECT transfer_id, back / 1e6 AS back FROM signing_value").df().merge(w[w.season <= 2022], on="transfer_id")
    r = first.dropna(subset=["ov_x"])
    link = lambda x, y: round(float(x.rank().corr(y.rank())), 2)
    return {"minutes_first_season": {"n": len(first), "r": link(first.minutes_share, first.share), "forecast": round(first.minutes_share.mean(), 2), "real": round(first.share.mean(), 2)},
            "rating_first_season": {"n": len(r), "r": link(r.rating_now, r.ov_x), "old_rating_r": link(r.ov_y, r.ov_x), "forecast": round(r.rating_now.mean(), 1), "real": round(r.ov_x.mean(), 1)},
            "money_back": {"n": len(back), "r": link(back.resale, back.back), "fee_r": link(back.fee, back.back), "forecast_m": round(back.resale.mean() * 1.331, 1), "real_m": round(back.back.mean(), 1)}}


if __name__ == "__main__":
    with ProcessPoolExecutor(4) as pool:
        out = {"cases": dict(pool.map(run, CASES.items())), "parts": parts()}
    (ROOT / "results" / "worth_sense.json").write_text(json.dumps(out, indent=1))
    print(json.dumps(out, indent=1))
