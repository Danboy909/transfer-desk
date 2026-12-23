-- Stage 2 inputs that look FORWARD on purpose. They judge deals after the fact
-- and must never be used to predict a fee.

-- What was the player worth one and two years after the deal?
CREATE TABLE transfer_outcomes AS
WITH marks AS (
    SELECT t.transfer_id, t.player_id, t.transfer_date, t.fee_eur, t.pre_value_eur, h.months,
           (t.transfer_date + to_months(h.months))::DATE AS mark_date
    FROM transfer_features t CROSS JOIN (VALUES (12), (24)) h(months)
    WHERE t.transfer_date + to_months(h.months) <= DATE '2026-06-12'   -- last valuation in the source
)
SELECT m.*, v.value_eur AS later_value_eur, v.valued_on
FROM marks m ASOF JOIN valuations v ON v.player_id = m.player_id AND v.valued_on <= m.mark_date
WHERE v.valued_on > m.transfer_date + (m.months * 30 - 200);   -- a fresh valuation, not a stale one

-- Year-on-year change in market value by age, for every player in the 8 leagues.
-- Uses all players, including those who later retired, so no survivorship problem
-- in who enters; it still needs a valuation a year later.
CREATE TABLE value_change_by_age AS
WITH start AS (
    SELECT DISTINCT ps.player_id, ps.season, p.position, p.date_of_birth, make_date(ps.season + 1, 6, 30) AS d0
    FROM player_seasons ps JOIN players p USING (player_id) JOIN leagues l USING (league_id)
    WHERE l.tier <> 'Other' AND ps.minutes >= 900 AND ps.season BETWEEN 2012 AND 2024 AND p.date_of_birth IS NOT NULL
), a AS (
    SELECT s.*, v.value_eur AS v0, v.valued_on AS on0 FROM start s ASOF JOIN valuations v ON v.player_id = s.player_id AND v.valued_on <= s.d0
), b AS (
    SELECT a.*, v.value_eur AS v1, v.valued_on AS on1, (a.d0 + INTERVAL 1 YEAR)::DATE AS d1
    FROM a ASOF LEFT JOIN valuations v ON v.player_id = a.player_id AND v.valued_on <= (a.d0 + INTERVAL 1 YEAR)::DATE
)
SELECT player_id, season, position, date_diff('day', date_of_birth, d0) / 365.25 AS age, v0,
       CASE WHEN on1 > on0 AND on1 > d1 - 300 THEN v1 END AS v1
FROM b WHERE on0 > d0 - 300 AND position IS NOT NULL;
