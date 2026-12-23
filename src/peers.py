"""Judge a signing against similar signings by other clubs.

Peers: bought by a different club in the same kind of league, within a season or two, of similar
age and price. `score` is the share of peers a signing beat on money back per euro paid (0 to 1, luck
alone gives 0.5 on average). `play` is the same for minutes played in the first two years.
"""
import numpy as np

GROUP = {"GB1": "pl", "ES1": "big", "IT1": "big", "L1": "big", "FR1": "big", "NL1": "small", "PO1": "small", "BE1": "small"}
STEPS = [(1, 1.5, 1.6), (1, 2.0, 2.0), (2, 2.5, 2.5), (2, 3.5, 4.0)]   # widen the search until 15 peers are found
MIN_PEERS = 15


def beaten(own, others):
    """Share of the others that did worse; a tie counts as half."""
    return np.mean(others < own) + 0.5 * np.mean(others == own)


def add_scores(d):
    d = d.reset_index(drop=True)
    d["group"], d["ratio"] = d.league_id.map(GROUP), d.back / d.cost
    g, s, a, c, k, r = d.group.to_numpy(), d.season.to_numpy(), d.age.to_numpy(), np.log(d.cost.to_numpy()), d.club_id.to_numpy(), d.ratio.to_numpy()
    score, expected, peers = np.full(len(d), np.nan), np.full(len(d), np.nan), []
    for i in range(len(d)):
        for ds, da, dc in STEPS:
            j = np.flatnonzero((g == g[i]) & (k != k[i]) & (np.abs(s - s[i]) <= ds) & (np.abs(a - a[i]) <= da) & (np.abs(c - c[i]) <= np.log(dc)))
            if len(j) >= MIN_PEERS:
                break
        peers.append(j)
        if len(j) >= MIN_PEERS:
            score[i] = beaten(r[i], r[j])
            expected[i] = np.sum(np.exp(c[j]) * r[j]) / np.sum(np.exp(c[j]))
    d["score"], d["expected"] = score, expected
    if "minutes" in d:      # playing time against the same peers
        m = d.minutes.to_numpy(float)
        d["play"] = [beaten(m[i], m[j][~np.isnan(m[j])]) if np.isfinite(score[i]) and np.isfinite(m[i]) and (~np.isnan(m[j])).sum() >= MIN_PEERS else np.nan for i, j in enumerate(peers)]
    return d, peers
