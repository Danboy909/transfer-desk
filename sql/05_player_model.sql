-- Stage 3 input: one row per regular player per season, with their value at season end.
-- Valuations exist for retired players too, so this table has no survivorship problem.
CREATE TABLE player_value_features AS
WITH apps AS (
    SELECT a.player_id, g.season, a.player_club_id AS club_id, a.minutes_played, a.goals, a.assists, l.league_id,
           a.competition_id IN ('CL', 'EL', 'UCOL') AS europe
    FROM raw.appearances a JOIN raw.games g USING (game_id) LEFT JOIN leagues l ON l.league_id = g.competition_id
    WHERE a.competition_id NOT IN ('FIWC', 'AFCN')
      -- 2019/20 ran into August 2020. Without this, a June 2020 price would be compared with July football.
      AND a.date <= make_date(g.season + 1, 6, 30)
), club_form AS (
    SELECT club_id, season, avg(CASE WHEN gf > ga THEN 3 WHEN gf = ga THEN 1 ELSE 0 END) AS points_per_game, avg(gf - ga) AS goal_diff_per_game
    FROM (SELECT home_club_id AS club_id, season, competition_id, date, home_club_goals AS gf, away_club_goals AS ga FROM raw.games
          UNION ALL SELECT away_club_id, season, competition_id, date, away_club_goals, home_club_goals FROM raw.games) s
    JOIN leagues l ON l.league_id = s.competition_id WHERE date <= make_date(season + 1, 6, 30) GROUP BY ALL
), club AS (    -- the league club they played most for
    SELECT player_id, season, club_id, league_id, sum(minutes_played) AS m FROM apps WHERE league_id IS NOT NULL GROUP BY player_id, season, club_id, league_id
    QUALIFY row_number() OVER (PARTITION BY player_id, season ORDER BY m DESC, club_id) = 1
), tot AS (
    SELECT player_id, season, coalesce(sum(minutes_played) FILTER (league_id IS NOT NULL), 0) AS league_minutes,
           sum(minutes_played) AS minutes, sum(goals) AS goals, sum(assists) AS assists,
           coalesce(sum(minutes_played) FILTER (europe), 0) AS europe_minutes
    FROM apps GROUP BY ALL
), form AS (
    SELECT *, 90.0 * goals / minutes AS g90, 90.0 * assists / minutes AS a90,
           CASE WHEN lag(season) OVER w = season - 1 THEN lag(minutes) OVER w ELSE 0 END AS prev_minutes,
           CASE WHEN lag(season) OVER w = season - 1 THEN lag(goals + assists) OVER w ELSE 0 END AS prev_ga
    FROM tot WHERE minutes > 0 WINDOW w AS (PARTITION BY player_id ORDER BY season)
), ratings AS (   -- the EA edition out during that season, so set before the season finished
    SELECT l.player_id, year(e.as_of) - (month(e.as_of) < 7)::INT AS season, arg_min(e.overall, e.as_of) AS ea_overall, arg_min(e.defending, e.as_of) AS ea_defending, arg_min(e.gk, e.as_of) AS ea_goalkeeping
    FROM ea_links l JOIN raw.ea_ratings e USING (ea_id) GROUP BY ALL
), base AS (
    SELECT f.*, r.ea_overall, r.ea_defending, r.ea_goalkeeping, c.club_id, c.league_id, p.name, p.position, p.sub_position, p.foot, p.height_cm, p.citizenship,
           p.contract_expires_snapshot, date_diff('day', p.date_of_birth, make_date(f.season + 1, 6, 30)) / 365.25 AS age,
           cs.points_per_game AS club_ppg, cs.goal_diff_per_game AS club_gd, make_date(f.season + 1, 6, 30) AS season_end
    FROM form f JOIN club c USING (player_id, season) JOIN leagues l USING (league_id) JOIN players p USING (player_id)
    JOIN club_form cs ON cs.club_id = c.club_id AND cs.season = f.season
    LEFT JOIN ratings r ON r.player_id = f.player_id AND r.season = f.season
    WHERE l.tier <> 'Other' AND f.league_minutes >= 900 AND p.date_of_birth IS NOT NULL AND p.position IS NOT NULL
)
SELECT b.*, k.name AS club, v.value_eur, v.valued_on
FROM base b JOIN clubs k ON k.club_id = b.club_id
ASOF JOIN valuations v ON v.player_id = b.player_id AND v.valued_on <= b.season_end
WHERE v.valued_on > b.season_end - 180;
