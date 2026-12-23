-- Q2 first look: how do fees, and the mark-up over prior value, change with age?
SELECT CASE WHEN age < 20 THEN '1: under 20' WHEN age < 22 THEN '2: 20-21' WHEN age < 24 THEN '3: 22-23'
            WHEN age < 26 THEN '4: 24-25' WHEN age < 28 THEN '5: 26-27' WHEN age < 30 THEN '6: 28-29' ELSE '7: 30+' END AS age_band,
       count(*) AS deals, round(median(fee_eur) / 1e6, 1) AS median_fee_m,
       round(median(pre_value_eur) / 1e6, 1) AS median_prior_value_m,
       round(median(fee_eur / pre_value_eur), 2) AS median_fee_to_value
FROM transfer_features WHERE in_model_sample AND pre_value_eur IS NOT NULL
GROUP BY age_band ORDER BY age_band;
