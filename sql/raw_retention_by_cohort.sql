-- Raw newcomer retention by monthly arrival cohort, every site, one definition pair.
-- Variables: newcomers_glob, newcomer_def, outcome (a boolean column of newcomers.parquet)
-- Only cohorts whose follow-up window is complete are kept (outcome IS NOT NULL).
-- These are raw rates for orientation, not effects: no controls, no counterfactual.

SELECT regexp_extract(filename, '([^/\\]+)[/\\]newcomers\.parquet$', 1) AS site,
       cohort_month,
       COUNT(*)                                         AS newcomers,
       AVG(CAST(outcome_value AS DOUBLE))               AS retention_rate
FROM (
    SELECT filename, cohort_month,
           CASE getvariable('outcome')
               WHEN 'any_post_365d' THEN any_post_365d
               WHEN 'question_365d' THEN question_365d
               WHEN 'answer_365d'   THEN answer_365d
               WHEN 'any_post_90d'  THEN any_post_90d
               WHEN 'question_90d'  THEN question_90d
               WHEN 'answer_90d'    THEN answer_90d
           END AS outcome_value
    FROM read_parquet(getvariable('newcomers_glob'), filename = true)
    WHERE newcomer_def = getvariable('newcomer_def')
)
WHERE outcome_value IS NOT NULL
GROUP BY ALL
ORDER BY site, cohort_month
