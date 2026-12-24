"""How much could fame be worth? The planned ceiling, which turned out unusable, and what replaced it. Rules: data/ref/worth_rules.md.

The ceiling comes from Wikipedia views and clubs' commercial income. The replacement needs no views: how much
would the club's commercial income have to grow, every year for three years, for the fee to pay off?

Run after src/fame.py (or `python src/fame.py collect`) and src/worth.py. Writes results/worth.json.
"""
from pathlib import Path
import json

import numpy as np
import pandas as pd
import statsmodels.formula.api as smf

import worth as W

ROOT = Path(__file__).resolve().parent.parent
COMMERCIAL_2023_GBP_M = 2000   # all Premier League clubs, Deloitte; 2016/17 is the sum of the BBC's club accounts
SHOWCASE = [("Paul Pogba", 2016), ("Mohamed Salah", 2017), ("Virgil van Dijk", 2017), ("Nicolas Pépé", 2019), ("Bruno Fernandes", 2019), ("Jack Grealish", 2021),
            ("Romelu Lukaku", 2021), ("Erling Haaland", 2022), ("Antony", 2022), ("Moisés Caicedo", 2023), ("Declan Rice", 2023), ("Cole Palmer", 2023)]


def club_fame(c, views):
    """Monthly views of each club's regulars during 2016/17, next to the club's commercial income that season."""
    v = views[(views.month >= "2016-07-01") & (views.month < "2017-07-01")].groupby("player_id").views.sum().div(12).rename("fame")
    p = c.execute("""SELECT a.player_id, a.player_club_id AS club_id, sum(a.minutes_played) AS m
        FROM raw.appearances a JOIN raw.games g USING (game_id) WHERE g.competition_id = 'GB1' AND g.season = 2016 GROUP BY ALL HAVING m >= 900 ORDER BY 1, 2""").df()
    p = p.merge(v, on="player_id", how="left")
    k = p.groupby("club_id").agg(fame=("fame", "sum"), known=("fame", "count"), regulars=("fame", "size")).reset_index()
    t = W.tables(c)
    return k.merge(W.club_accounts(), on="club_id").merge(t[t.season == 2016][["club", "pts"]].rename(columns={"club": "club_id"}), on="club_id")


def main():
    c = W.con()
    before, views = W.fame_before(c)
    k = club_fame(c, views)
    k["y"], k["x"] = np.log(k.commercial_gbp_m), np.log(k.fame)
    simple, both = smf.ols("y ~ x", k).fit(cov_type="HC3"), smf.ols("y ~ x + pts", k).fit(cov_type="HC3")
    e = float(simple.params["x"])
    d = pd.read_csv(ROOT / "data" / "worth.csv").merge(before, on="transfer_id", how="left")
    growth = {s: 1 + (COMMERCIAL_2023_GBP_M / k.commercial_gbp_m.sum() - 1) * (s - 2016) / 7 for s in range(2016, 2026)}
    small = k[k.commercial_gbp_m < 30]     # clubs with no 2016/17 accounts in the top flight are taken as a typical smaller club
    a = k.set_index("club_id")
    income = d.club_id.map(a.commercial_gbp_m).fillna(small.commercial_gbp_m.median()) * d.season.map(growth) * W.GBP
    squad = d.club_id.map(a.fame).fillna(small.fame.median())
    years = sum(1 / (1 + W.RATE) ** (i + 1) for i in range(W.HOLD))
    d["fame_max"] = income * ((1 + d.fame / squad) ** e - 1) * years
    d["income"] = income
    d["growth_needed_pct"] = (100 * (d.fee - d.worth).clip(0) / years / d.income).round(1)
    known = d[d.fame.notna()]
    show = pd.concat([d[(d.player == n) & (d.season == s)] for n, s in SHOWCASE])
    assert len(show) == len(SHOWCASE)
    cols = ["player", "season", "club", "fee", "rating_now", "backup", "minutes_share", "points", "euro_per_point", "results", "wages", "resale", "worth", "lo", "hi", "need", "points_total", "fame", "fame_max", "income", "growth_needed_pct"]
    link = lambda r: {"b": round(float(r.params["x"]), 2), "lo": round(float(r.conf_int().loc["x", 0]), 2), "hi": round(float(r.conf_int().loc["x", 1]), 2), "r2": round(float(r.rsquared), 2)}
    out = {"ceiling_usable": False, "clubs": k[["club", "commercial_gbp_m", "fame", "known", "regulars"]].round(1).to_dict("records"), "elasticity": link(simple), "elasticity_given_points": link(both),
           "signings_with_fame": len(known), "fee_m": round(known.fee.sum()), "fame_ceiling_m": round(known.fame_max.sum()), "ceiling_share_of_income_pct": round(100 * float((known.fame_max / years / known.income).median()), 1), "median_ceiling_m": round(known.fame_max.median(), 2),
           "top": known.nlargest(15, "fame_max")[["player", "season", "club", "fee", "fame", "fame_max"]].round(1).to_dict("records"),
           "showcase": json.loads(show[cols].round(2).to_json(orient="records", force_ascii=False))}
    (ROOT / "results" / "worth.json").write_text(json.dumps(out, indent=1, ensure_ascii=False))
    print(json.dumps(out, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()
