"""What was a signing worth to the club that bought him? A discounted cash flow for Premier League signings.

    value = three seasons of (money from extra points + money from fame - extra wages) + resale, discounted

Everything is priced from what was known before the move: each season's models are trained on earlier
seasons only (one exception, in the rules). No Transfermarkt valuation is used anywhere. Rules: data/ref/worth_rules.md.

    python src/worth.py      # writes data/worth.csv (one row per signing)
"""
from pathlib import Path
import io
import zipfile

import duckdb
import numpy as np
import pandas as pd
import statsmodels.formula.api as smf
from sklearn.compose import make_column_transformer
from sklearn.linear_model import LogisticRegression, PoissonRegressor
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import OneHotEncoder, SplineTransformer, StandardScaler

ROOT = Path(__file__).resolve().parent.parent
GBP, RATE, HOLD, DRAWS = 1.16, 0.10, 3, 400
PLAYER_SHARE = 0.8                       # of a club's staff costs, the part that is players' pay
STAFF_COST_GBP_M = {2023: 4000, 2024: 4400}   # league totals, Deloitte; 2016/17 comes from the BBC's club accounts
UEFA = {"early": (61.5, 38, 0), "late": (96, 34, 21)}   # EUR m, average English club in the Champions, Europa and Conference League (before / from 2018/19)
SEASONS = range(2016, 2026)


def con():
    c = duckdb.connect(str(ROOT / "data" / "transfers.duckdb"), read_only=True)
    c.execute("""CREATE TEMP TABLE er AS SELECT l.player_id, year(e.as_of) - (month(e.as_of) < 7)::INT AS season,
                 arg_min(e.overall, e.as_of) AS ov, arg_min(e.potential, e.as_of) AS pot FROM ea_links l JOIN raw.ea_ratings e USING (ea_id) GROUP BY ALL""")
    return c


# ---------- impact ----------
def goals_per_rating_point(c):
    """Goal difference per match for one extra rating point across the whole team, by season."""
    g = c.execute("""WITH a AS (SELECT a.game_id, a.player_club_id AS club, sum(a.minutes_played) AS m, sum(a.minutes_played) FILTER (r.ov IS NOT NULL) AS k, sum(a.minutes_played * r.ov) / k AS rt
            FROM raw.appearances a JOIN raw.games g USING (game_id) JOIN leagues l ON l.league_id = g.competition_id AND l.tier <> 'Other'
            LEFT JOIN er r ON r.player_id = a.player_id AND r.season = g.season WHERE g.season >= 2014 GROUP BY ALL HAVING k > 0.8 * m)
        SELECT g.season, g.home_club_goals - g.away_club_goals AS gd, h.rt - v.rt AS d FROM raw.games g
        JOIN a h ON h.game_id = g.game_id AND h.club = g.home_club_id JOIN a v ON v.game_id = g.game_id AND v.club = g.away_club_id""").df()
    return {s: float(smf.ols("gd ~ d", g[g.season < s]).fit().params["d"]) for s in SEASONS}


def tables(c):
    t = c.execute("""WITH s AS (SELECT season, home_club_id AS club, home_club_goals AS f, away_club_goals AS a FROM raw.games WHERE competition_id = 'GB1'
                     UNION ALL SELECT season, away_club_id, away_club_goals, home_club_goals FROM raw.games WHERE competition_id = 'GB1')
                     SELECT season, club, sum(CASE WHEN f > a THEN 3 WHEN f = a THEN 1 ELSE 0 END)::DOUBLE AS pts, sum(f - a)::DOUBLE AS gd, sum(f) AS gf FROM s GROUP BY ALL ORDER BY season, club""").df()
    t["pos"] = t.sort_values(["pts", "gd", "gf"], ascending=False).groupby("season").cumcount() + 1
    prev = t[["season", "club", "pts"]].assign(season=t.season + 1).rename(columns={"pts": "prev"})
    t = t.merge(prev, how="left", on=["season", "club"])
    t["promoted"] = t.prev.isna().astype(float)
    t["prev"] = t.prev.fillna(0.0)
    return t


# ---------- euros per point ----------
def relegation_cost(t, m):
    """Income lost over three seasons against surviving, net of parachute payments. EUR m."""
    clubs = t.groupby("season").club.apply(set)
    def away(rows, h):
        x = [r.club not in clubs[r.season + h] for r in rows.itertuples() if r.season + h in clubs.index]
        return np.mean(x)
    down, safe = t[t.pos >= 18], t[t.pos.between(15, 17)]
    cost = 0.0
    for h, parachute in ((1, .55), (2, .45), (3, .20)):
        extra = 1.0 if h == 1 else away(down, h) - away(safe, h)
        cost += extra * (m.shared_gbp_m + 2 * m.merit_per_place_gbp_m + 10 - parachute * m.shared_gbp_m) * GBP / (1 + RATE) ** (h - 1)
    return cost   # the 10 is the minimum TV facility fee


def money_curve(t, m):
    """Expected prize money (EUR m) for a season that ends on x points, averaged over real past tables."""
    cl, el, conf = UEFA["early" if m.season + 1 < 2018 else "late"]
    if m.season + 1 < 2021:
        conf = 0
    pay = np.array([(21 - p) * m.merit_per_place_gbp_m * GBP for p in range(1, 21)])
    later = np.array([cl] * 4 + [el] * 2 + [conf] + [0] * 10 + [-relegation_cost(t, m)] * 3) / (1 + RATE)
    pay, x = pay + later, np.arange(0, 115)
    out = []
    for _, s in t.groupby("season"):
        p = np.sort(s.pts.to_numpy())[::-1]
        for v in x:
            rest = np.delete(p, np.argmin(np.abs(p - v)))
            above, tied = (rest > v).sum(), (rest == v).sum()
            out.append(pay[above:above + tied + 1].mean())
    y = np.array(out).reshape(-1, len(x)).mean(axis=0)
    return x, np.maximum.accumulate(y)


def expected_money(points, sd, curve):
    x, y = curve
    z = np.linspace(-2.5, 2.5, 41)
    w = np.exp(-z ** 2 / 2)
    return (np.interp(np.asarray(points)[..., None] + sd * z, x, y) * w).sum(-1) / w.sum()


# ---------- wages ----------
def ea_wages(c):
    z = zipfile.ZipFile(ROOT / "data/raw/cache/ea_fc24.zip")
    w = pd.read_csv(z.open("male_players.csv"), usecols=["player_id", "fifa_version", "league_id", "club_name", "wage_eur", "overall", "potential", "age"], low_memory=False)
    w["season"] = w.fifa_version.astype(int) + 1999
    f = ROOT / "data/raw/cache/ea_fc25_june.zip"
    j = pd.read_csv(io.BytesIO(zipfile.ZipFile(f).read("player-data-full-2025-june.csv")), low_memory=False)
    num = j.wage.astype(str).str.replace("€", "").str.extract(r"([\d.]+)([KM]?)")
    j["wage_eur"] = num[0].astype(float) * num[1].map({"K": 1e3, "M": 1e6}).fillna(1)
    j["age"] = (pd.Timestamp("2025-06-03") - pd.to_datetime(j.dob, errors="coerce")).dt.days // 365.25
    j = j.rename(columns={"club_league_id": "league_id", "overall_rating": "overall"}).assign(season=2024)
    cols = ["player_id", "season", "league_id", "club_name", "wage_eur", "overall", "potential", "age"]
    w = pd.concat([w[cols], j[cols]])
    w = w[(w.league_id == 13) & (w.wage_eur > 0)].drop_duplicates(["player_id", "season"])
    ids = c.execute("""SELECT l.ea_id AS player_id, s.season, arg_max(a.player_club_id, a.date) AS club FROM ea_links l JOIN raw.appearances a ON a.player_id = l.player_id
                       JOIN raw.games s ON s.game_id = a.game_id AND s.competition_id = 'GB1' GROUP BY ALL""").df()
    club = w.merge(ids, on=["player_id", "season"]).groupby(["season", "club_name"]).club.agg(lambda x: x.mode().iloc[0])
    return w.merge(club.reset_index(), on=["season", "club_name"], how="left")


def club_accounts():
    return pd.read_csv(ROOT / "data/ref/pl_accounts.csv")


def wage_scale(w):
    """The game's wages are far below real ones. Scale each season to clubs' real staff costs."""
    ea = w.groupby("season").wage_eur.sum() * 52 / 1e6
    a = club_accounts()
    real = {2016: a[a.season == 2016].staff_gbp_m.sum(), **STAFF_COST_GBP_M}
    k = pd.Series({s: PLAYER_SHARE * v * GBP / ea[s] for s, v in real.items()})
    return k.reindex(range(2014, 2026)).interpolate().ffill().bfill()


# ---------- players over time ----------
def rating_steps(c):
    return c.execute("""SELECT a.season, a.ov, a.pot - a.ov AS gap, b.ov - a.ov AS d, (b.pot - b.ov) AS gap2, date_diff('day', p.date_of_birth, make_date(a.season, 9, 1)) / 365.25 AS age
                        FROM er a JOIN er b ON b.player_id = a.player_id AND b.season = a.season + 1 JOIN players p ON p.player_id = a.player_id
                        WHERE a.ov >= 60 AND a.pot IS NOT NULL AND p.date_of_birth IS NOT NULL""").df()


def season_steps(c, levels):
    """How ratings changed from one autumn to the next, given the season played in between."""
    d = c.execute("""WITH m AS (SELECT season, player_id, sum(minutes) AS minutes, sum(goals + assists) AS ga, arg_max(club_id, minutes + club_id / 1e9) AS club_id FROM (
                SELECT g.season, a.player_id, a.player_club_id AS club_id, sum(a.minutes_played) AS minutes, sum(a.goals) AS goals, sum(a.assists) AS assists
                FROM raw.appearances a JOIN raw.games g USING (game_id) WHERE a.competition_id NOT IN ('FIWC', 'AFCN') GROUP BY ALL) GROUP BY ALL)
        SELECT a.season, a.ov, a.pot - a.ov AS gap, b.ov - a.ov AS d, date_diff('day', p.date_of_birth, make_date(a.season, 9, 1)) / 365.25 AS age, m.minutes / 3420.0 AS before,
               CASE WHEN p.position = 'Goalkeeper' THEN 0 ELSE 90.0 * m.ga / greatest(m.minutes, 900) END AS ga90, m.club_id
        FROM er a JOIN er b ON b.player_id = a.player_id AND b.season = a.season + 1 JOIN players p ON p.player_id = a.player_id JOIN m ON m.player_id = a.player_id AND m.season = a.season
        WHERE a.pot IS NOT NULL AND p.date_of_birth IS NOT NULL AND m.minutes > 0 ORDER BY a.season, a.player_id""").df()
    d["s1"] = d.season + 1
    return d.merge(levels[["season", "club_id", "first11"]].rename(columns={"season": "s1"}), on=["s1", "club_id"], how="inner")


def club_levels(c):
    """Average rating of a club's eleven most used players, of its backups (12th to 18th) and of its fringe players (19th to 25th), by season."""
    return c.execute("""WITH s AS (SELECT a.season, a.club_id, r.ov, a.m, row_number() OVER (PARTITION BY a.season, a.club_id ORDER BY a.m DESC, a.player_id) AS k FROM (
                SELECT g.season, a.player_club_id AS club_id, a.player_id, sum(a.minutes_played) AS m FROM raw.appearances a JOIN raw.games g USING (game_id)
                JOIN leagues l ON l.league_id = g.competition_id AND l.tier <> 'Other' GROUP BY ALL) a LEFT JOIN er r ON r.player_id = a.player_id AND r.season = a.season)
            SELECT season + 1 AS season, club_id, avg(ov) FILTER (k <= 11) AS first11, avg(ov) FILTER (k BETWEEN 12 AND 18) AS backup,
                   coalesce(avg(ov) FILTER (k BETWEEN 19 AND 25), backup - 3) AS fringe FROM s GROUP BY ALL HAVING count(ov) FILTER (k <= 18) >= 12 ORDER BY season, club_id""").df()


def minutes_history(c, levels):
    """League minutes of paid signings in each of their first three seasons, while still at the club."""
    d = c.execute("""SELECT b.transfer_id, b.season, b.to_club_id AS club_id, b.season + y.k AS s2, y.k, r.ov, f.minutes_365 / 3420.0 AS before, date_diff('day', b.date_of_birth, make_date(b.season + y.k, 9, 1)) / 365.25 AS age,
               coalesce(m.minutes, 0) / 3420.0 AS share
        FROM paid_transfers b CROSS JOIN (VALUES (0), (1), (2)) y(k) JOIN transfer_features f USING (transfer_id) JOIN er r ON r.player_id = b.player_id AND r.season = b.season + y.k
        LEFT JOIN (SELECT g.season, a.player_id, a.player_club_id, sum(a.minutes_played) AS minutes FROM raw.appearances a JOIN raw.games g USING (game_id) JOIN leagues l ON l.league_id = g.competition_id AND l.tier <> 'Other' GROUP BY ALL) m
               ON m.player_id = b.player_id AND m.season = b.season + y.k AND m.player_club_id = b.to_club_id
        WHERE b.season >= 2014 AND b.season + y.k <= 2025 AND NOT f.is_winter AND NOT EXISTS (FROM transfers x WHERE x.player_id = b.player_id AND x.from_club_id = b.to_club_id
               AND x.transfer_date > b.transfer_date AND x.transfer_date < make_date(b.season + y.k + 1, 5, 1)) ORDER BY b.transfer_id, y.k""").df()
    d = d.merge(levels, on=["season", "club_id"])
    d["edge"] = d.ov - d.first11
    return d.fillna({"before": 0.0}).dropna(subset=["edge", "age"])


# ---------- resale ----------
def resale_history(c):
    fees = c.execute("""SELECT season, fee_eur / 1e6 AS y, ea_overall AS ov, greatest(ea_potential - ea_overall, 0) AS gap, age, coalesce(years_left, 2) AS years_left, coalesce(from_league = 'GB1', false)::INT::DOUBLE AS pl, position
                        FROM transfer_features WHERE fee_eur >= 100000 AND ea_overall IS NOT NULL AND ea_potential IS NOT NULL AND position IS NOT NULL AND age IS NOT NULL""").df()
    exits = c.execute("""SELECT x.season, r.ov, date_diff('day', b.date_of_birth, x.transfer_date) / 365.25 AS age, (x.move_type = 'paid')::INT AS paid
        FROM paid_transfers b JOIN transfers x ON x.player_id = b.player_id AND x.from_club_id = b.to_club_id AND x.transfer_date > b.transfer_date + 365 AND x.move_type NOT IN ('loan', 'loan_return')
        JOIN er r ON r.player_id = b.player_id AND r.season = x.season - 1
        QUALIFY row_number() OVER (PARTITION BY b.transfer_id ORDER BY x.transfer_date) = 1""").df()
    return fees, exits


def fee_design():
    # Fits euros directly. A model of log fees priced young stars at almost twice what they really sold for.
    return make_pipeline(make_column_transformer((SplineTransformer(n_knots=4, degree=2, extrapolation="linear"), ["ov", "age"]), (StandardScaler(), ["gap", "years_left", "pl"]),
                         (OneHotEncoder(handle_unknown="ignore"), ["position", "season"])), PoissonRegressor(alpha=1e-4, max_iter=3000))


# ---------- fame ----------
def fame_before(c):
    """Average monthly English Wikipedia views in the twelve full months before the move."""
    f = ROOT / "data/raw/pageviews.csv.gz"
    v = pd.read_csv(f)
    v = v[v.lang == "en"].assign(month=lambda d: pd.to_datetime(d.month.astype(str), format="%Y%m"))
    b = c.execute("SELECT transfer_id, player_id, transfer_date FROM paid_transfers WHERE to_league = 'GB1' AND season >= 2016").df()
    m = b.merge(v, on="player_id")
    start = m.transfer_date.dt.to_period("M").dt.to_timestamp()
    m = m[(m.month < start) & (m.month >= start - pd.DateOffset(months=12))]
    return m.groupby("transfer_id").views.sum().div(12).rename("fame"), v


def signings(c):
    d = c.execute("""SELECT f.transfer_id, f.player_id, f.player_name AS player, f.season, f.is_winter, f.to_club AS club, f.to_club_id AS club_id, f.fee_eur / 1e6 AS fee, f.age, f.position,
                            f.ea_overall AS ov, greatest(f.ea_potential - f.ea_overall, 0) AS gap, coalesce(f.minutes_365, 0) / 3420.0 AS before, f.from_club_id,
                            CASE WHEN f.position = 'Goalkeeper' THEN 0 ELSE 90.0 * coalesce(f.goals_365 + f.assists_365, 0) / greatest(coalesce(f.minutes_365, 0), 900) END AS ga90
                     FROM transfer_features f WHERE f.to_league = 'GB1' AND f.season BETWEEN 2016 AND 2025 AND f.position IS NOT NULL ORDER BY f.transfer_id""").df()
    return d


def value_season(s, d, L):
    """All signings of one season, priced with models trained on earlier seasons."""
    rng = np.random.default_rng(s)
    n = len(d)
    # expected league points of the club without the player, from last season's points
    t = L["tables"]
    past = t[(t.season < s) & (t.season > t.season.min())]
    r = smf.ols("pts ~ prev + promoted", past).fit()
    now = t[t.season == s].set_index("club")
    base = r.predict(now).reindex(d.club_id).to_numpy()
    sd = float(np.sqrt(r.scale))
    curve = money_curve(t[t.season < s], L["money"].loc[s])
    pts_goal = float(smf.ols("pts ~ gd", t[t.season < s]).fit().params["gd"])
    # club level; a promoted club takes the average of the three weakest
    lv = L["levels"][L["levels"].season == s].set_index("club_id")
    lv = lv[lv.index.isin(now.index)]
    weak = lv.nsmallest(3, "first11")[["first11", "backup", "fringe"]].mean()
    first11 = lv.first11.reindex(d.club_id).fillna(weak.first11).to_numpy()
    backup = lv.backup.reindex(d.club_id).fillna(weak.backup).to_numpy()
    fringe = lv.fringe.reindex(d.club_id).fillna(weak.fringe).to_numpy()
    # rating paths
    known = max(s, 2018)   # ratings start in 2014/15: the first two seasons borrow from up to 2017/18 for these two models
    q = L["steps"][L["steps"].season + 1 < known]
    step = smf.ols("d ~ bs(age, df=5, lower_bound=15, upper_bound=45) + gap + ov", q).fit()
    gap2 = smf.ols("gap2 ~ gap + age", q).fit()
    ov = np.repeat(d.ov.to_numpy(float)[:, None], DRAWS, 1)
    gap = np.repeat(d.gap.to_numpy(float)[:, None], DRAWS, 1)
    # A summer signing's last rating is from the autumn before. Move it on by the season he has just played.
    f = smf.ols("d ~ bs(age, df=5, lower_bound=15, upper_bound=45) + gap + ov + before + ga90 + first11", L["season_steps"][L["season_steps"].s1 < known]).fit()
    all_levels = L["levels"][L["levels"].season == s].set_index("club_id").first11
    seller = d.from_club_id.map(all_levels)
    x = d[["age", "gap", "ov", "before", "ga90"]].assign(age=(d.age - 1).clip(15.1, 44.9), first11=seller.fillna(d.ov))   # sellers outside the big leagues: assume a team of his level
    summer = (~d.is_winter.astype(bool)).to_numpy()[:, None]
    ov = ov + summer * (f.predict(x).to_numpy()[:, None] + rng.normal(0, np.sqrt(f.scale), (n, DRAWS)))
    now_rating = ov.mean(1)
    mh = L["minutes"][L["minutes"].s2 < known]
    mm = smf.ols("share ~ edge + before + age + C(k)", mh).fit()
    w = L["wages"][L["wages"].season == min(s - 1, 2024)].copy()
    w["ln_club"] = np.log(w.groupby("club_name").wage_eur.transform("mean"))
    wm = smf.ols("np.log(wage_eur) ~ overall + I((overall - 75).clip(lower=0) ** 2) + age + I(age ** 2) + ln_club", w).fit()
    club_pay = w.groupby("club").ln_club.first()
    ln_club = club_pay.reindex(d.club_id).fillna(club_pay.quantile(.25)).to_numpy()
    scale = L["scale"][min(s, 2025)] * 52 / 1e6 * np.exp(wm.resid).mean()
    def pay(o, a):
        return np.exp(wm.predict(pd.DataFrame({"overall": o, "age": a, "ln_club": ln_club})).to_numpy()) * scale
    results, wages, minutes, ratings = np.zeros((n, DRAWS)), np.zeros(n), [], []
    paid = pay(now_rating, d.age.to_numpy())
    # The signing joins the payroll and the last man in the squad leaves it
    extra_pay = np.maximum(paid - pay(fringe, np.full(n, 26.0)), 0)
    luck = rng.normal(0, 1, (n, DRAWS))           # a signing that fits or does not, for all three seasons
    noise = np.sqrt(mm.scale)
    before = expected_money(base, sd, curve)
    points = []
    for k in range(HOLD):
        age = d.age.to_numpy() + k
        if k:   # the rating known at signing is used for the first season
            x = pd.DataFrame({"age": np.repeat(age - 1, DRAWS).clip(15.1, 44.9), "gap": gap.ravel(), "ov": ov.ravel()})
            new = step.predict(x).to_numpy().reshape(n, DRAWS) + rng.normal(0, np.sqrt(step.scale), (n, DRAWS))
            gap = gap2.predict(x).to_numpy().reshape(n, DRAWS).clip(0)
            ov = ov + new
        x = pd.DataFrame({"edge": (ov - first11[:, None]).ravel(), "before": np.repeat(d.before.to_numpy(), DRAWS), "age": np.repeat(age, DRAWS), "k": k})
        share = (mm.predict(x).to_numpy().reshape(n, DRAWS) + noise * luck).clip(0, 0.95)
        # Points come from being better than the backup who would play instead. If he is not, the backup plays.
        extra = share * (ov - backup[:, None]).clip(0) / 11 * L["goals"][s] * 38 * pts_goal
        results += (expected_money(base[:, None] + extra, sd, curve) - before[:, None]) / (1 + RATE) ** (k + 1)
        wages += extra_pay / (1 + RATE) ** (k + 1)
        minutes.append(share.mean(1))
        ratings.append(ov.mean(1))
        points.append(extra.mean(1))
    # one more year of development, then sold with two years left on a five-year contract
    x = pd.DataFrame({"age": np.repeat(d.age.to_numpy() + HOLD - 1, DRAWS).clip(15.1, 44.9), "gap": gap.ravel(), "ov": ov.ravel()})
    ov = ov + step.predict(x).to_numpy().reshape(n, DRAWS) + rng.normal(0, np.sqrt(step.scale), (n, DRAWS))
    gap = gap2.predict(x).to_numpy().reshape(n, DRAWS).clip(0)
    fees, exits = L["fees"][L["fees"].season < s], L["exits"][L["exits"].season < s]
    fm = fee_design().fit(fees, fees.y)
    lm = LogisticRegression(max_iter=1000).fit(exits[["age", "ov"]] - [27, 75], exits.paid)
    out_age = np.repeat(d.age.to_numpy() + HOLD, DRAWS)
    x = pd.DataFrame({"ov": ov.ravel().clip(fees.ov.min(), fees.ov.quantile(.999)), "gap": gap.ravel(), "age": out_age.clip(fees.age.min(), fees.age.quantile(.999)), "years_left": 2.0, "pl": 1,
                      "position": np.repeat(d.position.to_numpy(), DRAWS), "season": fees.season.max()})
    chance = lm.predict_proba(pd.DataFrame({"age": out_age - 27, "ov": ov.ravel() - 75}))[:, 1]
    resale = (fm.predict(x) * chance).reshape(n, DRAWS) / (1 + RATE) ** HOLD
    total = results + resale - wages[:, None]
    # What one league point would have to be worth for the fee to pay for itself
    need = d.fee.to_numpy() + wages - resale.mean(1)
    pts = sum(p / (1 + RATE) ** (k + 1) for k, p in enumerate(points))
    lo, hi = np.quantile(total, [.1, .9], axis=1)
    return d.assign(club_points=base, spread=sd, point_rate=L["goals"][s] * 38 * pts_goal / 11, backup=backup, rating_now=now_rating, rating_avg=np.mean(ratings, 0), minutes_share=np.mean(minutes, 0), points=np.mean(points, 0), results=results.mean(1), wages=wages, wage_year=paid, resale=resale.mean(1),
                    worth=total.mean(1), lo=lo, hi=hi, points_total=pts, need=need, euro_per_point=(expected_money(base + 1, sd, curve) - before))


def load(c):
    w, levels = ea_wages(c), club_levels(c)
    fees, exits = resale_history(c)
    return {"goals": goals_per_rating_point(c), "tables": tables(c), "money": pd.read_csv(ROOT / "data/ref/pl_money.csv").assign(i=lambda d: d.season).set_index("i"),
            "levels": levels, "steps": rating_steps(c), "season_steps": season_steps(c, levels), "minutes": minutes_history(c, levels), "wages": w, "scale": wage_scale(w), "fees": fees, "exits": exits}


def main():
    c = con()
    L, d = load(c), signings(c)
    print(f"{len(d)} signings, {d.ov.notna().sum()} with a rating")
    d = d[d.ov.notna() & d.club_id.isin(L["tables"].club)]
    out = pd.concat([value_season(s, g.reset_index(drop=True), L) for s, g in d.groupby("season")])
    out.round(4).to_csv(ROOT / "data" / "worth.csv", index=False)
    print({k: round(v, 3) for k, v in L["goals"].items()}, L["scale"].round(2).to_dict())
    return out


if __name__ == "__main__":
    main()
