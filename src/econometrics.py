"""Stage 2: test the three questions with regressions on ln(fee).

Main specification, fixed before results were seen:
  ln(fee) ~ age spline x position + ln(minutes) + goals+assists per 90 x position
          + European minutes + selling club points per game + selling league
          + season + winter window
Standard errors are clustered by buying club, because one club's deals are not
independent of each other. A coefficient b on ln(fee) means a (exp(b) - 1) x 100% change.
"""
from pathlib import Path
import json

import duckdb
import numpy as np
import pandas as pd
import patsy
import statsmodels.formula.api as smf

ROOT = Path(__file__).resolve().parent.parent
# Goalkeepers have no meaningful goal output, so output slopes exist for outfielders only.
AGE = "cr(age, df=3, constraints='center') * C(position)"
BASE = (AGE + " + ln_min + ga_att + ga_mid + ga_def + europe_k "
        "+ seller_ppg + ppg_missing + C(from_league) + C(season) + winter")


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
    d["homegrown"], d["english"] = (d.is_homegrown == True).astype(int), d.is_english.astype(int)  # noqa: E712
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
        "2022/23 onwards only": (f"ln_fee ~ {BASE} + {lg}", d[d.season >= 2022]),
        "without the 5% biggest deals": (f"ln_fee ~ {BASE} + {lg}", d[d.fee_eur < d.fee_eur.quantile(.95)]),
        "without Real, Barca, Atletico": (f"ln_fee ~ {BASE} + {lg}", d[~d.to_club_id.isin([418, 131, 13])]),
        "bought from other leagues only": (f"ln_fee ~ {BASE} + {lg}", d[~d.from_league.isin(["GB1", "ES1"])]),
    }
    out["q1_spain_vs_england"] = {k: pct(fit(f, x), es) for k, (f, x) in checks.items()}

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
    long = load("has_full_data AND season >= 2016 AND to_league = 'GB1'")
    b = BASE.replace("C(from_league)", "from_pl + C(from_group)")
    for x in (pl, long):   # few deals per league once we only look at PL buyers
        x["from_pl"] = (x.from_league == "GB1").astype(int)
        x["from_group"] = np.where(x.from_league.isin(["ES1", "IT1", "L1", "FR1", "GB1"]), "big5", "other")
    checks = {
        "raw gap": ("ln_fee ~ homegrown", pl), "main: same fundamentals": (f"ln_fee ~ {b} + homegrown", pl),
        "same prior market value too": (f"ln_fee ~ {b} + ln_val + homegrown", pl),
        "sold by another PL club only": (f"ln_fee ~ {b.replace('ppg_missing + from_pl + C(from_group) + ', '')} + homegrown", pl[pl.from_pl == 1]),
        "2016/17 onwards (biased sample)": (f"ln_fee ~ {b} + homegrown", long),
    }
    out["q3_homegrown"] = {k: pct(fit(f, x), "homegrown") for k, (f, x) in checks.items()}
    out["q3_english_passport"] = {"main: same fundamentals": pct(fit(f"ln_fee ~ {b} + english", pl), "english"),
                                  "same prior market value too": pct(fit(f"ln_fee ~ {b} + ln_val + english", pl), "english")}
    m = fit(f"ln_fee ~ {b} + homegrown", pl)
    out["q3_smallest_detectable_premium_pct"] = round(100 * (np.exp(2.8 * m.bse["homegrown"]) - 1), 1)  # 80% power, 5% test
    out["q3_counts"] = {"homegrown": int(pl.homegrown.sum()), "other": int((1 - pl.homegrown).sum())}


if __name__ == "__main__":
    d, out = load(), {}
    q1(d, out); q2(d, out); q3(d, out)
    (ROOT / "results" / "econometrics.json").write_text(json.dumps(out, indent=1))
    for k in ["q1_spain_vs_england", "q3_homegrown"]:
        print(k)
        for name, r in out[k].items():
            print(f"  {name:<34} {r['pct']:>7}%  [{r['lo']}, {r['hi']}]  p={r['p']}  n={r['n']}")
