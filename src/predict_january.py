"""Forecast January 2027 transfer fees, using only data available by June 2026.

Writes predictions/january_2027.csv: a price for every regular player in the eight
leagues, for three kinds of buyer. Rules are in predictions/README.md.
"""
from pathlib import Path
import hashlib
import json

import numpy as np
import pandas as pd

from models import PARAMS, con, prep, ridge
import lightgbm as lgb

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "predictions"
NUM = ["age", "ln_june", "minutes", "g90", "a90", "europe_minutes", "prev_minutes", "club_ppg", "winter", "pl_buyer", "big5_buyer"]
CAT = ["sub_position", "last_league"]
BUYERS = {"premier_league": (1, 1), "other_big5": (0, 1), "ned_por_bel": (0, 0)}


def predict(train, test):
    """Average of a linear and a tree model, both on ln(fee)."""
    X = NUM + CAT
    a = ridge(NUM, CAT).fit(train[X], train.ln_fee).predict(test[X])
    b = lgb.LGBMRegressor(n_estimators=150, **PARAMS).fit(train[X], train.ln_fee).predict(test[X])
    return (a + b) / 2


def summary(err_ln):
    e = np.abs(np.exp(err_ln) - 1)
    return {"n": len(e), "typical_error_pct": round(100 * float(e.median()), 1), "within_25pct": round(100 * float((e <= .25).mean()), 1)}


def main():
    if (OUT / "january_2027.csv").exists():
        raise SystemExit("The January 2027 forecasts are already published and must not change. "
                         "To reproduce them, check out commit a428ac7 and delete the file first.")
    c = con()
    d = c.execute("SELECT * FROM stale_transfer_features ORDER BY transfer_id").df()
    d["ln_fee"], d["ln_june"], d["winter"] = np.log(d.fee_eur), np.log(d.june_value_eur), d.is_winter.astype(float)
    d["pl_buyer"] = (d.to_league == "GB1").astype(float)
    d["big5_buyer"] = d.to_league.isin(["GB1", "ES1", "IT1", "L1", "FR1"]).astype(float)
    p = c.execute("""SELECT player_id, name, club AS club_2025_26, league_id AS last_league, sub_position, age AS age_june,
                            value_eur, minutes, g90, a90, europe_minutes, prev_minutes, club_ppg
                     FROM player_value_features WHERE season = 2025 ORDER BY player_id""").df()
    p["age"], p["ln_june"], p["winter"] = p.age_june + 0.55, np.log(p.value_eur), 1.0
    p["pl_buyer"] = p["big5_buyer"] = 0.0
    both = prep(pd.concat([d, p], keys=["d", "p"]), NUM, CAT)   # same categories in both
    d, p = both.loc["d"].copy(), both.loc["p"].copy()

    # Replay the last four January windows, training only on earlier seasons
    past = []
    for s in range(2022, 2026):
        te = d[(d.season == s) & (d.winter == 1)]
        past.append(pd.DataFrame({"season": s, "model": predict(d[d.season < s], te) - te.ln_fee, "june": te.ln_june - te.ln_fee,
                                  "fresh": np.log(te.fresh_value_eur) - te.ln_fee}))
    past = pd.concat(past)
    replay = {"model": summary(past.model), "transfermarkt_june_value": summary(past.june), "transfermarkt_value_at_the_time": summary(past.fresh),
              "model_by_window": {f"January {s + 1}": summary(g.model) for s, g in past.groupby("season")}}
    lo, hi = np.exp((-past.model).quantile([.1, .9]))
    replay["range_80_multipliers"] = [round(float(lo), 3), round(float(hi), 3)]

    out = p[["player_id", "name", "club_2025_26", "last_league", "sub_position"]].copy()
    out["player_id"] = out.player_id.astype(int)
    out["age_january"] = p.age.round(1)
    out["june_2026_value_m"] = (p.value_eur.astype(float) / 1e6).round(3)
    for k, (pl, big) in BUYERS.items():
        out[f"fee_{k}_m"] = np.round(np.exp(predict(d, p.assign(pl_buyer=float(pl), big5_buyer=float(big)))) / 1e6, 2)
    out.to_csv(OUT / "january_2027.csv", index=False)
    digest = hashlib.sha256((OUT / "january_2027.csv").read_bytes()).hexdigest()
    (OUT / "january_2027_meta.json").write_text(json.dumps({"players": len(out), "sha256": digest, "trained_on_deals": len(d), "replay_of_past_januaries": replay}, indent=1))
    print(json.dumps({"players": len(out), "sha": digest[:12], **replay}, indent=1))


if __name__ == "__main__":
    main()
