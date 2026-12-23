"""Investing in players: a fund backtest, club trading records and the step up from smaller leagues.

Fund rules, fixed before the first run:
  each summer from 2019, take players under 24 priced EUR 2m to 30m by Transfermarkt,
  buy the 20 the model rates furthest above their price, equal money in each,
  and sell everything a year later at Transfermarkt's price. A player with no
  later price counts as a total loss. The benchmark is 20 random players from the same pool.
"""
from pathlib import Path
import json

import numpy as np
import pandas as pd
import statsmodels.formula.api as smf

from econometrics import BASE, fit, load, pct
from models import con

ROOT = Path(__file__).resolve().parent.parent
PICKS, DRAWS = 20, 5000


def fund(c):
    h = pd.read_csv(ROOT / "data" / "player_history.csv")
    v = c.execute("""SELECT f.player_id, f.season, v.value_eur AS next_value FROM player_value_features f
                     ASOF JOIN valuations v ON v.player_id = f.player_id AND v.valued_on <= (f.season_end + INTERVAL 1 YEAR)::DATE
                     WHERE v.valued_on > f.valued_on""").df()
    h = h[h.season.between(2019, 2024)].merge(v, on=["player_id", "season"], how="left")
    h["mult"] = (h.next_value / h.value_eur).fillna(0)
    pool = h[(h.age < 24) & h.value_eur.between(2e6, 30e6)]
    pc = lambda x: round(100 * (float(x) - 1), 1)
    rng, years, sims, picks = np.random.default_rng(7), [], np.zeros(DRAWS), []
    for s, g in pool.groupby("season"):
        top, r = g.nlargest(PICKS, "gap"), g.mult.to_numpy()
        draw = np.array([r[rng.choice(len(r), PICKS, replace=False)].mean() for _ in range(DRAWS)])
        sims += draw
        picks.append(top.mult.mean())
        years.append({"bought": int(s) + 1, "pool": len(g), "model_pct": pc(top.mult.mean()), "pool_pct": pc(r.mean()),
                      "random_p5": pc(np.quantile(draw, .05)), "random_p95": pc(np.quantile(draw, .95)),
                      "beats_random_pct": round(100 * float((draw < top.mult.mean()).mean()), 1),
                      "model_median_pct": pc(top.mult.median()), "pool_median_pct": pc(np.median(r)), "winners": int((top.mult > 1).sum()),
                      "picks": [{"name": n, "from": round(a / 1e6, 1), "to": None if np.isnan(b) else round(b / 1e6, 1)}
                                for n, a, b in top.sort_values("mult", ascending=False)[["name", "value_eur", "next_value"]].itertuples(index=False)]})
    # Does the result depend on the rules I happened to choose? Average yearly return, model vs pool.
    alt = {}
    for label, (n, a, lo, hi) in {"10 picks": (10, 24, 2, 30), "40 picks": (40, 24, 2, 30), "Under 22 only": (20, 22, 2, 30), "Any age": (20, 99, 2, 30), "Price €5m to €50m": (20, 24, 5, 50)}.items():
        P = h[(h.age < a) & h.value_eur.between(lo * 1e6, hi * 1e6)].groupby("season")
        alt[label] = {"model_pct": pc(np.mean([g.nlargest(n, "gap").mult.mean() for _, g in P])), "pool_pct": pc(np.mean([g.mult.mean() for _, g in P]))}
    return {"years": years, "avg_model_pct": pc(np.mean(picks)), "avg_pool_pct": round(float(np.mean([y["pool_pct"] for y in years])), 1),
            "beats_random_overall_pct": round(100 * float((sims / len(years) < np.mean(picks)).mean()), 1), "sensitivity": alt}


def resale_check(c):
    """Were the gains real money? Use actual fees one to two years later, not Transfermarkt's later price."""
    h = pd.read_csv(ROOT / "data" / "player_history.csv")
    h = h[h.season.between(2019, 2024) & (h.age < 24) & h.value_eur.between(2e6, 30e6)]
    t = c.execute("SELECT player_id, transfer_date, fee_eur FROM transfers WHERE move_type = 'paid'").df()
    m = h.merge(t, on="player_id")
    days = (m.transfer_date - pd.to_datetime((m.season + 1).astype(str) + "-06-30")).dt.days
    m = m[days.between(300, 800)].sort_values("transfer_date").drop_duplicates(["player_id", "season"])
    m["ln_gain"], m["ln_value"] = np.log(m.fee_eur / m.value_eur), np.log(m.value_eur)
    r = smf.ols("ln_gain ~ gap + ln_value + age + C(season)", m).fit(cov_type="cluster", cov_kwds={"groups": pd.factorize(m.player_id)[0]})
    lo, hi = r.conf_int().loc["gap"]
    f = m.groupby(pd.qcut(m.gap, 3, labels=["low", "middle", "high"]), observed=True).ln_gain.median()
    return {"sales": len(m), "coef": round(float(r.params["gap"]), 2), "lo": round(float(lo), 2), "hi": round(float(hi), 2),
            "median_fee_gain_by_gap_third_pct": {k: round(100 * (float(np.exp(x)) - 1), 1) for k, x in f.items()}}


def price_check(c):
    """Could you really have bought at Transfermarkt's price?

    Take players sold for a fee in the summer right after the model priced them. If the
    gap shows up in the real fee, sellers already knew, and the bargain was partly on paper.
    """
    h = pd.read_csv(ROOT / "data" / "player_history.csv")
    t = c.execute("""SELECT player_id, season - 1 AS season, fee_eur, to_league, season AS s FROM paid_transfers
                     WHERE season >= 2020 AND month(transfer_date) IN (6, 7, 8, 9)
                     QUALIFY row_number() OVER (PARTITION BY player_id, season ORDER BY transfer_date) = 1""").df()
    m = t.merge(h, on=["player_id", "season"])
    m["ln_markup"], m["ln_value"] = np.log(m.fee_eur / m.value_eur), np.log(m.value_eur)
    r = smf.ols("ln_markup ~ gap + ln_value + age + C(season) + C(to_league)", m).fit(cov_type="HC1")
    lo, hi = r.conf_int().loc["gap"]
    return {"deals": len(m), "share_of_gap_in_real_fee": round(float(r.params["gap"]), 2), "lo": round(float(lo), 2), "hi": round(float(hi), 2),
            "typical_markup_by_gap_fifth_pct": [round(100 * float(np.exp(g.ln_markup.median()) - 1), 1) for _, g in m.groupby(pd.qcut(m.gap, 5, labels=False))]}


def trading(c):
    d = c.execute("SELECT * FROM signing_outcomes").df()
    g = d.groupby("club_id")
    a = g.agg(club=("club", "last"), league=("league_id", "last"), signings=("cost", "size"), cost=("cost", "sum"), back=("outcome_eur", "sum"),
              sold=("status", lambda s: int((s == "sold").sum())), free=("status", lambda s: int((s == "left for free").sum())))
    a["cash"] = d[d.status == "sold"].groupby("club_id").outcome_eur.sum()
    a = a[a.signings >= 8].fillna({"cash": 0})
    out = [{"club": r.club, "league": r.league, "signings": int(r.signings), "cost_m": round(r.cost / 1e6, 1), "back_m": round(r.back / 1e6, 1),
            "cash_m": round(r.cash / 1e6, 1), "sold": int(r.sold), "free": int(r.free), "multiple": round(r.back / r.cost, 2)} for r in a.itertuples()]
    lg = d.groupby("league_id").agg(cost=("cost", "sum"), back=("outcome_eur", "sum"), n=("cost", "size"))
    return sorted(out, key=lambda r: -r["multiple"]), {k: {"signings": int(r.n), "multiple": round(r.back / r.cost, 2)} for k, r in lg.iterrows()}, d.status.value_counts().to_dict()


def cash_back(c):
    """Real money returned per EUR 1 spent, signings 2013/14 to 2020/21. No Transfermarkt prices involved."""
    d = c.execute("SELECT * FROM signing_cash").df()
    gone, rng, out = d[d.status != "still there or unknown"], np.random.default_rng(7), {}
    for k, g in gone.groupby("league_id"):
        club = g.groupby("club_id")[["cost", "cash_back"]].sum().to_numpy()   # resample whole clubs: their deals are related
        boot = [(lambda x: x[:, 1].sum() / x[:, 0].sum())(club[rng.integers(0, len(club), len(club))]) for _ in range(2000)]
        out[k] = {"signings": len(g), "cost_m": round(g.cost.sum() / 1e6), "back_m": round(g.cash_back.sum() / 1e6), "per_euro": round(g.cash_back.sum() / g.cost.sum(), 2),
                  "lo": round(float(np.quantile(boot, .025)), 2), "hi": round(float(np.quantile(boot, .975)), 2),
                  "sold_pct": round(100 * float((g.status == "sold").mean()), 1), "made_profit_pct": round(100 * float((g.cash_back > g.cost).mean()), 1)}
    young = {}
    for label, (a, b) in {"under 21": (0, 21), "21 to 23": (21, 24), "24 to 26": (24, 27), "27 to 29": (27, 30), "30 or older": (30, 50)}.items():
        g = gone[(gone.age >= a) & (gone.age < b)]
        young[label] = {"signings": len(g), "per_euro": round(g.cash_back.sum() / g.cost.sum(), 2), "sold_pct": round(100 * float((g.status == "sold").mean()), 1)}
    return {"by_league": out, "by_age": young, "still_there_or_unknown_pct": round(100 * float((d.status == "still there or unknown").mean()), 1), "signings": len(gone)}


def tm_follows_fee(c):
    """After a deal, how far does Transfermarkt's price move toward the fee that was paid?"""
    d = c.execute("""SELECT f.to_club_id, f.season, f.age, f.fee_eur, f.pre_value_eur, v.value_eur AS after, v.valued_on - f.transfer_date AS wait
                     FROM transfer_features f ASOF JOIN valuations v ON v.player_id = f.player_id AND v.valued_on > f.transfer_date
                     WHERE f.pre_value_eur IS NOT NULL AND f.age IS NOT NULL""").df()
    d = d[d.wait <= 200]
    d["jump"], d["over"] = np.log(d.after / d.pre_value_eur), np.log(d.fee_eur / d.pre_value_eur)
    m = fit("jump ~ over + age + C(season)", d)
    lo, hi = m.conf_int().loc["over"]
    return {"deals": len(d), "share_of_gap_closed_pct": round(100 * m.params["over"], 1), "lo": round(100 * lo, 1), "hi": round(100 * hi, 1)}


def step_up():
    d = load()
    f = d[d.from_league.isin(["NL1", "PO1", "BE1"])].copy()
    f["to_big5"] = f.to_league.isin(["GB1", "ES1", "IT1", "L1", "FR1"]).astype(int)
    f["to_pl"] = (f.to_league == "GB1").astype(int)
    base = BASE.replace("cr(age, df=3, constraints='center') * C(position)", "cr(age, df=3, constraints='center') + C(position)")
    out = {"big5_vs_local_buyer": pct(fit(f"ln_fee ~ {base} + to_big5", f), "to_big5"),
           "big5_vs_local_buyer_same_value": pct(fit(f"ln_fee ~ {base} + ln_val + to_big5", f), "to_big5")}
    b = f[f.to_big5 == 1].copy()
    b["por"], b["bel"] = (b.from_league == "PO1").astype(int), (b.from_league == "BE1").astype(int)
    base2 = base.replace("C(from_league) + ", "")
    m = fit(f"ln_fee ~ {base2} + ln_val + to_pl + por + bel", b)
    out["portugal_vs_netherlands_same_value"], out["belgium_vs_netherlands_same_value"] = pct(m, "por"), pct(m, "bel")
    return out


if __name__ == "__main__":
    c = con()
    clubs, leagues, status = trading(c)
    flows = c.execute("SELECT * FROM league_flows ORDER BY eur DESC").df()
    out = {"cash_back": cash_back(c), "tm_follows_fee": tm_follows_fee(c), "price_check": price_check(c), "resale_check": resale_check(c), "fund": fund(c), "trading_by_league": leagues, "trading_status": status, "trading": clubs, "step_up": step_up(),
           "flows": [{"from": r.from_league, "to": r.to_league, "deals": int(r.deals), "eur_m": round(r.eur / 1e6, 1)} for r in flows.itertuples()]}
    (ROOT / "results" / "market.json").write_text(json.dumps(out, indent=1, ensure_ascii=False))
    f = out["fund"]
    print("fund: picks", f["avg_model_pct"], "pool", f["avg_pool_pct"], "beats random", f["beats_random_overall_pct"], f["sensitivity"])
    for y in f["years"]:
        print({k: v for k, v in y.items() if k != "picks"})
    print(json.dumps(out["cash_back"]), out["tm_follows_fee"], out["trading_by_league"], out["trading_status"], sep="\n")
    print(out["price_check"], out["resale_check"], out["step_up"], sep="\n")
