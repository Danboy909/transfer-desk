"""Data-quality checks on the built database. Run: python -m pytest"""
from pathlib import Path
import duckdb
import pytest

DB = Path(__file__).resolve().parent.parent / "data" / "transfers.duckdb"


@pytest.fixture(scope="module")
def con():
    c = duckdb.connect(str(DB), read_only=True)
    yield c
    c.close()


def one(con, sql):
    return con.execute(sql).fetchall()[0][0]


def test_eight_target_leagues_have_every_season(con):
    rows = con.execute("""SELECT league_id, count(DISTINCT season) FROM club_seasons JOIN leagues USING (league_id)
                          WHERE tier <> 'Other' GROUP BY 1""").fetchall()
    assert len(rows) == 8 and all(n == 14 for _, n in rows)


def test_league_sizes_are_plausible(con):
    assert one(con, """SELECT count(*) FROM (SELECT league_id, season, count(*) n FROM club_seasons
                       JOIN leagues USING (league_id) WHERE tier <> 'Other' GROUP BY ALL HAVING n NOT BETWEEN 16 AND 20)""") == 0


def test_features_have_one_row_per_paid_transfer(con):
    assert one(con, "SELECT count(*) - count(DISTINCT transfer_id) FROM transfer_features") == 0
    assert one(con, """SELECT count(*) FROM transfers t JOIN club_seasons c ON c.club_id = t.to_club_id AND c.season = t.season
                       JOIN leagues l USING (league_id) WHERE l.tier <> 'Other' AND move_type = 'paid'
                       AND t.season BETWEEN 2013 AND 2025""") == one(con, "SELECT count(*) FROM transfer_features")


def test_no_information_from_the_future(con):
    assert one(con, "SELECT count(*) FROM transfer_features WHERE last_game_used >= transfer_date") == 0
    assert one(con, "SELECT count(*) FROM transfer_features WHERE pre_value_date > transfer_date - 30") == 0


def test_values_in_range(con):
    assert one(con, "SELECT count(*) FROM transfer_features WHERE age NOT BETWEEN 15 AND 42") == 0
    assert one(con, "SELECT count(*) FROM transfer_features WHERE fee_eur <= 0 OR fee_eur > 250e6") == 0
    assert one(con, "SELECT count(*) FROM transfer_features WHERE ga_pctile NOT BETWEEN 0 AND 1") == 0


@pytest.mark.parametrize("player,to_league,fee_m", [
    ("Jude Bellingham", "ES1", 127.0), ("Declan Rice", "GB1", 116.6), ("Neymar", "FR1", 222.0),
    ("Eden Hazard", "ES1", 120.8), ("Gareth Bale", "ES1", 101.0), ("Mesut Özil", "GB1", 47.0)])   # retired: missing before the second log
def test_known_deals(con, player, to_league, fee_m):
    fees = [r[0] for r in con.execute("SELECT fee_eur / 1e6 FROM transfer_features WHERE player_name = ? AND to_league = ?",
                                      [player, to_league]).fetchall()]
    assert any(abs(f - fee_m) < 0.5 for f in fees)


def test_known_loan_is_not_a_free_transfer(con):
    # Mbappé joined PSG on loan in 2017, a year before the EUR 180m deal
    assert one(con, """SELECT move_type FROM transfers JOIN players USING (player_id)
                       WHERE name = 'Kylian Mbappé' AND season = 2017 AND transfer_date < '2018-01-01'""") == "loan"


@pytest.mark.parametrize("player,season,expected", [
    ("Declan Rice", 2023, True),
    ("David Raya", 2024, True),         # Spanish, trained at Blackburn
    ("Eric Dier", 2014, False),         # English, trained at Sporting in Portugal
    ("Kevin De Bruyne", 2015, False),
    ("Wilson Odobert", 2024, False)])   # one year into his time in England when sold
def test_homegrown_follows_training_not_passport(con, player, season, expected):
    assert one(con, f"""SELECT is_homegrown FROM transfer_features
                        WHERE player_name = '{player}' AND season = {season}""") is expected


def test_season_stats_come_from_a_finished_season(con):
    assert one(con, "SELECT count(*) FROM transfer_features WHERE form_season >= season") == 0


def test_homegrown_never_counts_days_after_the_transfer(con):
    assert one(con, """SELECT count(*) FROM homegrown JOIN paid_transfers USING (transfer_id)
                       WHERE days_english > date_diff('day', date_of_birth + INTERVAL 9 YEAR, transfer_date) + 1""") == 0


def test_model_sample_avoids_survivorship_bias(con):
    # every league-season we model must have history for at least 3 in 4 regulars
    assert one(con, """SELECT min(share_with_history) FROM coverage
                       WHERE season >= (SELECT min(season) FROM transfer_features WHERE in_model_sample)""") >= 0.85


def test_every_contract_snapshot_was_read(con):
    # the archive changes date format in May 2023; a parser once dropped everything after it
    assert one(con, "SELECT min(ok) FROM (SELECT count(contract_end) / count(*) AS ok FROM raw.contract_snapshots GROUP BY snapshot)") > 0.99


def test_contracts_and_ratings_predate_the_deal(con):
    assert one(con, "SELECT count(*) FROM transfer_features WHERE contract_end <= transfer_date OR ea_date >= transfer_date") == 0


def test_two_contract_sources_agree(con):
    assert one(con, """SELECT avg((abs(years_left_snapshot - years_left_ea) < .5)::INT) FROM contract_before_transfer
                       WHERE years_left_snapshot IS NOT NULL AND years_left_ea IS NOT NULL""") > 0.85


def test_homegrown_estimate_matches_official_lists(con):
    assert one(con, "SELECT avg((official = estimate)::INT) FROM homegrown WHERE official IS NOT NULL AND estimate IS NOT NULL") > 0.97


def test_merging_two_logs_created_no_double_deals(con):
    assert one(con, """SELECT count(*) FROM transfers a JOIN transfers b ON a.player_id = b.player_id AND a.to_club_id = b.to_club_id AND a.transfer_id < b.transfer_id
                       WHERE a.fee_eur > 0 AND b.fee_eur > 0 AND a.source <> b.source AND b.transfer_date - a.transfer_date < 200""") == 0
