"""Score the January 2027 forecasts once the window has closed.

    python src/score_january.py predictions/january_2027_results.csv

Results file columns: player_id, buyer, buyer_league, fee_m, source_url
buyer_league is one of GB1 ES1 IT1 L1 FR1 NL1 PO1 BE1.
"""
from pathlib import Path
import hashlib
import json
import sys

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
PRICE = {"GB1": "fee_premier_league_m", **dict.fromkeys(["ES1", "IT1", "L1", "FR1"], "fee_other_big5_m"), **dict.fromkeys(["NL1", "PO1", "BE1"], "fee_ned_por_bel_m")}


def score(results_path, folder=ROOT / "predictions"):
    raw = (folder / "january_2027.csv").read_bytes()
    meta = json.loads((folder / "january_2027_meta.json").read_text())
    assert hashlib.sha256(raw).hexdigest() == meta["sha256"], "The forecasts were changed after they were published"
    r = pd.read_csv(results_path)
    unknown = set(r.buyer_league) - set(PRICE)
    assert not unknown, f"Buyers outside the eight leagues are not scored: {unknown}"
    assert (r.fee_m > 0).all(), "Only paid, disclosed fees are scored"
    assert not r.player_id.duplicated().any(), "One row per player"
    m = r.merge(pd.read_csv(folder / "january_2027.csv"), on="player_id", how="left", indicator=True)
    missing = int((m._merge == "left_only").sum())
    m = m[m._merge == "both"].copy()
    m["forecast_m"] = [row[PRICE[row.buyer_league]] for _, row in m.iterrows()]
    lo, hi = meta["replay_of_past_januaries"]["range_80_multipliers"]
    err, base = (m.forecast_m / m.fee_m - 1).abs(), (m.june_2026_value_m / m.fee_m - 1).abs()
    return m, {"deals_scored": len(m), "not_in_forecast_file": missing,
               "model_typical_error_pct": round(100 * float(np.median(err)), 1), "june_value_typical_error_pct": round(100 * float(np.median(base)), 1),
               "model_closer_in_pct_of_deals": round(100 * float((err < base).mean()), 1),
               "fees_inside_80_range_pct": round(100 * float(((m.fee_m >= m.forecast_m * lo) & (m.fee_m <= m.forecast_m * hi)).mean()), 1)}


if __name__ == "__main__":
    table, result = score(sys.argv[1])
    print(table[["name", "buyer", "fee_m", "forecast_m", "june_2026_value_m"]].to_string(index=False))
    print(json.dumps(result, indent=1))
