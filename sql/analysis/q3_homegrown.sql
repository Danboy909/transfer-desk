-- Q3 first look: Premier League buyers only, so everyone faces the same "PL tax".
-- Splitting passport from training is the point: the quota rule is about training.
SELECT from_league = 'GB1' AS bought_from_pl, is_homegrown, is_english, count(*) AS deals,
       round(median(fee_eur) / 1e6, 1) AS median_fee_m,
       round(median(fee_eur / pre_value_eur), 2) AS median_fee_to_value
FROM transfer_features WHERE in_model_sample AND to_league = 'GB1' AND pre_value_eur IS NOT NULL AND is_homegrown IS NOT NULL
GROUP BY ALL ORDER BY ALL;
