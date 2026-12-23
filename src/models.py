"""Stage 3: machine-learning valuation, always tested on seasons it has not seen.

Player model: what is a player with this age, output, minutes, club and league usually worth?
Fee model:    what does the market usually pay for this player, ignoring who is buying?
"""
from pathlib import Path
import json

import duckdb
import lightgbm as lgb
import numpy as np
import pandas as pd
from sklearn.compose import make_column_transformer
from sklearn.impute import SimpleImputer
from sklearn.linear_model import RidgeCV
from sklearn.model_selection import GroupKFold
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import OneHotEncoder, SplineTransformer, StandardScaler

ROOT = Path(__file__).resolve().parent.parent
PARAMS = dict(objective="l1", learning_rate=0.03, num_leaves=15, min_child_samples=25, subsample=0.8, subsample_freq=1,
              colsample_bytree=0.7, reg_lambda=5.0, verbose=-1, n_jobs=4, random_state=7, deterministic=True, force_row_wise=True)
P_NUM = ["age", "minutes", "g90", "a90", "europe_minutes", "prev_minutes", "prev_ga", "club_ppg", "club_gd", "height_cm", "ea_overall", "ea_defending", "ea_goalkeeping"]
P_CAT = ["sub_position", "league_id", "foot"]
F_NUM = ["age", "minutes_365", "ga_per90_365", "europe_minutes_365", "ga_pctile", "minutes_change", "seller_ppg", "height_cm", "is_winter", "season",
         "years_left", "ea_overall", "ea_potential", "ea_defending", "ea_goalkeeping"]
F_CAT = ["sub_position", "from_league"]
GROUPS = {"age": "Age", "minutes": "Playing time", "prev_minutes": "Playing time", "g90": "Goals and assists", "a90": "Goals and assists",
          "prev_ga": "Goals and assists", "europe_minutes": "European football", "club_ppg": "Club strength", "club_gd": "Club strength",
          "league_id": "League", "sub_position": "Position", "height_cm": "Height and foot", "foot": "Height and foot",
          "ea_overall": "EA rating", "ea_defending": "EA rating", "ea_goalkeeping": "EA rating"}


def con():
    return duckdb.connect(str(ROOT / "data" / "transfers.duckdb"), read_only=True)


def prep(d, num, cat):
    for c in num:
        d[c] = d[c].astype(float)
    for c in cat:
        d[c] = d[c].fillna("unknown").astype("category")
    return d


def ridge(num, cat):
    rest = [c for c in num if c != "age"]
    return make_pipeline(make_column_transformer(
        (make_pipeline(SplineTransformer(n_knots=5, degree=3)), ["age"]),
        (make_pipeline(SimpleImputer(strategy="median", add_indicator=True), StandardScaler()), rest),
        (OneHotEncoder(handle_unknown="ignore"), cat)), RidgeCV(np.logspace(-2, 3, 12)))


def score(actual, pred):
    err = np.exp(pred - actual) - 1
    return {"n": len(actual), "median_abs_pct_error": round(100 * float(np.median(np.abs(err))), 1),
            "mean_abs_error_m": round(float(np.mean(np.abs(np.exp(pred) - np.exp(actual)))) / 1e6, 2),
            "r2_log": round(1 - float(np.sum((actual - pred) ** 2) / np.sum((actual - actual.mean()) ** 2)), 3),
            "within_25pct": round(100 * float(np.mean(np.abs(err) <= .25)), 1)}


def pick_rounds(tr, X, y, season):
    """Choose the number of trees on the last training season, never on the test season."""
    last = tr[season].max()
    a, b = tr[tr[season] < last], tr[tr[season] == last]
    m = lgb.LGBMRegressor(n_estimators=1500, **PARAMS).fit(a[X], a[y], eval_X=b[X], eval_y=b[y], callbacks=[lgb.early_stopping(60, verbose=False)])
    return max(50, m.best_iteration_)


def boost(tr, X, y, season, rounds=None):
    return lgb.LGBMRegressor(n_estimators=rounds or pick_rounds(tr, X, y, season), **PARAMS).fit(tr[X], tr[y])


def fee_model(out):
    c = con()
    d = prep(c.execute("SELECT * FROM transfer_features WHERE in_model_sample AND pre_value_eur IS NOT NULL ORDER BY transfer_id").df(), F_NUM, F_CAT)
    later = c.execute("SELECT transfer_id, later_value_eur FROM transfer_outcomes WHERE months = 12").df()
    d["ln_fee"], d["ln_val"] = np.log(d.fee_eur), np.log(d.pre_value_eur)
    tr, te = d[d.season < 2025], d[d.season == 2025]
    X, XV = F_NUM + F_CAT, F_NUM + F_CAT + ["ln_val"]
    y = te.ln_fee
    out["fee_test_2025_26"] = {
        "Guess the average fee": score(y, np.full(len(te), tr.ln_fee.mean())),
        "Prior market value, as it is": score(y, te.ln_val),
        "Ridge, performance only": score(y, ridge(F_NUM, F_CAT).fit(tr[X], tr.ln_fee).predict(te[X])),
        "LightGBM, performance only": score(y, boost(tr, X, "ln_fee", "season").predict(te[X])),
        "Ridge, plus prior value": score(y, ridge(F_NUM + ["ln_val"], F_CAT).fit(tr[XV], tr.ln_fee).predict(te[XV])),
        "LightGBM, plus prior value": score(y, boost(tr, XV, "ln_fee", "season").predict(te[XV])),
    }
    # Club table: every deal priced by a model that never saw that player. Buyer is not a feature.
    rounds = pick_rounds(tr, XV, "ln_fee", "season")
    d["fair"] = np.nan
    for a, b in GroupKFold(5).split(d, groups=d.player_id):
        d.iloc[b, d.columns.get_loc("fair")] = boost(d.iloc[a], XV, "ln_fee", "season", rounds).predict(d.iloc[b][XV])
    d["over"] = d.ln_fee - d.fair
    d = d[d.season >= 2021].copy()   # judge clubs on their recent record
    d = d.merge(later, on="transfer_id", how="left")
    # Shrink small samples toward the buyer's league average (empirical Bayes)
    d["league_over"] = d.groupby("to_league").over.transform("mean")
    d["rel"] = d.over - d.league_over
    g = d.groupby(["to_club_id", "to_club"])
    s2 = float((d.rel - g.rel.transform("mean")).pow(2).sum() / (len(d) - g.ngroups))
    agg = g.agg(league=("to_league", "last"), deals=("over", "size"), spend=("fee_eur", "sum"), rel=("rel", "mean"), league_over=("league_over", "mean")).reset_index()
    big = agg[agg.deals >= 5]
    tau2 = max(0.0, float(np.average((big.rel) ** 2 - s2 / big.deals, weights=big.deals)))
    agg["w"] = tau2 / (tau2 + s2 / agg.deals) if tau2 else 0.0
    agg["est"], agg["se"] = agg.league_over + agg.w * agg.rel, np.sqrt(agg.w * s2 / agg.deals)
    k = d[d.later_value_eur.notna()].groupby("to_club_id").agg(k_n=("fee_eur", "size"), k_fee=("fee_eur", "sum"), k_val=("later_value_eur", "sum"))
    agg = agg.merge(k, on="to_club_id", how="left")
    clubs = [{"club": r.to_club, "league": r.league, "deals": int(r.deals), "spend_m": round(r.spend / 1e6, 1),
              "premium_pct": round(100 * (np.exp(r.est) - 1), 1), "lo": round(100 * (np.exp(r.est - 1.96 * r.se) - 1), 1),
              "hi": round(100 * (np.exp(r.est + 1.96 * r.se) - 1), 1),
              "value_per_euro": round(r.k_val / r.k_fee, 2) if r.k_n >= 5 else None, "judged": int(r.k_n) if r.k_n == r.k_n else 0}
             for r in agg[agg.deals >= 8].itertuples()]
    out["club_signal"] = {"between_club_sd_pct": round(100 * (np.exp(np.sqrt(tau2)) - 1), 1), "single_deal_sd_pct": round(100 * (np.exp(np.sqrt(s2)) - 1), 1)}
    return sorted(clubs, key=lambda r: r["premium_pct"])


def player_model(out):
    c = con()
    d = prep(c.execute("SELECT * FROM player_value_features WHERE season >= 2014 ORDER BY player_id, season").df(), P_NUM, P_CAT)
    d["ln_v"] = np.log(d.value_eur)
    # Model value relative to the league's own price level that season. League price levels
    # drift: La Liga stood still after 2021 while the Premier League rose about 40%. With one
    # market-wide level, the model called the typical La Liga player 40% "undervalued" in
    # 2025/26, which was a stale league premium and not a list of bargains.
    d["mkt"] = d.groupby(["season", "league_id"], observed=True).ln_v.transform("mean")
    d["season_level"] = d.groupby("season").ln_v.transform("mean")
    d["y"] = d.ln_v - d.mkt
    X = P_NUM + P_CAT
    d["pred"], tests = np.nan, {}
    for s in range(2019, 2026):
        tr, te = d[d.season < s], d[d.season == s]
        m = boost(tr, X, "y", "season")
        d.loc[te.index, "pred"] = m.predict(te[X]) + te.mkt
        r = ridge(P_NUM, P_CAT).fit(tr[X], tr.y).predict(te[X]) + te.mkt
        tests[f"{s}/{(s + 1) % 100}"] = {"lightgbm": score(te.ln_v, d.loc[te.index, "pred"]), "ridge": score(te.ln_v, r),
                                         "league_average": score(te.ln_v, te.mkt)}
    out["player_tests"] = tests   # scored before the calibration below
    # Calibrate: by definition the typical player in each league is fairly priced this season,
    # so a gap says something about the player and not about the league.
    d["shift"] = (d.ln_v - d.pred).groupby([d.season, d.league_id], observed=True).transform("median")
    d["pred"] += d["shift"]
    d["gap"] = d.pred - d.ln_v

    # Every price here came from a model trained only on earlier seasons. src/market.py invests on it.
    d.loc[d.season >= 2019, ["player_id", "season", "name", "club", "league_id", "position", "age", "value_eur", "pred", "gap"]].to_csv(
        ROOT / "data" / "player_history.csv", index=False)

    # Does the gap mean anything? Look at what happened to value over the NEXT season.
    v = c.execute("""SELECT f.player_id, f.season, v.value_eur AS next_value FROM player_value_features f
                     ASOF JOIN valuations v ON v.player_id = f.player_id AND v.valued_on <= (f.season_end + INTERVAL 1 YEAR)::DATE
                     WHERE v.valued_on > f.valued_on AND f.season BETWEEN 2019 AND 2024""").df()
    b = d[d.season.between(2019, 2024)].merge(v, on=["player_id", "season"], how="left")
    seen = b[b.next_value.notna()].copy()
    seen["growth"] = np.log(seen.next_value / seen.value_eur)
    # Compare with others of the same age and season: young players rise anyway
    seen["age_y"] = seen.age.round().clip(18, 35)
    seen["excess"] = seen.growth - seen.groupby(["season", "age_y"]).growth.transform("mean")
    seen["band"] = seen.groupby("season").gap.transform(lambda g: pd.qcut(g, 5, labels=False)).astype(int)
    out["screen_backtest"] = {
        "matched_share": round(len(seen) / len(b), 3),
        "bands": [{"band": int(k), "n": len(g), "median_gap_pct": round(100 * float(np.exp(g.gap.median()) - 1), 0),
                   "median_growth_pct": round(100 * float((g.next_value / g.value_eur).median() - 1), 1),
                   "share_rising": round(100 * float((g.growth > 0).mean()), 1), "excess_growth_pct": round(100 * float(np.exp(g.excess.mean()) - 1), 1)}
                  for k, g in seen.groupby("band")],
        "by_season_top_minus_bottom_pct": {str(s): round(100 * float(np.exp(g[g.band == 4].excess.mean() - g[g.band == 0].excess.mean()) - 1), 1) for s, g in seen.groupby("season")}}
    import statsmodels.formula.api as smf
    seen["ln_v_now"] = seen.ln_v - seen.season_level
    r = smf.ols("growth ~ gap + ln_v_now + C(age_y) + C(season) + C(position)", seen).fit(cov_type="cluster", cov_kwds={"groups": pd.factorize(seen.player_id)[0]})
    r0 = smf.ols("growth ~ ln_v_now + C(age_y) + C(season) + C(position)", seen).fit()
    lo, hi = r.conf_int().loc["gap"]
    out["screen_backtest"]["gap_coefficient"] = {"b": round(r.params["gap"], 3), "lo": round(lo, 3), "hi": round(hi, 3), "p": float(f"{r.pvalues['gap']:.2g}"),
                                                 "r2_with_gap": round(r.rsquared, 3), "r2_without": round(r0.rsquared, 3)}

    # Tougher check: compare only with players of the same age, season AND price bracket,
    # so the screen gets no credit for simply picking cheap players.
    price = ["under 2m", "2m to 5m", "5m to 15m", "over 15m"]
    seen["price"] = pd.cut(seen.value_eur, [0, 2e6, 5e6, 15e6, 1e9], labels=price)
    seen["ex2"] = seen.growth - seen.groupby(["season", "age_y", "price"], observed=True).growth.transform("mean")
    seen["band2"] = seen.groupby(["season", "price"], observed=True).gap.transform(lambda g: pd.qcut(g, 5, labels=False)).astype(int)
    top, low = seen[seen.band2 == 4], seen[seen.band2 == 0]
    to_pct = lambda x: round(100 * float(np.exp(x) - 1), 1)
    out["screen_like_for_like"] = {
        "top_fifth_excess_pct": {k: to_pct(top[top.price == k].ex2.mean()) for k in price},
        "bottom_fifth_excess_pct": {k: to_pct(low[low.price == k].ex2.mean()) for k in price},
        "top_minus_bottom_by_season_pct": {str(k): to_pct(top[top.season == k].ex2.mean() - low[low.season == k].ex2.mean()) for k in sorted(seen.season.unique())},
        "share_rising_top": round(100 * float((top.growth > 0).mean()), 1), "share_rising_all": round(100 * float((seen.growth > 0).mean()), 1)}

    # 80% range from earlier out-of-sample errors, then checked on 2025/26
    past, now = d[d.season.between(2019, 2024)], d[d.season == 2025].copy()
    q = (past.ln_v - past.pred).quantile([.1, .9]).to_numpy()
    out["range_80_actual_coverage_pct"] = round(100 * float(((now.ln_v - now.pred) >= q[0]).mul((now.ln_v - now.pred) <= q[1]).mean()), 1)

    # Contract length is known for today's players only, so it is not a model input.
    # Here is how much of the gap it explains: value vs model price, by years left.
    now["years_left"] = (pd.to_datetime(now.contract_expires_snapshot) - pd.Timestamp("2026-06-30")).dt.days / 365.25
    now["left"] = pd.cut(now.years_left, [.1, 1.1, 2.1, 3.1, 20], labels=["1", "2", "3", "4+"])
    k = now[now.left.notna()]
    r = smf.ols("ln_v ~ pred + C(left, Treatment('3'))", k).fit(cov_type="HC1")
    ci = r.conf_int()
    out["contract_effect_on_value_vs_3_years"] = {y: {"pct": to_pct(r.params[t]), "lo": to_pct(ci.loc[t, 0]), "hi": to_pct(ci.loc[t, 1]), "n": int((k.left == y).sum())}
                                                  for y in ["1", "2", "4+"] for t in [f"C(left, Treatment('3'))[T.{y}]"]}
    out["median_gap_by_league_2025_26_pct"] = {str(k): to_pct(g.gap.median()) for k, g in now.groupby("league_id", observed=True)}

    m = boost(d[d.season < 2025], X, "y", "season")
    contrib = m.predict(now[X], pred_contrib=True)
    names = [GROUPS[x] for x in X]
    order = ["Age", "Position", "League", "Club strength", "Playing time", "Goals and assists", "European football", "EA rating", "Height and foot"]
    base = float(contrib[0, -1])
    grouped = np.column_stack([contrib[:, [i for i, n in enumerate(names) if n == g]].sum(axis=1) for g in order])
    # The league's price level is part of the "League" effect
    grouped[:, order.index("League")] += (now.mkt - now.season_level + now['shift']).to_numpy()
    assert np.allclose(grouped.sum(axis=1) + base + now.season_level, now.pred, atol=1e-6)
    imp = np.abs(grouped).mean(axis=0)
    out["what_drives_value"] = sorted([{"factor": g, "avg_effect_pct": round(100 * float(np.exp(i) - 1), 1)} for g, i in zip(order, imp)], key=lambda r: -r["avg_effect_pct"])
    now["base"] = np.exp(base + now.season_level)
    rows = []
    for r, gc in zip(now.itertuples(), grouped):
        rows.append({"id": int(r.player_id), "name": r.name, "club": r.club, "league": r.league_id, "pos": r.position, "sub": r.sub_position,
                     "nat": r.citizenship, "age": round(r.age, 1), "min": int(r.minutes), "g": int(r.goals), "a": int(r.assists),
                     "contract": str(r.contract_expires_snapshot)[:10] if pd.notna(r.contract_expires_snapshot) else None,
                     "value": round(r.value_eur / 1e6, 2), "model": round(float(np.exp(r.pred)) / 1e6, 2),
                     "lo": round(float(np.exp(r.pred + q[0])) / 1e6, 2), "hi": round(float(np.exp(r.pred + q[1])) / 1e6, 2),
                     "parts": [round(float(x), 3) for x in gc]})
    return {"factors": order, "base_m": round(float(now.base.iloc[0]) / 1e6, 2), "players": rows}


def resale(out):
    """What happened to players of each age 1, 2 and 3 years later? Straight from history, no model."""
    v = con().execute("""SELECT f.player_id, f.season, f.age, f.value_eur AS v0, h.h, v.value_eur AS v1, v.valued_on, f.season_end
        FROM player_value_features f CROSS JOIN (VALUES (1),(2),(3)) h(h)
        ASOF LEFT JOIN valuations v ON v.player_id = f.player_id AND v.valued_on <= (f.season_end + to_years(h.h))::DATE
        WHERE f.season + h.h <= 2025""").df()
    fresh = v.valued_on > v.season_end + pd.to_timedelta(v.h * 365 - 300, unit="D")
    v["ratio"] = (v.v1 / v.v0).where(fresh)
    v["yr"] = v.age.astype(int).clip(18, 34)
    out["resale_by_age"] = {str(a): [{"h": int(h), "p25": round(float(g.ratio.quantile(.25)), 2), "p50": round(float(g.ratio.median()), 2),
                                      "p75": round(float(g.ratio.quantile(.75)), 2), "n": int(g.ratio.notna().sum()), "gone_pct": round(100 * float(g.ratio.isna().mean()), 1)}
                                     for h, g in ga.groupby("h")] for a, ga in v.groupby("yr")}


if __name__ == "__main__":
    out = {}
    clubs, players = fee_model(out), player_model(out)
    resale(out)
    R = ROOT / "results"
    (R / "models.json").write_text(json.dumps(out, indent=1))
    (R / "clubs.json").write_text(json.dumps(clubs, ensure_ascii=False))
    (R / "players.json").write_text(json.dumps(players, ensure_ascii=False))
    show = {k: v for k, v in out.items() if k != "resale_by_age"}
    print(json.dumps(show, separators=(",", ":")).replace('},"', '},\n"').replace("},{", "},\n{"))
