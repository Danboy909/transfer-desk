-- Club trading: what became of every paid signing? Includes players who left for
-- nothing, so clubs get no credit for showing only their winners.
CREATE TABLE signing_outcomes AS
WITH buys AS (
    SELECT * FROM paid_transfers WHERE season BETWEEN 2021 AND 2024 AND NOT EXISTS (FROM raw.deaths x WHERE x.player_id = paid_transfers.player_id AND x.club_id = paid_transfers.to_club_id)
), exits AS (   -- first real departure; loans out don't count
    SELECT b.transfer_id, x.fee_eur AS exit_fee, x.move_type AS exit_type, x.transfer_date AS exit_date
    FROM buys b JOIN transfers x ON x.player_id = b.player_id AND x.from_club_id = b.to_club_id
     AND x.transfer_date > b.transfer_date AND x.transfer_date <= DATE '2026-06-30'
     AND x.move_type IN ('paid', 'free', 'undisclosed_or_internal', 'free_or_undisclosed')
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

-- Real money back: what clubs were actually paid for the players they bought, with no
-- Transfermarkt price anywhere. Only signings from 2013/14 to 2020/21, so there has been
-- time to sell. Undisclosed fees count as nothing, so these returns are slightly too low.
CREATE TABLE signing_cash AS
WITH buys AS (
    SELECT * FROM paid_transfers WHERE season BETWEEN 2013 AND 2020 AND NOT EXISTS (FROM raw.deaths x WHERE x.player_id = paid_transfers.player_id AND x.club_id = paid_transfers.to_club_id)
), sale AS (    -- the club's first sale of the player after buying him
    SELECT b.transfer_id, x.fee_eur, x.transfer_date FROM buys b JOIN transfers x ON x.player_id = b.player_id AND x.from_club_id = b.to_club_id
     AND x.move_type = 'paid' AND x.transfer_date > b.transfer_date
    QUALIFY row_number() OVER (PARTITION BY b.transfer_id ORDER BY x.transfer_date, x.transfer_id) = 1
), gone AS (    -- left for good without a disclosed fee, to a club other than its own reserves
    SELECT DISTINCT b.transfer_id FROM buys b JOIN transfers x ON x.player_id = b.player_id AND x.from_club_id = b.to_club_id
      JOIN clubs h ON h.club_id = b.to_club_id JOIN clubs n ON n.club_id = x.to_club_id
    WHERE x.transfer_date > b.transfer_date AND x.move_type IN ('free', 'undisclosed_or_internal', 'free_or_undisclosed') AND NOT starts_with(n.name, split_part(h.name, ' ', 1) || ' ')
)
SELECT b.transfer_id, b.player_id, b.season, b.to_club_id AS club_id, k.name AS club, b.to_league AS league_id, date_diff('day', b.date_of_birth, b.transfer_date) / 365.25 AS age,
       b.fee_eur AS cost, coalesce(s.fee_eur, 0) AS cash_back, s.transfer_date AS sold_on,
       CASE WHEN s.transfer_id IS NOT NULL THEN 'sold' WHEN g.transfer_id IS NOT NULL THEN 'left without a fee' ELSE 'still there or unknown' END AS status
FROM buys b JOIN clubs k ON k.club_id = b.to_club_id LEFT JOIN sale s USING (transfer_id) LEFT JOIN gone g USING (transfer_id);

-- Money between leagues, all paid deals since 2021/22.
CREATE TABLE league_flows AS
SELECT CASE WHEN l.tier IS NULL OR l.tier = 'Other' THEN 'Other' ELSE f.from_league END AS from_league, f.to_league,
       count(*) AS deals, sum(f.fee_eur) AS eur
FROM transfer_features f LEFT JOIN leagues l ON l.league_id = f.from_league
WHERE f.season >= 2021 GROUP BY ALL;
