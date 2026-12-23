"""Checks on the fund backtest and club trading. Run after src/market.py."""
from pathlib import Path
import json
import duckdb
import pytest

ROOT = Path(__file__).resolve().parent.parent
market = json.loads((ROOT / "results" / "market.json").read_text())


@pytest.fixture(scope="module")
def con():
    db = next((ROOT / "data").glob("*.duckdb"), None)
    if db is None:
        pytest.skip("database not built")
    return duckdb.connect(str(db), read_only=True)


def test_fund_covers_every_summer_and_mostly_wins():
    years = market["fund"]["years"]
    assert [y["bought"] for y in years] == list(range(2020, 2026))
    assert sum(y["model_pct"] > y["pool_pct"] for y in years) >= 5


def test_cash_returns_use_real_fees_only(con):
    # recompute England from the transfer log itself
    cost, back = con.execute("SELECT sum(cost), sum(cash_back) FROM signing_cash WHERE league_id = 'GB1' AND status <> 'still there or unknown'").fetchall()[0]
    assert market["cash_back"]["by_league"]["GB1"]["per_euro"] == pytest.approx(back / cost, abs=0.01)
    assert con.execute("SELECT count(*) FROM signing_cash s WHERE cash_back > 0 AND NOT EXISTS (FROM transfers t WHERE t.player_id = s.player_id AND t.from_club_id = s.club_id AND t.fee_eur = s.cash_back)").fetchall()[0][0] == 0


def test_every_fund_pick_follows_the_rules():
    for y in market["fund"]["years"]:
        assert len(y["picks"]) == 20
        assert all(2 <= p["from"] <= 30 for p in y["picks"])


def test_fund_average_is_the_mean_of_its_years():
    f = market["fund"]
    assert f["avg_model_pct"] == pytest.approx(sum(y["model_pct"] for y in f["years"]) / 6, abs=0.1)


def test_club_multiples_match_their_own_totals():
    for c in market["trading"]:
        # published totals are rounded to €0.1m, which matters for clubs that spend very little
        lo, hi = (c["back_m"] - 0.05) / (c["cost_m"] + 0.05), (c["back_m"] + 0.05) / (c["cost_m"] - 0.05)
        assert lo - 0.005 <= c["multiple"] <= hi + 0.005, c["club"]
        assert c["cash_m"] <= c["back_m"] + 0.1


def test_every_paid_signing_is_counted_once(con):
    n, unique = con.execute("select count(*), count(distinct transfer_id) from signing_outcomes").fetchall()[0]
    assert n == unique == sum(market["trading_status"].values())


def test_no_matches_after_30_june_in_player_features(con):
    # 2019/20 ran into August; those matches must not reach features dated June 2020
    leaked, = con.execute("""
        with allowed as (
            select player_id, sum(minutes_played) as m from raw.appearances a join raw.games g using (game_id)
            where g.season = 2019 and a.date <= date '2020-06-30' group by 1)
        select count(*) from player_value_features f left join allowed using (player_id)
        where f.season = 2019 and f.minutes > coalesce(m, 0)""").fetchall()[0]
    assert leaked == 0
