-- January forecast training data. Our source stops in mid-2026, so a January 2027
-- forecast can only use what was known six months earlier. Every past deal is given
-- the same handicap: market value as of 30 June and stats from the season before.
CREATE TABLE stale_transfer_features AS
WITH t AS (SELECT * FROM transfer_features WHERE season >= 2021)
SELECT t.transfer_id, t.player_name, t.season, t.is_winter, t.transfer_date, t.fee_eur, t.age, t.to_league,
       v.value_eur AS june_value_eur, t.pre_value_eur AS fresh_value_eur,
       p.sub_position, p.league_id AS last_league, p.minutes, p.g90, p.a90, p.europe_minutes, p.prev_minutes, p.club_ppg
FROM t ASOF JOIN valuations v ON v.player_id = t.player_id AND v.valued_on <= make_date(t.season, 6, 30)
JOIN player_value_features p ON p.player_id = t.player_id AND p.season = t.season - 1;
