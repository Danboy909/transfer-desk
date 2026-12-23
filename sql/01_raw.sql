-- Stage 1.1: load the source files untouched into a `raw` schema.
CREATE SCHEMA raw;
CREATE TABLE raw.players           AS FROM read_csv_auto('data/raw/players.csv.gz');
CREATE TABLE raw.clubs             AS FROM read_csv_auto('data/raw/clubs.csv.gz');
CREATE TABLE raw.competitions      AS FROM read_csv_auto('data/raw/competitions.csv.gz');
CREATE TABLE raw.games             AS FROM read_csv_auto('data/raw/games.csv.gz');
CREATE TABLE raw.appearances       AS FROM read_csv_auto('data/raw/appearances.csv.gz');
CREATE TABLE raw.player_valuations AS FROM read_csv_auto('data/raw/player_valuations.csv.gz');
CREATE TABLE raw.transfers         AS FROM read_csv_auto('data/raw/transfers.csv.gz');
CREATE TABLE raw.english_clubs     AS FROM read_csv('data/ref/english_clubs.csv', header = true, delim = '|');
