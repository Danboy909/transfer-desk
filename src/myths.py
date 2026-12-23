"""Transfer myths, tested. Does a club pay more than the going rate when ...?

Every myth gets the same treatment. The baseline is the main regression plus the player's
market value a month before the deal and the buying club's own average, so each number reads:
"same club, same kind of player, same market value: how much more is paid?"
The list was fixed before results were seen, except the first three, which started the idea.
Contract length enters as exact time left, not in bands: January sales have about half a year
less to run than summer ones, and bands hid that and doubled the apparent January discount.
Holm's correction is applied across the list, because nine tests will throw up flukes.
A tenth, "a great World Cup inflates the fee", was dropped: the data has no tournament before 2026.
"""
from pathlib import Path
import json

import numpy as np
import pandas as pd

from econometrics import PLAIN, fit, load, pct
from models import con

ROOT = Path(__file__).resolve().parent.parent
STAR = 20e6          # "sold a star" means one sale of at least this much
WINDOW = 75          # in the days before the purchase
BASE = f"{PLAIN} + cr(years, df=4, constraints='center') + contract_unknown"


def features(d, c):
    sales = c.execute("SELECT player_id AS sold_id, from_club_id AS to_club_id, transfer_date AS sold_on, fee_eur AS sale, position AS sold_position FROM transfers JOIN players USING (player_id) WHERE move_type = 'paid'").df()
    b = d[["transfer_id", "player_id", "to_club_id", "transfer_date", "position"]].merge(sales[sales.sale >= STAR], on="to_club_id")
    b = b[b.player_id != b.sold_id]
    days = (b.transfer_date - b.sold_on).dt.days
    has = lambda mask: d.transfer_id.isin(b[mask].transfer_id).astype(int)
    d["sold_star"], d["sells_star_later"] = has(days.between(1, WINDOW)), has(days.between(-WINDOW, -1))
    d["replaces_star"] = has(days.between(1, WINDOW) & (b.position == b.sold_position))
    t = d.transfer_date.dt
    d["deadline"] = (((t.month == 8) & (t.day >= 25)) | ((t.month == 9) & (t.day <= 2)) | ((t.month == 1) & (t.day >= 25)) | ((t.month == 2) & (t.day <= 3))).astype(int)
    d["same_league"] = (d.from_league == d.to_league).astype(int)
    d["contract_unknown"], d["years"] = d.years_left.isna().astype(int), d.years_left.fillna(d.years_left.mean())
    d["argentine"] = (d.citizenship == "Argentina").astype(int)
    d["brazilian"], d["left_footed"] = (d.citizenship == "Brazil").astype(int), (d.foot == "left").astype(int)
    a = c.execute("""SELECT f.transfer_id, coalesce(sum(a.goals + a.assists) FILTER (a.recent <= 8), 0) AS late_ga, coalesce(sum(a.minutes_played) FILTER (a.recent <= 8), 0) AS late_min,
                            coalesce(sum(a.goals + a.assists) FILTER (a.recent > 8), 0) AS early_ga, coalesce(sum(a.minutes_played) FILTER (a.recent > 8), 0) AS early_min
                     FROM transfer_features f JOIN (
                         SELECT x.transfer_id AS tid, r.*, row_number() OVER (PARTITION BY x.transfer_id ORDER BY r.date DESC) AS recent
                         FROM transfer_features x JOIN raw.appearances r ON r.player_id = x.player_id AND r.date < x.transfer_date AND r.date >= x.transfer_date - 365) a ON a.tid = f.transfer_id
                     GROUP BY ALL""").df()
    d = d.merge(a, on="transfer_id", how="left")
    # Hot streak: scoring or assisting at twice the earlier rate over the last eight games, with at least three to show for it
    d["hot"] = ((d.late_ga >= 3) & (d.late_ga / d.late_min.clip(lower=90) >= 2 * d.early_ga / d.early_min.clip(lower=450))).astype(int)
    return d


MYTHS = [   # id, column, extra controls, which deals, what people say
    ("sold_star", "sold_star", " + sells_star_later", None, "Sell a star and everyone raises their price"),
    ("replaces_star", "replaces_star", " + sold_star", None, "Replacing the star you just sold costs extra"),
    ("deadline", "deadline", "", None, "Leave it to deadline week and you overpay"),
    ("january", "winter", "", None, "January is a seller’s market"),
    ("hot", "hot", "", "position in ['Attack', 'Midfield']", "Clubs overpay for a hot streak"),
    ("rival", "same_league", "", None, "Buying from a league rival costs more"),
    ("brazilian", "brazilian", "", None, "Clubs pay extra for Brazilians"),
    ("left_footed", "left_footed", "", None, "Left-footers cost more"),
    ("english", "english", "", "to_league == 'GB1'", "English clubs pay extra for English players"),
]


def main():
    d = features(load(), con())
    d = d[d.groupby("to_club_id").fee_eur.transform("size") >= 5].copy()
    out = []
    for key, col, extra, where, saying in MYTHS:
        x = d.query(where).copy() if where else d
        base = BASE if key != "hot" else BASE.replace(" + ga_def", "")
        m = fit(f"ln_fee ~ {base} + ln_val + C(to_club_id) + {col}{extra}", x)
        r = pct(m, col)
        out.append({"id": key, "saying": saying, **r, "p": float(m.pvalues[col]), "deals": int(x[col].sum()), "detectable_pct": round(100 * (np.exp(2.8 * m.bse[col]) - 1), 1)})
        if key == "sold_star":
            placebo = {**pct(m, "sells_star_later"), "deals": int(x.sells_star_later.sum()), "p_difference": round(float(np.squeeze(m.t_test("sold_star - sells_star_later = 0").pvalue)), 3)}
    full = lambda col, x: pct(fit(f"ln_fee ~ {BASE} + ln_val + C(to_club_id) + {col}", x), col)
    checks = {"argentines": full("argentine", d), "brazilians_over_5m": full("brazilian", d[d.pre_value_eur > 5e6]), "january_known_contracts": full("winter", d[d.contract_unknown == 0])}
    hot = d[(d.contract_unknown == 0) & d.position.isin(["Attack", "Midfield"])]
    checks["hot_known_contracts"] = pct(fit(f"ln_fee ~ {BASE.replace(' + ga_def', '').replace(' + contract_unknown', '')} + ln_val + C(to_club_id) + hot", hot), "hot")
    worst = 0.0
    for i, r in enumerate(sorted(out, key=lambda r: r["p"])):
        worst = max(worst, min(1.0, r["p"] * (len(out) - i)))
        r["p_corrected"] = round(worst, 4)
        r["p"] = round(r["p"], 4)
    (ROOT / "results" / "myths.json").write_text(json.dumps({"deals": len(d), "myths": out, "placebo_sells_later": placebo, "checks": checks}, indent=1))
    for r in out:
        print(f"{r['saying']:<48} {r['pct']:>+6}% [{r['lo']:+}, {r['hi']:+}]  corrected p={r['p_corrected']:<7} deals={r['deals']:<5} detectable={r['detectable_pct']}%")
    print("placebo:", placebo, checks)


if __name__ == "__main__":
    main()
