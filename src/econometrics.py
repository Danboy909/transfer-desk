"""Stage 2: test the three questions with regressions on ln(fee).

Main specification:
  ln(fee) ~ age spline x position + ln(minutes) + goals+assists per 90 x position
          + European minutes + selling club points per game + selling league
          + season + winter window + years left on the contract
Everything but the contract was fixed before any result was seen. The contract was added
in a later rebuild, once a source for it was found; results without it are reported too.
Standard errors are clustered by buying club, because one club's deals are not
independent of each other. A coefficient b on ln(fee) means a (exp(b) - 1) x 100% change.
"""
from pathlib import Path
import json

import duckdb
import numpy as np
import pandas as pd
import patsy
import statsmodels.api as sm
import statsmodels.formula.api as smf

ROOT = Path(__file__).resolve().parent.parent
# Goalkeepers have no meaningful goal output, so output slopes exist for outfielders only.
AGE = "cr(age, df=3, constraints='center') * C(position)"
PLAIN = (AGE + " + ln_min + ga_att + ga_mid + ga_def + europe_k "
        "+ seller_ppg + ppg_missing + C(from_league) + C(season) + winter")
CONTRACT = "C(contract, Treatment('final year'))"
BASE = f"{PLAIN} + {CONTRACT}"
BIG4 = ["ES1", "IT1", "L1", "FR1"]


def load(where="in_model_sample"):
    con = duckdb.connect(str(ROOT / "data" / "transfers.duckdb"), read_only=True)
    d = con.execute(f"SELECT * FROM transfer_features WHERE {where} AND pre_value_eur IS NOT NULL").df()
    con.close()
    d["ln_fee"], d["ln_val"], d["ln_min"] = np.log(d.fee_eur), np.log(d.pre_value_eur), np.log(d.minutes_365)
    d["europe_k"], d["winter"] = d.europe_minutes_365 / 1000, d.is_winter.astype(int)
    d["ppg_missing"] = d.seller_ppg.isna().astype(int)
    d["seller_ppg"] = d.seller_ppg.astype(float).fillna(d.seller_ppg.median())
    for col, pos in [("ga_att", "Attack"), ("ga_mid", "Midfield"), ("ga_def", "Defender")]:
        d[col] = d.ga_per90_365.where(d.position == pos, 0.0).astype(float)
    # 1.05 years, not 1: a deal on 28 June is still a deal for a player with a year left
    d["contract"] = pd.cut(d.years_left, [0, 1.05, 2.05, 3.05, 12], labels=["final year", "1 to 2", "2 to 3", "over 3"]).astype(object).where(d.years_left.notna(), "unknown")
    d["homegrown"], d["english"] = (d.is_homegrown == True).fillna(False).astype(int), d.is_english.fillna(False).astype(int)  # noqa: E712
    return d


def fit(formula, d, cluster="to_club_id"):
    return smf.ols(formula, d).fit(cov_type="cluster", cov_kwds={"groups": pd.factorize(d[cluster])[0]})


def pct(m, term):
    lo, hi = m.conf_int().loc[term]
    f = lambda b: round(100 * (np.exp(b) - 1), 1)
    return {"pct": f(m.params[term]), "lo": f(lo), "hi": f(hi), "p": round(float(m.pvalues[term]), 4), "n": int(m.nobs)}


def q1(d, out):
    es = "C(to_league, Treatment('GB1'))[T.ES1]"
    lg = "C(to_league, Treatment('GB1'))"
    m = fit(f"ln_fee ~ {BASE} + {lg}", d)
    out["q1_main_all_leagues_vs_pl"] = {k: pct(m, f"{lg}[T.{k}]") for k in ["ES1", "IT1", "L1", "FR1", "NL1", "PO1", "BE1"]}
    checks = {
        "raw gap": (f"ln_fee ~ {lg}", d),
        "main: same fundamentals": (f"ln_fee ~ {BASE} + {lg}", d),
        "same prior market value too": (f"ln_fee ~ {BASE} + ln_val + {lg}", d),
        "contract not included": (f"ln_fee ~ {PLAIN} + {lg}", d),
        "known contracts only": (f"ln_fee ~ {BASE} + {lg}", d[d.contract != "unknown"]),
        "same EA rating and potential too": (f"ln_fee ~ {BASE} + ea_overall + ea_potential + {lg}", d[d.ea_potential.notna()]),
        "2021/22 onwards only": (f"ln_fee ~ {BASE} + {lg}", d[d.season >= 2021]),
        "without the 5% biggest deals": (f"ln_fee ~ {BASE} + {lg}", d[d.fee_eur < d.fee_eur.quantile(.95)]),
        "without Real, Barca, Atletico": (f"ln_fee ~ {BASE} + {lg}", d[~d.to_club_id.isin([418, 131, 13])]),
        "bought from other leagues only": (f"ln_fee ~ {BASE} + {lg}", d[~d.from_league.isin(["GB1", "ES1"])]),
    }
    out["q1_spain_vs_england"] = {k: pct(fit(f, x), es) for k, (f, x) in checks.items()}
    out["q1_same_player"] = same_player()
    # Has the gap grown? The other four big leagues together against England, in four periods.
    out["q1_big4_gap_by_period"] = []
    for a, b in [(2013, 2015), (2016, 2018), (2019, 2021), (2022, 2025)]:
        x = d[d.season.between(a, b)].assign(buyer=lambda z: np.where(z.to_league.isin(BIG4), "big4", z.to_league))
        r = pct(fit(f"ln_fee ~ {BASE} + C(buyer, Treatment('GB1'))", x), "C(buyer, Treatment('GB1'))[T.big4]")
        out["q1_big4_gap_by_period"].append({"from": a, "to": b, **r})

    con = duckdb.connect(str(ROOT / "data" / "transfers.duckdb"), read_only=True)
    o = con.execute("SELECT transfer_id, months, later_value_eur FROM transfer_outcomes").df()
    con.close()
    out["q1_value_kept"] = {}
    for months in (12, 24):
        x = d.merge(o[o.months == months], on="transfer_id")
        x["ln_keep"], x["ln_growth"] = np.log(x.later_value_eur / x.fee_eur), np.log(x.later_value_eur / x.pre_value_eur)
        eligible = d[d.transfer_date + pd.DateOffset(months=months) <= pd.Timestamp("2026-06-12")]
        r = {"matched_share": round(len(x) / len(eligible), 3)}
        for L in ["GB1", "ES1", "IT1", "L1", "FR1", "NL1", "PO1", "BE1"]:
            g = x[x.to_league == L]
            r[L] = {"n": len(g), "median_value_per_euro": round(float((g.later_value_eur / g.fee_eur).median()), 2),
                    "pooled_value_per_euro": round(float(g.later_value_eur.sum() / g.fee_eur.sum()), 2),
                    "median_growth": round(float((g.later_value_eur / g.pre_value_eur).median()), 2)}
        r["ES1_vs_GB1_value_per_euro"] = pct(fit(f"ln_keep ~ {BASE} + {lg}", x), es)
        r["ES1_vs_GB1_player_growth"] = pct(fit(f"ln_growth ~ {BASE} + ln_val + {lg}", x), es)
        out["q1_value_kept"][str(months)] = r


def same_player():
    """Compare a player only with himself: what did different leagues pay for the same man?

    Uses everyone bought at least twice. Subtracting each player's own average removes
    anything fixed about him, seen or unseen. Age, season and contract are still controlled for.
    """
    d = load("season >= 2013 AND age IS NOT NULL")
    d = d[d.groupby("player_id").fee_eur.transform("size") > 1]
    who = pd.factorize(d.player_id)[0]
    out = {"players": int(who.max() + 1), "deals": len(d)}
    for name, extra in {"same player": "", "same player, same market value": " + ln_val"}.items():
        X = patsy.dmatrix(f"cr(age, df=3) + C(season) + {CONTRACT} + winter + C(to_league, Treatment('GB1')){extra}", d, return_type="dataframe")
        X = X - X.groupby(who).transform("mean")
        y = d.ln_fee - d.ln_fee.groupby(who).transform("mean")
        X = X.loc[:, X.std() > 1e-9]
        X = X.drop(columns=[c for c in X if c.startswith("cr(age") and c.endswith("[2]")])   # the age terms sum to one
        m = sm.OLS(y, X).fit(cov_type="cluster", cov_kwds={"groups": who})
        scale = np.sqrt((len(d) - X.shape[1]) / (len(d) - X.shape[1] - who.max() - 1))   # degrees of freedom used by the player averages
        f = lambda b: round(100 * (np.exp(b) - 1), 1)
        out[name] = {}
        for k in BIG4:
            t = f"C(to_league, Treatment('GB1'))[T.{k}]"
            out[name][k] = {"pct": f(m.params[t]), "lo": f(m.params[t] - 1.96 * scale * m.bse[t]), "hi": f(m.params[t] + 1.96 * scale * m.bse[t])}
    return out


def contract(d, out):
    """What does each extra year of contract add to the fee?"""
    k = d[d.contract != "unknown"]
    out["contract_share_known"] = round(float((d.contract != "unknown").mean()), 3)
    out["contract_effect"] = {}
    for name, extra in {"same fundamentals": "", "same prior market value too": " + ln_val"}.items():
        m = fit(f"ln_fee ~ {BASE} + C(to_league){extra}", k)
        out["contract_effect"][name] = {c: {**pct(m, f"{CONTRACT}[T.{c}]"), "deals": int((k.contract == c).sum())} for c in ["1 to 2", "2 to 3", "over 3"]}
    a, b = fit(f"ln_fee ~ {PLAIN} + C(to_league)", k), fit(f"ln_fee ~ {BASE} + C(to_league)", k)
    out["contract_r2"] = {"without": round(a.rsquared, 3), "with": round(b.rsquared, 3)}


def ratings(d, out):
    """How much do EA's ratings add for each position? Share of fee differences explained (adjusted)."""
    k, out["rating_r2_by_position"] = d[d.ea_potential.notna()], {}
    basic = "cr(age, df=3) + ln_min + ga_per90_365 + europe_k + seller_ppg + ppg_missing + C(to_league) + C(season) + winter + C(contract)"
    for pos in ["Attack", "Midfield", "Defender", "Goalkeeper"]:
        x = k[(k.position == pos)]
        out["rating_r2_by_position"][pos] = {"n": len(x), "without": round(smf.ols(f"ln_fee ~ {basic}", x).fit().rsquared_adj, 3),
                                             "with": round(smf.ols(f"ln_fee ~ {basic} + ea_overall + ea_potential", x).fit().rsquared_adj, 3)}


def q2(d, out):
    m = fit(f"ln_fee ~ {BASE} + C(to_league)", d)
    flat = fit(f"ln_fee ~ {BASE.replace(AGE, 'C(position)')} + C(to_league)", d)
    out["q2_r2"] = {"with_age": round(m.rsquared, 3), "without_age": round(flat.rsquared, 3)}
    ages, curves = np.arange(18, 35), {}
    for pos in ["Attack", "Midfield", "Defender"]:
        ref = d[d.position == pos]
        g = pd.DataFrame({"age": ages, "position": pos})
        for c in ["ln_min", "ga_att", "ga_mid", "ga_def", "europe_k", "seller_ppg"]:
            g[c] = ref[c].median()
        g["contract"] = "1 to 2"
        g["ppg_missing"], g["winter"], g["season"], g["from_league"], g["to_league"] = 0, 0, 2024, "FR1", "GB1"
        # index to the fee at 24 for the same player profile; CI is for the difference from age 24
        X = np.asarray(patsy.build_design_matrices([m.model.data.model_spec], g)[0])
        D = X - X[list(ages).index(24)]
        se = np.sqrt(np.einsum("ij,jk,ik->i", D, np.asarray(m.cov_params()), D))
        diff = D @ m.params.to_numpy()
        curves[pos] = [{"age": int(a), "index": round(100 * float(np.exp(b)), 1), "lo": round(100 * float(np.exp(b - 1.96 * s)), 1),
                        "hi": round(100 * float(np.exp(b + 1.96 * s)), 1), "n": int((ref.age.round() == a).sum())} for a, b, s in zip(ages, diff, se)]
    out["q2_fee_by_age_index_24"] = curves
    con = duckdb.connect(str(ROOT / "data" / "transfers.duckdb"), read_only=True)
    v = con.execute("SELECT *, floor(age)::INT AS yr FROM value_change_by_age WHERE age BETWEEN 18 AND 36").df()
    con.close()
    v["chg"] = v.v1 / v.v0 - 1
    out["q2_value_change_next_year"] = [
        {"age": int(a), "n": int(g.chg.notna().sum()), "median_pct": round(100 * float(g.chg.median()), 1),
         "p25": round(100 * float(g.chg.quantile(.25)), 1), "p75": round(100 * float(g.chg.quantile(.75)), 1),
         "share_rising": round(100 * float((g.chg.dropna() > 0).mean()), 1), "missing_pct": round(100 * float(g.chg.isna().mean()), 1)}
        for a, g in v.groupby("yr") if len(g) > 50]


def q3(d, out):
    pl = d[d.to_league == "GB1"].copy()
    b = BASE.replace("C(from_league)", "from_pl + C(from_group)")
    for x in (pl,):   # few deals per league once we only look at PL buyers
        x["from_pl"] = (x.from_league == "GB1").astype(int)
        x["from_group"] = np.where(x.from_league.isin(["ES1", "IT1", "L1", "FR1", "GB1"]), "big5", "other")
    checks = {
        "raw gap": ("ln_fee ~ homegrown", pl), "main: same fundamentals": (f"ln_fee ~ {b} + homegrown", pl),
        "same prior market value too": (f"ln_fee ~ {b} + ln_val + homegrown", pl),
        "sold by another PL club only": (f"ln_fee ~ {b.replace('ppg_missing + from_pl + C(from_group) + ', '')} + homegrown", pl[pl.from_pl == 1]),
        "contract not included": (f"ln_fee ~ {b.replace(' + ' + CONTRACT, '')} + homegrown", pl),
        "official lists only": (f"ln_fee ~ {b} + homegrown", pl[pl.homegrown_is_official]),
        "2021/22 onwards only": (f"ln_fee ~ {b} + homegrown", pl[pl.season >= 2021]),
    }
    out["q3_homegrown"] = {k: pct(fit(f, x), "homegrown") for k, (f, x) in checks.items()}
    out["q3_english_passport"] = {"main: same fundamentals": pct(fit(f"ln_fee ~ {b} + english", pl), "english"),
                                  "same prior market value too": pct(fit(f"ln_fee ~ {b} + ln_val + english", pl), "english")}
    m = fit(f"ln_fee ~ {b} + homegrown", pl)
    out["q3_smallest_detectable_premium_pct"] = round(100 * (np.exp(2.8 * m.bse["homegrown"]) - 1), 1)  # 80% power, 5% test
    out["q3_counts"] = {"homegrown": int(pl.homegrown.sum()), "other": int((1 - pl.homegrown).sum())}


if __name__ == "__main__":
    d, out = load(), {}
    out["deals"], out["first_season"] = len(d), int(d.season.min())
    q1(d, out); q2(d, out); q3(d, out); contract(d, out); ratings(d, out)
    (ROOT / "results" / "econometrics.json").write_text(json.dumps(out, indent=1))
    print({k: out[k] for k in ["deals", "q1_same_player", "q1_big4_gap_by_period", "contract_share_known", "contract_effect", "contract_r2", "rating_r2_by_position", "q2_r2", "q3_counts", "q3_smallest_detectable_premium_pct"]})
    print(out["q1_main_all_leagues_vs_pl"])
    print({k: v if not isinstance(v, dict) or "n" not in v else (v["n"], v.get("median_value_per_euro")) for k, v in out["q1_value_kept"]["12"].items()})
    for k in ["q1_spain_vs_england", "q3_homegrown"]:
        print(k)
        for name, r in out[k].items():
            print(f"  {name:<34} {r['pct']:>7}%  [{r['lo']}, {r['hi']}]  p={r['p']}  n={r['n']}")
