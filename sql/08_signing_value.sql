-- What did each paid signing turn into? Every season with at least a year to judge it.
--   sold:        the fee received
--   still there: Transfermarkt value in June 2026
--   otherwise:   nothing (left for free, retired, or an undisclosed fee)
-- `minutes` is what the player gave on the pitch: competitive minutes for the club in his first two years there.
CREATE TABLE signing_value AS
WITH buys AS (
    SELECT * FROM paid_transfers WHERE season BETWEEN 2013 AND 2024 AND date_of_birth IS NOT NULL AND NOT EXISTS (FROM raw.deaths x WHERE x.player_id = paid_transfers.player_id AND x.club_id = paid_transfers.to_club_id)
), sale AS (
    SELECT b.transfer_id, x.fee_eur, x.transfer_date FROM buys b JOIN transfers x ON x.player_id = b.player_id AND x.from_club_id = b.to_club_id
     AND x.move_type = 'paid' AND x.transfer_date > b.transfer_date
    QUALIFY row_number() OVER (PARTITION BY b.transfer_id ORDER BY x.transfer_date, x.transfer_id) = 1
), gone AS (
    SELECT DISTINCT b.transfer_id FROM buys b JOIN transfers x ON x.player_id = b.player_id AND x.from_club_id = b.to_club_id
      JOIN clubs h ON h.club_id = b.to_club_id JOIN clubs n ON n.club_id = x.to_club_id
    WHERE x.transfer_date > b.transfer_date AND x.move_type IN ('free', 'undisclosed_or_internal', 'free_or_undisclosed') AND NOT starts_with(n.name, split_part(h.name, ' ', 1) || ' ')
), last_value AS (
    SELECT player_id, arg_max(value_eur, valued_on) AS value_eur, max(valued_on) AS valued_on FROM valuations GROUP BY player_id
), played AS (
    SELECT b.transfer_id, sum(a.minutes_played) AS minutes FROM buys b JOIN raw.appearances a ON a.player_id = b.player_id AND a.player_club_id = b.to_club_id
     AND a.date >= b.transfer_date AND a.date < b.transfer_date + 730 GROUP BY ALL
)
SELECT b.transfer_id, b.player_id, p.name AS player, b.season, b.transfer_date, b.to_club_id AS club_id, k.name AS club, b.to_league AS league_id,
       date_diff('day', b.date_of_birth, b.transfer_date) / 365.25 AS age, p.position, b.fee_eur AS cost,
       CASE WHEN s.transfer_id IS NOT NULL THEN 'sold' WHEN g.transfer_id IS NOT NULL THEN 'left without a fee'
            WHEN v.valued_on >= DATE '2025-09-01' THEN 'still there' ELSE 'left without a fee' END AS status,
       CASE status WHEN 'sold' THEN s.fee_eur WHEN 'still there' THEN v.value_eur ELSE 0 END AS back,
       CASE WHEN b.transfer_date <= DATE '2024-09-30' THEN coalesce(d.minutes, 0) END AS minutes   -- later signings have not had two seasons yet
FROM buys b JOIN players p USING (player_id) JOIN clubs k ON k.club_id = b.to_club_id
LEFT JOIN sale s USING (transfer_id) LEFT JOIN gone g USING (transfer_id) LEFT JOIN last_value v ON v.player_id = b.player_id LEFT JOIN played d USING (transfer_id);
