-- Q1 first look: what do clubs in each league pay relative to the player's prior market value?
SELECT to_league, count(*) AS deals, round(median(fee_eur) / 1e6, 1) AS median_fee_m,
       round(sum(fee_eur) / 1e9, 2) AS spend_bn,
       round(median(fee_eur / pre_value_eur), 2) AS median_fee_to_value,
       round(sum(fee_eur) / sum(pre_value_eur), 2) AS spend_weighted_fee_to_value
FROM transfer_features WHERE in_model_sample AND pre_value_eur IS NOT NULL
GROUP BY to_league ORDER BY median_fee_to_value DESC;
