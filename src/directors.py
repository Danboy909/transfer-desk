"""Grade the people who ran recruitment, and ask how much of the grade is luck.

The list and the rules were committed before any result was computed (data/ref/README.md).
Every signing is compared with 15 or more similar signings by other clubs (peers.py). Luck is
simulated by swapping each signing for a random one of its own peers, thousands of times.
The published estimate is pulled towards average, by as much as the noise in it calls for.

Two things were added after the first results. The money score says nothing about football, so
playing time is graded the same way. And a check with made-up directors (random clubs, random
years) passed the luck test more often than it should, so everyone is also compared with
random stretches of the same length at other clubs, which is the harder test.
"""
from pathlib import Path
import json

import numpy as np
import pandas as pd
from scipy.stats import norm

from econometrics import BASE, fit, load
from models import con
from peers import add_scores

ROOT = Path(__file__).resolve().parent.parent
MIN_SIGNINGS, MIN_SUMMERS, SIMS, FIRST, LAST = 8, 2, 4000, 2013, 2024
FLOOR = 0.5e6       # the smallest deals are left out: fees that small are often estimates


def signings():
    c = con()
    d = c.execute(f"SELECT * FROM signing_value WHERE cost >= {FLOOR}").df()
    c.close()
    d, peers = add_scores(d)
    d["surplus"] = d.back - d.cost * d.expected
    return d, peers


def summers(start, end):
    return sum(pd.Timestamp(y, 7, 1) >= start and pd.Timestamp(y, 8, 31) <= end for y in range(FIRST, LAST + 1))


def spells():
    s = pd.read_csv(ROOT / "data" / "ref" / "directors.csv", parse_dates=["start", "end"])
    s["to"] = s.end.fillna(pd.Timestamp(2100, 1, 1))
    s["summers"] = [summers(max(a, pd.Timestamp(FIRST, 7, 1)), b) for a, b in zip(s.start, s.to)]
    return s


def in_spell(d, s):
    return ((d.club_id == s.club_id) & (d.transfer_date >= s.start) & (d.transfer_date <= s.to) & d.score.notna()).to_numpy()


def simulate(d, peers, rng, score="score", value="ratio"):
    """scores[sim, signing]: how well a random peer would have scored in that signing's place."""
    out = np.full((SIMS, len(d)), np.nan, dtype=np.float32)
    r, have = d[value].to_numpy(float), d[score].notna().to_numpy()
    for i, j in enumerate(peers):
        if have[i]:
            x = r[j][~np.isnan(r[j])]
            rank = (np.searchsorted(np.sort(x), x, "left") + np.searchsorted(np.sort(x), x, "right")) / 2 / len(x)
            out[:, i] = rng.choice(rank, SIMS)
    return out


def true_spread(d, luck, score="score", min_n=15):
    """How much clubs really differ, after taking out the spread that luck alone creates."""
    idx = [np.flatnonzero((d.club_id == k) & d[score].notna()) for k in d.club_id.unique()]
    idx = [i for i in idx if len(i) >= min_n]
    seen = np.std([d[score].to_numpy()[i].mean() for i in idx])
    alone = np.median(np.std(np.stack([luck[:, i].mean(1) for i in idx]), axis=0))
    return {"clubs": len(idx), "seen": round(float(seen), 3), "luck": round(float(alone), 3), "true": round(float(np.sqrt(max(seen**2 - alone**2, 0))), 3)}


def corr(a, b, rng):
    r = np.corrcoef(a, b)[0, 1]
    pairs = np.column_stack([a, b])
    boot = [np.corrcoef(*pairs[rng.integers(0, len(a), len(a))].T)[0, 1] for _ in range(2000)]
    lo, hi = np.nanpercentile(boot, [2.5, 97.5])
    return {"r": round(float(r), 2), "lo": round(float(lo), 2), "hi": round(float(hi), 2), "n": len(a)}


def persistence(d, rng, min_n=6):
    """Do clubs that bought well keep buying well?"""
    x = d[d.score.notna()]
    def split(a, b):
        m = pd.concat([x[a].groupby("club_id").score.agg(["mean", "size"]), x[b].groupby("club_id").score.agg(["mean", "size"])], axis=1, keys=["a", "b"]).dropna()
        m = m[(m[("a", "size")] >= min_n) & (m[("b", "size")] >= min_n)]
        return m[("a", "mean")], m[("b", "mean")]
    a, b = split(x.season <= 2018, x.season.between(2019, 2021))
    out = {"next_three_years": corr(a, b, rng)}
    a, b = split(x.season <= 2018, x.season >= 2019)
    out["all_later_years"] = corr(a, b, rng)
    top = a >= a.quantile(.75)
    out["top_quarter_later"] = round(float(b[top].mean()), 3)
    a, b = split(x.season % 2 == 1, x.season % 2 == 0)
    out["odd_even"] = corr(a, b, rng)
    return out


def price_paid():
    """Gap between the fee and the going rate for that kind of player, buyer league and season."""
    d = load()
    m = fit(f"ln_fee ~ {BASE} + ln_val + C(to_league)", d)
    return pd.Series(m.resid.to_numpy(), index=d.transfer_id)


def stretches(d, lengths, rng, sims, not_clubs=()):
    """Mean score of made-up directors: for each spell, a random run of as many signings in a row at a random club."""
    x = d[d.score.notna() & ~d.club_id.isin(not_clubs)].sort_values(["club_id", "transfer_date", "transfer_id"])
    s, total = x.score.to_numpy(), np.zeros(sims)
    first = np.flatnonzero(np.r_[True, np.diff(x.club_id.to_numpy()) != 0])
    size = np.diff(np.r_[first, len(x)])
    run = np.r_[0, np.cumsum(s)]
    for n in lengths:
        starts = np.concatenate([np.arange(f, f + k - n + 1) for f, k in zip(first, size) if k >= n])
        a = rng.choice(starts, sims)
        total += run[a + n] - run[a]
    return total / sum(lengths)


def group_test(d, luck, people, rng, keep=None):
    """Do these people differ more than luck, and more than random stretches at random clubs?"""
    if keep is not None:
        ok = keep.to_numpy()
        people, d = [[i[ok[i]] for i in spell] for spell in people], d.assign(score=d.score.where(keep))
        people = [[i for i in spell if len(i)] for spell in people]
    people = [spell for spell in people if sum(map(len, spell)) >= MIN_SIGNINGS]
    ids, s = [np.concatenate(spell) for spell in people], d.score.to_numpy()
    means = np.array([s[i].mean() for i in ids])
    by_luck = np.stack([luck[:, i].mean(1) for i in ids]).std(0)
    fake = np.stack([stretches(d, [len(i) for i in spell], rng, SIMS) for spell in people])
    return {"people": len(ids), "seen": round(float(means.std()), 3), "luck": round(float(np.median(by_luck)), 3), "p_luck": round(float(max((by_luck >= means.std()).mean(), 1 / SIMS)), 4),
            "stretches": round(float(np.median(fake.std(0))), 3), "p_stretches": round(float((fake.std(0) >= means.std()).mean()), 3),
            "best": round(float(means.max()), 3), "best_of_fakes": round(float(np.median(fake.max(0))), 3), "p_best": round(float((fake.max(0) >= means.max()).mean()), 3),
            "average": round(float(means.mean()), 3), "average_of_fakes": round(float(fake.mean()), 3), "p_average": round(float(max((fake.mean(0) >= means.mean()).mean(), 1 / SIMS)), 4),
            "example": sorted(round(float(v), 3) for v in fake[:, np.argmin(np.abs(fake.std(0) - np.median(fake.std(0))) + np.abs(fake.mean(0) - fake.mean()))])}   # one ordinary draw, to show next to the real people


def same_clubs(d, idx, rng, min_n=8):
    """The same clubs, with and without these people. Each club counts once, so this is about the person, not the club."""
    during = np.zeros(len(d), bool)
    during[idx] = True
    x = d.assign(during=during)[d.score.notna() & d.club_id.isin(d.club_id.iloc[idx])]
    g = x.groupby(["club_id", "during"]).score.agg(["mean", "size"]).unstack()
    g = g[(g["size"] >= min_n).all(axis=1)]["mean"]
    gap = (g[True] - g[False]).to_numpy()
    lo, hi = np.quantile([rng.choice(gap, len(gap)).mean() for _ in range(4000)], [.025, .975])
    cost, own = x[x.during].cost, x[x.during]
    return {"clubs": len(g), "with": round(float(g[True].mean()), 3), "without": round(float(g[False].mean()), 3), "gap": round(float(gap.mean()), 3), "lo": round(float(lo), 3), "hi": round(float(hi), 3),
            "signings": len(own), "spent_m": round(cost.sum() / 1e6), "back_m": round(own.back.sum() / 1e6), "similar_m": round((cost * own.expected).sum() / 1e6)}


def shrink(x, luck, true_sd):
    noise = float(luck.std())
    keep = true_sd**2 / (true_sd**2 + noise**2)
    est, sd = 0.5 + keep * (x - 0.5), np.sqrt(keep) * noise
    return round(est, 3), round(est - 1.96 * sd, 3), round(est + 1.96 * sd, 3), est, sd


def best_worst(x):
    f = lambda r: {"player": r.player, "season": int(r.season), "cost": round(r.cost / 1e6, 1), "back": round(r.back / 1e6, 1), "status": r.status}
    s = x.sort_values("surplus")
    return {"best": [f(r) for r in s.iloc[::-1].head(3).itertuples()], "worst": [f(r) for r in s.head(3).itertuples()]}


def grade(name, idx, d, lucks, spreads, overpay, rng):
    i = np.unique(np.concatenate(idx))
    x, sim = d.iloc[i], lucks["score"][:, i].mean(1)
    score = float(x.score.mean())
    est, lo, hi, e, sd = shrink(score, sim, spreads["score"]["true"])
    j = i[d.play.notna().to_numpy()[i]]
    play_sim, play = lucks["play"][:, j].mean(1), float(d.play.to_numpy()[j].mean())
    play_est, play_lo, play_hi, *_ = shrink(play, play_sim, spreads["play"]["true"])
    random = stretches(d, [len(k) for k in idx], rng, SIMS, set(x.club_id))
    paid = overpay.reindex(x.transfer_id).dropna()
    half = 1.96 * paid.std() / np.sqrt(len(paid)) if len(paid) >= 8 else 0
    pc = lambda v: round(100 * float(np.expm1(v)), 1)
    two_sided = lambda s, v: round(float(max(1 / SIMS, min(1, 2 * min((s >= v).mean(), (s <= v).mean())))), 4)
    return {"name": name, "signings": len(x), "score": round(score, 3), "est": est, "lo": lo, "hi": hi, "above_avg": round(float(norm.cdf((e - 0.5) / sd)), 2),
            "luck_lo": round(float(np.quantile(sim, .025)), 3), "luck_hi": round(float(np.quantile(sim, .975)), 3), "p": two_sided(sim, score),
            "beats_stretches": round(float((random < score).mean()), 3), "p_stretches": two_sided(random, score),
            "play": round(play, 3), "play_est": play_est, "play_lo": play_lo, "play_hi": play_hi, "play_p": two_sided(play_sim, play), "play_n": len(j),
            "spent_m": round(x.cost.sum() / 1e6), "back_m": round(x.back.sum() / 1e6), "similar_m": round((x.cost * x.expected).sum() / 1e6),
            "paid": {"pct": pc(paid.mean()), "lo": pc(paid.mean() - half), "hi": pc(paid.mean() + half), "n": len(paid)} if len(paid) >= 8 else None, **best_worst(x)}


def holm(ps):
    order, out, run = np.argsort(ps), np.zeros(len(ps)), 0
    for k, i in enumerate(order):
        run = max(run, min(1, (len(ps) - k) * ps[i]))
        out[i] = run
    return out


def main():
    rng = np.random.default_rng(11)
    d, peers = signings()
    lucks = {"score": simulate(d, peers, rng), "play": simulate(d, peers, rng, "play", "minutes")}
    spreads = {k: true_spread(d, v, k) for k, v in lucks.items()}
    overpay = price_paid()
    sp = spells()
    sp["idx"] = [np.flatnonzero(in_spell(d, s)) for s in sp.itertuples()]
    sp["ok"] = (sp.summers >= MIN_SUMMERS) & (sp.idx.map(len) >= MIN_SIGNINGS)
    people, rows = [], []
    for name, g in sp[sp.ok].groupby("director", sort=False):
        people.append({**grade(name, g.idx.to_list(), d, lucks, spreads, overpay, rng), "clubs": list(dict.fromkeys(g.club))})
        rows += [{**grade(name, [s.idx], d, lucks, spreads, overpay, rng), "club": s.club, "from": s.start.year, "to": None if pd.isna(s.end) else s.end.year} for s in g.itertuples()]
    for key in ("p", "p_stretches", "play_p"):
        for r, q in zip(people, holm(np.array([p[key] for p in people]))):
            r[key + "_holm"] = round(float(q), 3)
    people.sort(key=lambda r: -r["est"])

    group_by = [g.idx.to_list() for _, g in sp[sp.ok].groupby("director", sort=False)]
    group = group_test(d, lucks["score"], group_by, rng)
    clubs = same_clubs(d, np.unique(np.concatenate([i for spell in group_by for i in spell])), rng)
    checks = {"signings up to 2020/21 only, when nearly all have been sold or left": group_test(d, lucks["score"], group_by, rng, d.season <= 2020),
              "deals of €3m or more": group_test(d, lucks["score"], group_by, rng, d.cost >= 3e6)}

    # Does a grade follow someone to a new club?
    moves = []
    for name, g in pd.DataFrame(rows).groupby("name", sort=False):
        g = g.sort_values("from").drop_duplicates("club")
        moves += [{"name": name, "a": a.club, "b": b.club, "before": a.score, "after": b.score, "play_before": a.play, "play_after": b.play} for a, b in zip(g.iloc[:-1].itertuples(), g.iloc[1:].itertuples())]
    travel = {k: corr(np.array([m[a] for m in moves]), np.array([m[b] for m in moves]), rng) for k, a, b in [("money", "before", "after"), ("play", "play_before", "play_after")]}

    out = {"signings": int(d.score.notna().sum()), "spread": spreads, "persistence": persistence(d, rng), "play_persistence": persistence(d.drop(columns="score").rename(columns={"play": "score"}), rng),
           "group": group, "group_checks": checks, "same_clubs": clubs, "people": people, "spells": rows, "moves": moves, "travel": travel, "left_out": [f"{s.director} ({s.club})" for s in sp[~sp.ok].itertuples()], "floor_m": FLOOR / 1e6}
    (ROOT / "results" / "directors.json").write_text(json.dumps(out, indent=1, ensure_ascii=False))
    print({k: out[k] for k in ("signings", "spread", "group", "same_clubs", "group_checks", "travel", "left_out", "play_persistence")}); print(out["persistence"])
    for r in people:
        print(f"{r['name']:20}{r['signings']:4} money {r['score']:.2f} est {r['est']:.2f} [{r['lo']:.2f},{r['hi']:.2f}] p{r['p']:.3f}/{r['p_holm']:.2f} beats {r['beats_stretches']:.3f}/{r['p_stretches_holm']:.2f} | play {r['play']:.2f} est {r['play_est']:.2f} [{r['play_lo']:.2f},{r['play_hi']:.2f}] p{r['play_p']:.3f}/{r['play_p_holm']:.2f} | {r['spent_m']} {r['back_m']} {r['similar_m']} {r['paid']} {'/'.join(r['clubs'])}")


if __name__ == "__main__":
    main()
