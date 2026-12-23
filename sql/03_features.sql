-- Stage 1.3: analytical features. Rule for everything here: a transfer may only
-- see information dated BEFORE the transfer. No peeking at the future.

-- League strength: typical (geometric mean) value of a regular in that league,
-- relative to the Premier League in the same season (PL = 1.0).
CREATE TABLE league_strength AS
WITH regulars AS (
    SELECT ps.league_id, ps.season, v.value_eur
    FROM player_seasons ps
    ASOF JOIN valuations v ON v.player_id = ps.player_id AND v.valued_on <= make_date(ps.season + 1, 6, 30)
    WHERE ps.minutes >= 900
), m AS (SELECT league_id, season, exp(avg(ln(value_eur))) AS typical_value_eur FROM regulars GROUP BY ALL)
SELECT *, typical_value_eur / max(typical_value_eur) FILTER (league_id = 'GB1') OVER (PARTITION BY season) AS strength
FROM m;

-- Season form with window functions: LAG for growth, PERCENT_RANK so a
-- defender's output is ranked against defenders in the same league, not strikers.
CREATE TABLE player_season_form AS
WITH base AS (
    SELECT ps.*, p.position, 90.0 * (goals + assists) / nullif(minutes, 0) AS ga_per90
    FROM player_seasons ps JOIN players p USING (player_id)
), totals AS (
    SELECT player_id, season, sum(minutes) AS season_minutes FROM player_seasons GROUP BY ALL
), growth AS (
    SELECT *, CASE WHEN lag(season) OVER w = season - 1 THEN season_minutes - lag(season_minutes) OVER w END AS minutes_change
    FROM totals WINDOW w AS (PARTITION BY player_id ORDER BY season)
), ranked AS (
    SELECT player_id, season, league_id,
           percent_rank() OVER (PARTITION BY position, season, league_id ORDER BY ga_per90) AS ga_pctile
    FROM base WHERE minutes >= 450 AND position IS NOT NULL
)
SELECT b.*, r.ga_pctile, g.season_minutes, g.minutes_change
FROM base b LEFT JOIN ranked r USING (player_id, season, league_id) JOIN growth g USING (player_id, season);

-- Paid transfers into one of the 8 target leagues.
CREATE TABLE paid_transfers AS
SELECT t.*, p.date_of_birth, b.league_id AS to_league
FROM transfers t JOIN players p USING (player_id)
JOIN club_seasons b ON b.club_id = t.to_club_id AND b.season = t.season
JOIN leagues l ON l.league_id = b.league_id AND l.tier <> 'Other'
WHERE t.move_type = 'paid' AND t.season BETWEEN 2013 AND 2025;

-- Homegrown (estimate), as things stood on the day of the transfer.
-- Premier League rule: 3 seasons / 36 months registered with an English or Welsh
-- club before the end of the season you turn 21. It depends on training, NOT on
-- nationality. Rebuilt here from career history.
-- Assumption: a player was at their first recorded club from age 12.
CREATE TABLE homegrown AS
WITH moves AS (
    SELECT t.player_id, t.transfer_date, t.from_club_name, t.to_club_name, p.date_of_birth AS dob,
           make_date(year(p.date_of_birth) + 21 + (month(p.date_of_birth) >= 7)::INT, 6, 30) AS cutoff,
           lead(t.transfer_date) OVER w AS next_date, row_number() OVER w AS n
    FROM raw.transfers t JOIN players p USING (player_id)
    WHERE p.date_of_birth IS NOT NULL
    WINDOW w AS (PARTITION BY t.player_id ORDER BY t.transfer_date, (t.transfer_fee IS NULL))
), spells AS (
    SELECT player_id, to_club_name AS club, transfer_date AS d0, coalesce(next_date, DATE '2026-07-06') AS d1, dob, cutoff FROM moves
    UNION ALL
    SELECT player_id, from_club_name, (dob + INTERVAL 12 YEAR)::DATE, transfer_date, dob, cutoff FROM moves WHERE n = 1
), clipped AS (
    SELECT t.transfer_id,
           trim(regexp_replace(s.club, '\s*(U1[0-9]|U2[0-3]|Yth\.?|Youth|Aca\.?|Acad\.?|Academy|Res\.?|Reserves|B)$', '')) AS base_name,
           greatest(0, date_diff('day', greatest(s.d0, (s.dob + INTERVAL 9 YEAR)::DATE), least(s.d1, s.cutoff, t.transfer_date))) AS days
    FROM paid_transfers t JOIN spells s USING (player_id)
)
SELECT transfer_id, sum(days) AS days_known,
       coalesce(sum(days) FILTER (base_name IN (SELECT base_name FROM raw.english_clubs)), 0) AS days_english,
       -- 1000 days, not 1095: three seasons run August to May
       CASE WHEN days_english >= 1000 THEN true WHEN days_known >= 1000 THEN false END AS is_homegrown
FROM clipped GROUP BY transfer_id;

-- The analysis table: one row per PAID transfer into one of the 8 leagues.
CREATE TABLE transfer_features AS
WITH paid AS (
    SELECT t.*, p.name AS player_name, p.position, p.sub_position, p.citizenship, p.foot, p.height_cm,
           date_diff('day', p.date_of_birth, t.transfer_date) / 365.25 AS age,
           -- Season-level stats always come from the season BEFORE the transfer season.
           -- Using the current season would show January deals the rest of that season.
           t.season - 1 AS form_season
    FROM paid_transfers t JOIN players p USING (player_id)
), form AS (   -- all club football in the 365 days before the move
    SELECT t.transfer_id, sum(a.minutes_played) AS minutes_365, sum(a.goals) AS goals_365, sum(a.assists) AS assists_365,
           coalesce(sum(a.minutes_played) FILTER (a.competition_id IN ('CL','EL','UCOL')), 0) AS europe_minutes_365,
           max(a.date) AS last_game_used
    FROM paid t JOIN raw.appearances a ON a.player_id = t.player_id
     AND a.date < t.transfer_date AND a.date >= t.transfer_date - 365
    WHERE a.competition_id NOT IN ('FIWC','AFCN')
    GROUP BY ALL
), season_pct AS (
    SELECT player_id, season, arg_max(ga_pctile, minutes) AS ga_pctile, any_value(minutes_change) AS minutes_change
    FROM player_season_form GROUP BY ALL
), pre_value AS (   -- last valuation at least 30 days old, so the deal itself is not priced in
    SELECT t.transfer_id, v.value_eur, v.valued_on
    FROM paid t ASOF JOIN valuations v ON v.player_id = t.player_id AND v.valued_on <= t.transfer_date - 30
)
SELECT t.transfer_id, t.player_id, t.player_name, t.transfer_date, t.season, t.form_season,
       month(t.transfer_date) IN (1, 2) AS is_winter,
       fc.name AS from_club, tc.name AS to_club, t.from_club_id, t.to_club_id,
       coalesce(cur.league_id, prev.league_id) AS from_league, t.to_league,
       t.fee_eur, pv.value_eur AS pre_value_eur, pv.valued_on AS pre_value_date,
       t.age, t.position, t.sub_position, t.foot, t.height_cm, t.citizenship,
       t.citizenship = 'England' AS is_english, h.is_homegrown,
       f.minutes_365, f.goals_365, f.assists_365, f.europe_minutes_365, f.last_game_used,
       90.0 * (f.goals_365 + f.assists_365) / nullif(f.minutes_365, 0) AS ga_per90_365,
       sp.ga_pctile, sp.minutes_change,
       prev.points_per_game AS seller_ppg,
       ls.strength AS seller_league_strength,
       -- Real playing data and a selling club in a covered top division.
       coalesce(f.minutes_365 >= 450 AND coalesce(cur.league_id, prev.league_id) IS NOT NULL
                AND t.age IS NOT NULL AND t.position IS NOT NULL, false) AS has_full_data,
       -- Main sample: 2021/22 on. The source has no history for players who stopped
       -- before 2023, so earlier seasons over-represent long careers (see README).
       has_full_data AND t.season >= 2021 AS in_model_sample
FROM paid t
JOIN clubs fc ON fc.club_id = t.from_club_id JOIN clubs tc ON tc.club_id = t.to_club_id
-- winter: the league they were in at the time; summer: the season just finished
LEFT JOIN club_seasons cur  ON cur.club_id  = t.from_club_id AND cur.season  = t.season AND t.transfer_date >= make_date(t.season, 10, 1)
LEFT JOIN club_seasons prev ON prev.club_id = t.from_club_id AND prev.season = t.season - 1
LEFT JOIN form f USING (transfer_id)
LEFT JOIN season_pct sp ON sp.player_id = t.player_id AND sp.season = t.form_season
LEFT JOIN pre_value pv USING (transfer_id)
LEFT JOIN homegrown h USING (transfer_id)
LEFT JOIN league_strength ls ON ls.league_id = coalesce(cur.league_id, prev.league_id) AND ls.season = t.form_season;

-- How much of each season's playing population has any transfer history?
CREATE TABLE coverage AS
SELECT season, league_id, count(DISTINCT player_id) AS regulars,
       avg((player_id IN (SELECT player_id FROM raw.transfers))::INT) AS share_with_history
FROM player_seasons JOIN leagues USING (league_id) WHERE tier <> 'Other' AND minutes >= 900 GROUP BY ALL;
