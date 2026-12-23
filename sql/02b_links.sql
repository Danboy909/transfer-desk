-- Stage 1.2b: match players across sources. Names differ, so a match needs the same
-- date of birth AND a shared name, and must be the best match in both directions.
CREATE TABLE ea_links AS
WITH people AS (
    SELECT ea_id, dob, strip_accents(lower(max(long_name))) AS long_name, strip_accents(lower(max(short_name))) AS short_name
    FROM raw.ea_ratings WHERE dob IS NOT NULL AND long_name IS NOT NULL GROUP BY ALL
), candidates AS (
    SELECT p.player_id, e.ea_id, jaro_winkler_similarity(n.name, e.long_name) + jaro_winkler_similarity(n.name, coalesce(e.short_name, '')) AS score
    FROM players p CROSS JOIN LATERAL (SELECT strip_accents(lower(p.name)) AS name) n JOIN people e ON e.dob::DATE = p.date_of_birth
    WHERE list_has_any(list_filter(regexp_split_to_array(n.name, '[^a-z]+'), lambda x: length(x) > 2),
                       regexp_split_to_array(e.long_name || ' ' || coalesce(e.short_name, ''), '[^a-z]+'))
)
SELECT player_id, ea_id FROM candidates
QUALIFY row_number() OVER (PARTITION BY player_id ORDER BY score DESC, ea_id) = 1 AND row_number() OVER (PARTITION BY ea_id ORDER BY score DESC, player_id) = 1;

-- Official Premier League squad lists: "Surname, First names" for anyone who played in the
-- league that season or the one before. Ambiguous names are left out.
CREATE TABLE official_homegrown AS
WITH listed AS (
    SELECT row_number() OVER () AS line, season, homegrown,
           regexp_split_to_array(strip_accents(lower(first_names)), '[^a-z]+') AS firsts, regexp_split_to_array(strip_accents(lower(last_name)), '[^a-z]+') AS lasts
    FROM raw.pl_squad_lists
), pool AS (
    SELECT DISTINCT s.season + o.n AS season, p.player_id, regexp_split_to_array(strip_accents(lower(p.name)), '[^a-z]+') AS words
    FROM player_seasons s JOIN players p USING (player_id) CROSS JOIN (VALUES (0), (1)) o(n) WHERE s.league_id = 'GB1'
), hits AS (
    SELECT l.line, l.homegrown, p.player_id FROM listed l JOIN pool p USING (season)
    WHERE length(p.words) > 1 AND list_contains(l.firsts, p.words[1]) AND list_has_any(list_filter(l.lasts, lambda x: length(x) > 2), p.words[2:])
    QUALIFY count(*) OVER (PARTITION BY l.line) = 1 AND count(*) OVER (PARTITION BY p.player_id, l.season) = 1
)
SELECT player_id, bool_or(homegrown) AS homegrown FROM hits GROUP BY player_id HAVING count(DISTINCT homegrown) = 1;
