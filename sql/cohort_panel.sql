-- Stage 2: the cohort panel. One row per site x newcomer definition x arrival month x outcome.
--
-- Variables: newcomers_glob (data/parquet/*/newcomers.parquet)
--
-- newcomers   everyone who arrived that month under that definition
-- n_complete  those whose follow-up window for this outcome lies inside the dump
-- retained    of n_complete, how many were retained
-- A month is usable for an outcome only when n_complete = newcomers (spec.py enforces this).
--
-- 'first_post_question_first' is first_post restricted to users whose first post was a
-- question: Pospisil's newcomer definition, used only for reference point P.

WITH base AS (
    SELECT regexp_extract(filename, '([^/\\]+)[/\\]newcomers\.parquet$', 1) AS site,
           newcomer_def, cohort_month,
           any_post_90d, question_90d, answer_90d,
           any_post_365d, question_365d, answer_365d
    FROM read_parquet(getvariable('newcomers_glob'), filename = true)
    WHERE newcomer_def IN ('first_question', 'first_post')
    UNION ALL
    SELECT regexp_extract(filename, '([^/\\]+)[/\\]newcomers\.parquet$', 1),
           'first_post_question_first', cohort_month,
           any_post_90d, question_90d, answer_90d,
           any_post_365d, question_365d, answer_365d
    FROM read_parquet(getvariable('newcomers_glob'), filename = true)
    WHERE newcomer_def = 'first_post' AND NOT first_post_was_answer
),
long AS (
    SELECT * FROM base
    UNPIVOT INCLUDE NULLS (
        retained_flag FOR outcome IN (
            any_post_90d, question_90d, answer_90d, any_post_365d, question_365d, answer_365d
        )
    )
)
SELECT site,
       newcomer_def,
       cohort_month,
       outcome,
       COUNT(*)                                   AS newcomers,
       COUNT(retained_flag)                       AS n_complete,
       COALESCE(SUM(CAST(retained_flag AS INT)), 0) AS retained
FROM long
GROUP BY ALL
ORDER BY site, newcomer_def, outcome, cohort_month
