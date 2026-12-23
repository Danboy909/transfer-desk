-- Stage 1.2: normalised tables. A "season" is its starting year: 2025 = 2025/26.

CREATE TABLE leagues (
    league_id TEXT PRIMARY KEY, name TEXT NOT NULL, country TEXT NOT NULL,
    tier TEXT NOT NULL CHECK (tier IN ('Big 5', 'Feeder', 'Other'))
);
INSERT INTO leagues
SELECT competition_id, name, country_name,
       CASE WHEN competition_id IN ('GB1','ES1','IT1','L1','FR1') THEN 'Big 5'
            WHEN competition_id IN ('NL1','PO1','BE1')            THEN 'Feeder'
            ELSE 'Other' END
FROM raw.competitions WHERE sub_type = 'first_tier';

-- Clubs come from the transfer log too: most sellers are not in our 8 leagues.
CREATE TABLE clubs (club_id BIGINT PRIMARY KEY, name TEXT NOT NULL);
INSERT INTO clubs
SELECT club_id, coalesce(max(name) FILTER (src = 1), max(name)) FROM (
    SELECT club_id, name, 1 AS src FROM raw.clubs
    UNION ALL SELECT from_club_id, from_club_name, 2 FROM raw.transfer_log
    UNION ALL SELECT to_club_id,   to_club_name,   2 FROM raw.transfer_log
    UNION ALL SELECT home_club_id, home_club_name, 3 FROM raw.games
    UNION ALL SELECT away_club_id, away_club_name, 3 FROM raw.games
) WHERE club_id IS NOT NULL AND name IS NOT NULL
GROUP BY club_id;

-- Which league was each club in, each season? Taken from fixtures actually
-- played, because raw.clubs only knows a club's latest league.
CREATE TABLE club_seasons (
    club_id BIGINT REFERENCES clubs, season INT, league_id TEXT REFERENCES leagues,
    games INT, points_per_game DOUBLE, goal_diff_per_game DOUBLE,
    PRIMARY KEY (club_id, season)
);
INSERT INTO club_seasons
WITH sides AS (
    SELECT home_club_id AS club_id, season, competition_id, home_club_goals AS gf, away_club_goals AS ga FROM raw.games
    UNION ALL
    SELECT away_club_id, season, competition_id, away_club_goals, home_club_goals FROM raw.games
)
SELECT club_id, season, competition_id, count(*),
       avg(CASE WHEN gf > ga THEN 3 WHEN gf = ga THEN 1 ELSE 0 END), avg(gf - ga)
FROM sides JOIN leagues l ON l.league_id = competition_id
WHERE club_id IN (SELECT club_id FROM clubs)
GROUP BY ALL;

CREATE TABLE players (
    player_id BIGINT PRIMARY KEY, name TEXT NOT NULL, date_of_birth DATE,
    citizenship TEXT, position TEXT, sub_position TEXT, foot TEXT, height_cm INT,
    contract_expires_snapshot DATE   -- as of mid-2026 ONLY. Never use on past transfers.
);
INSERT INTO players
SELECT player_id, name, date_of_birth::DATE, country_of_citizenship,
       nullif(position, 'Missing'), sub_position, foot, height_in_cm, contract_expiration_date::DATE
FROM raw.players;

CREATE TABLE valuations (
    player_id BIGINT REFERENCES players, valued_on DATE, value_eur BIGINT,
    PRIMARY KEY (player_id, valued_on)
);
INSERT INTO valuations
SELECT player_id, date, max(market_value_in_eur) FROM raw.player_valuations
WHERE market_value_in_eur > 0 AND player_id IN (SELECT player_id FROM players)
GROUP BY ALL;

-- One row per player, season and league.
CREATE TABLE player_seasons (
    player_id BIGINT REFERENCES players, season INT, league_id TEXT REFERENCES leagues,
    games INT, minutes INT, goals INT, assists INT,
    PRIMARY KEY (player_id, season, league_id)
);
INSERT INTO player_seasons
SELECT a.player_id, g.season, g.competition_id, count(*), sum(a.minutes_played), sum(a.goals), sum(a.assists)
FROM raw.appearances a JOIN raw.games g USING (game_id) JOIN leagues l ON l.league_id = g.competition_id
WHERE a.player_id IN (SELECT player_id FROM players)
GROUP BY ALL;

-- The source marks loans, loan returns and free transfers all as a fee of 0,
-- and undisclosed fees and internal promotions as NULL. The second log names loans
-- outright. Without that label, a 0-fee move reversed within ~2.5 years is a loan.
-- The second log writes undisclosed fees as 0 too, so those get their own type.
CREATE TABLE transfers (
    transfer_id INT PRIMARY KEY, player_id BIGINT REFERENCES players,
    transfer_date DATE, season INT,
    from_club_id BIGINT REFERENCES clubs, to_club_id BIGINT REFERENCES clubs,
    fee_eur DOUBLE,
    move_type TEXT CHECK (move_type IN ('paid','loan','loan_return','free','undisclosed_or_internal','free_or_undisclosed')),
    source TEXT
);
INSERT INTO transfers
WITH d AS (
    FROM raw.transfer_log WHERE transfer_date <= DATE '2026-07-06' AND player_id IN (SELECT player_id FROM players)
    AND from_club_id IN (SELECT club_id FROM clubs) AND to_club_id IN (SELECT club_id FROM clubs)
), zero AS (SELECT * FROM d WHERE transfer_fee = 0)
SELECT row_number() OVER (ORDER BY transfer_date, player_id, from_club_id, to_club_id), player_id, transfer_date, season,
       from_club_id, to_club_id, transfer_fee,
       CASE WHEN transfer_fee > 0 THEN 'paid'
            WHEN kind = 'Loan' THEN 'loan'
            WHEN kind = 'Return from loan' THEN 'loan_return'
            WHEN transfer_fee IS NULL THEN 'undisclosed_or_internal'
            WHEN EXISTS (FROM zero r WHERE r.player_id = d.player_id AND r.from_club_id = d.to_club_id
                         AND r.to_club_id = d.from_club_id
                         AND r.transfer_date > d.transfer_date AND r.transfer_date <= d.transfer_date + 900) THEN 'loan'
            WHEN EXISTS (FROM zero r WHERE r.player_id = d.player_id AND r.from_club_id = d.to_club_id
                         AND r.to_club_id = d.from_club_id
                         AND r.transfer_date < d.transfer_date AND r.transfer_date >= d.transfer_date - 900) THEN 'loan_return'
            WHEN source = 'extra' AND to_club_id NOT IN (123, 515) THEN 'free_or_undisclosed'   -- 123 retired, 515 without a club
            ELSE 'free' END, source
FROM d;
