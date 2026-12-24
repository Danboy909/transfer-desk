"""Did signings that looked cheap on our cash-flow value turn out better? Rules: data/ref/worth_rules.md."""
from pathlib import Path
import json

import numpy as np
import pandas as pd

from peers import add_scores
from worth import con

ROOT = Path(__file__).resolve().parent.parent


def rank_link(d, x, y, rng, n=2000):
    d = d[[x, y, "club_id"]].dropna()
    r = d[x].rank().corr(d[y].rank())
    groups = [g[[x, y]].to_numpy() for _, g in d.groupby("club_id")]
    boot = []
    for _ in range(n):
        z = np.concatenate([groups[i] for i in rng.integers(0, len(groups), len(groups))])
        boot.append(pd.Series(z[:, 0]).rank().corr(pd.Series(z[:, 1]).rank()))
    lo, hi = np.quantile(boot, [.025, .975])
    return {"n": len(d), "r": round(float(r), 3), "lo": round(float(lo), 3), "hi": round(float(hi), 3)}


def main():
    c, rng = con(), np.random.default_rng(1)
    s, _ = add_scores(c.execute("SELECT * FROM signing_value ORDER BY transfer_id").df())
    v = c.execute("SELECT transfer_id, pre_value_eur / 1e6 AS tm FROM transfer_features").df()
    w = pd.read_csv(ROOT / "data" / "worth.csv")
    d = w[w.season <= 2024].merge(s[["transfer_id", "score", "play", "back", "cost", "status"]], on="transfer_id").merge(v, on="transfer_id")
    d = d[d.score.notna()].copy()
    d["edge"], d["tm_edge"], d["resale_edge"] = d.worth / d.fee - 1, d.tm / d.fee, d.resale / d.fee
    out = {"signings": len(d), "clubs": int(d.club_id.nunique())}
    for x in ("edge", "tm_edge", "resale_edge"):
        out[x] = {"money_back": rank_link(d, x, "score", rng), "minutes": rank_link(d, x, "play", rng)}
    same = d[d.tm.notna()]
    out["same_deals"] = {x: rank_link(same, x, "score", rng) for x in ("edge", "tm_edge", "resale_edge")}
    d["third"] = pd.qcut(d.edge.rank(), 3, labels=["dear", "middle", "cheap"])
    out["thirds"] = {k: {"n": len(g), "beat_peers_pct": round(100 * g.score.mean(), 1), "back_per_euro": round(g.back.sum() / g.cost.sum(), 2),
                         "minutes_vs_peers_pct": round(100 * g.play.mean(), 1), "median_fee_m": round(g.fee.median(), 1)} for k, g in d.groupby("third", observed=True)}
    out["share_worth_the_fee_pct"] = round(100 * float((d.worth >= d.fee).mean()), 1)
    out["totals_m"] = {k: round(float(d[k].sum())) for k in ("fee", "results", "wages", "resale", "worth")} | {"really_back": round(float(d.back.sum() / 1e6))}
    (ROOT / "results" / "worth_test.json").write_text(json.dumps(out, indent=1))
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
