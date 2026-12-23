-- Club trading: what became of every paid signing? Includes players who left for
-- nothing, so clubs get no credit for showing only their winners.
CREATE TABLE signing_outcomes AS
WITH buys AS (
    SELECT * FROM paid_transfers WHERE season BETWEEN 2021 AND 2024
), exits AS (   -- first real departure; loans out don't count
    SELECT b.transfer_id, x.fee_eur AS exit_fee, x.move_type AS exit_type, x.transfer_date AS exit_date
    FROM buys b JOIN transfers x ON x.player_id = b.player_id AND x.from_club_id = b.to_club_id
     AND x.transfer_date > b.transfer_date AND x.transfer_date <= DATE '2026-06-30'
     AND x.move_type IN ('paid', 'free', 'undisclosed_or_internal')
    QUALIFY row_number() OVER (PARTITION BY b.transfer_id ORDER BY x.transfer_date, x.transfer_id) = 1
), marked AS (  -- value just before an undisclosed exit, or at the end of the data
    SELECT b.*, e.exit_fee, e.exit_type, e.exit_date, coalesce(e.exit_date, DATE '2026-06-30') AS mark_date
    FROM buys b LEFT JOIN exits e USING (transfer_id)
)
SELECT m.transfer_id, m.player_id, m.season, m.to_club_id AS club_id, k.name AS club, m.to_league AS league_id, m.fee_eur AS cost,
       CASE WHEN exit_type = 'paid' THEN 'sold' WHEN exit_type = 'free' THEN 'left for free'
            WHEN exit_type IS NOT NULL THEN 'undisclosed' ELSE 'still there' END AS status,
       CASE WHEN exit_type = 'paid' THEN exit_fee WHEN exit_type = 'free' THEN 0 ELSE coalesce(v.value_eur, 0) END AS outcome_eur
FROM marked m JOIN clubs k ON k.club_id = m.to_club_id
ASOF LEFT JOIN valuations v ON v.player_id = m.player_id AND v.valued_on <= m.mark_date;

-- Money between leagues, all paid deals since 2021/22.
CREATE TABLE league_flows AS
SELECT CASE WHEN l.tier IS NULL OR l.tier = 'Other' THEN 'Other' ELSE f.from_league END AS from_league, f.to_league,
       count(*) AS deals, sum(f.fee_eur) AS eur
FROM transfer_features f LEFT JOIN leagues l ON l.league_id = f.from_league
WHERE f.season >= 2021 GROUP BY ALL;
