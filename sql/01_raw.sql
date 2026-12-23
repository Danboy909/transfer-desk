-- Stage 1.1: load the source files untouched into a `raw` schema.
CREATE SCHEMA raw;
CREATE TABLE raw.players           AS FROM read_csv_auto('data/raw/players.csv.gz');
CREATE TABLE raw.clubs             AS FROM read_csv_auto('data/raw/clubs.csv.gz');
CREATE TABLE raw.competitions      AS FROM read_csv_auto('data/raw/competitions.csv.gz');
CREATE TABLE raw.games             AS FROM read_csv_auto('data/raw/games.csv.gz');
CREATE TABLE raw.appearances       AS FROM read_csv_auto('data/raw/appearances.csv.gz');
CREATE TABLE raw.player_valuations AS FROM read_csv_auto('data/raw/player_valuations.csv.gz');
CREATE TABLE raw.transfers         AS FROM read_csv_auto('data/raw/transfers.csv.gz');
-- Players who died while under contract. Their signings are left out wherever the study asks what a club got back.
CREATE TABLE raw.deaths            AS FROM read_csv('data/ref/deaths.csv', header = true);
CREATE TABLE raw.english_clubs     AS FROM read_csv('data/ref/english_clubs.csv', header = true, delim = '|');

-- Extra sources, tidied by src/sources.py
CREATE TABLE raw.transfer_history   AS FROM read_csv('data/raw/transfer_history.csv.gz', types = {'transfer_date': 'DATE', 'fee': 'DOUBLE'}, sample_size = -1);
CREATE TABLE raw.contract_snapshots AS SELECT snapshot::DATE AS snapshot, player_id, club_id, try_cast(contract_end AS DATE) AS contract_end
                                       FROM read_csv('data/raw/contract_snapshots.csv.gz', types = {'contract_end': 'VARCHAR'});
CREATE TABLE raw.ea_ratings         AS FROM read_csv('data/raw/ea_ratings.csv.gz', sample_size = -1);
CREATE TABLE raw.pl_squad_lists     AS FROM read_csv('data/raw/pl_squad_lists.csv.gz');

-- One transfer log from two. The main source is kept as it is and wins every conflict;
-- the second adds deals it doesn't have, mostly players who retired before 2023.
CREATE TABLE raw.transfer_log AS
WITH main AS (
    SELECT player_id, transfer_date, 2000 + left(transfer_season, 2)::INT AS season, from_club_id, to_club_id, from_club_name, to_club_name, transfer_fee
    FROM raw.transfers
    QUALIFY row_number() OVER (PARTITION BY player_id, transfer_date, from_club_id, to_club_id ORDER BY transfer_fee DESC NULLS LAST) = 1
), extra AS (
    FROM raw.transfer_history
    QUALIFY row_number() OVER (PARTITION BY player_id, transfer_date, from_club_id, to_club_id ORDER BY fee DESC NULLS LAST) = 1
), club_names AS (   -- the main source's spelling, so clubs have one name
    SELECT club_id, max(name) AS name FROM (SELECT from_club_id AS club_id, from_club_name AS name FROM raw.transfers UNION ALL SELECT to_club_id, to_club_name FROM raw.transfers) GROUP BY 1
), same_move AS (
    SELECT m.player_id, m.transfer_date, m.from_club_id, m.to_club_id, any_value(e.kind) AS kind
    FROM main m JOIN extra e ON e.player_id = m.player_id AND e.from_club_id = m.from_club_id AND e.to_club_id = m.to_club_id
     AND abs(date_diff('day', e.transfer_date, m.transfer_date)) <= 7 GROUP BY ALL
), new_moves AS (
    SELECT e.* FROM extra e
    WHERE NOT EXISTS (FROM main m WHERE m.player_id = e.player_id AND m.to_club_id = e.to_club_id
                      AND ((m.from_club_id = e.from_club_id AND abs(date_diff('day', e.transfer_date, m.transfer_date)) <= 45)
                        OR (m.transfer_fee > 0 AND e.fee > 0 AND abs(date_diff('day', e.transfer_date, m.transfer_date)) <= 200)))
)
SELECT m.*, s.kind, 'main' AS source FROM main m LEFT JOIN same_move s USING (player_id, transfer_date, from_club_id, to_club_id)
UNION ALL
SELECT n.player_id, n.transfer_date, n.season, n.from_club_id, n.to_club_id, coalesce(f.name, n.from_club_name), coalesce(t.name, n.to_club_name), n.fee, n.kind, 'extra'
FROM new_moves n LEFT JOIN club_names f ON f.club_id = n.from_club_id LEFT JOIN club_names t ON t.club_id = n.to_club_id;
