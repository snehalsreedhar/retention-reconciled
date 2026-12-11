-- Stage 3: one row per first-question newcomer with arrival features, for ONE site.
--
-- Variables (set by src/retention/composition.py):
--   newcomers_path, users_path, text_path   parquet files for one site
--   arrivals_from                           first arrival kept (2020-01-01: text starts then)
--   vocab_from, vocab_to                    every question posted in [vocab_from, vocab_to)
--                                           defines the pre-ChatGPT tag vocabulary
--
-- Newcomer = first question (stage 3 uses this definition only: under first_post, the first
-- question can come after arrival, so its features would not be fixed at arrival).
--
-- Every feature is known the moment the first question is posted. Whether it was answered,
-- scored or closed is deliberately absent: ChatGPT changed answerer supply, so those are
-- partly outcomes, not composition.

WITH nc AS (
    SELECT *
    FROM read_parquet(getvariable('newcomers_path'))
    WHERE newcomer_def = 'first_question'
      AND arrived_at >= CAST(getvariable('arrivals_from') AS TIMESTAMP)
      AND first_q_id IS NOT NULL
),

-- Tags used on any question before ChatGPT's release (since 2020).
vocab AS (
    SELECT DISTINCT unnest(Tags) AS tag
    FROM read_parquet(getvariable('text_path'))
    WHERE CreationDate >= CAST(getvariable('vocab_from') AS TIMESTAMP)
      AND CreationDate <  CAST(getvariable('vocab_to') AS TIMESTAMP)
),

-- How many of the first question's tags were never used before ChatGPT.
new_tags AS (
    SELECT n.user_id, COUNT(*) FILTER (WHERE v.tag IS NULL) AS n_new_tags
    FROM (SELECT user_id, unnest(tags) AS tag FROM nc) n
    LEFT JOIN vocab v USING (tag)
    GROUP BY n.user_id
)

SELECT nc.user_id,
       nc.cohort_month,
       nc.arrived_at,
       -- the question
       nc.tags,
       nc.n_tags,
       nc.title_chars,
       nc.body_chars,
       nc.has_code,
       nc.has_code_block,
       coalesce(t.n_new_tags, 0)                               AS n_new_tags,
       -- when it was asked
       nc.hour_utc,
       nc.weekday,
       -- who asked it
       greatest(date_diff('day', u.CreationDate, nc.arrived_at), 0) AS account_age_days,
       coalesce(nc.first_post_was_answer, FALSE)               AS answered_before_asking,
       -- outcomes (NULL where the window is incomplete)
       nc.any_post_90d,
       nc.any_post_365d,
       nc.question_365d
FROM nc
LEFT JOIN read_parquet(getvariable('users_path')) u ON u.Id = nc.user_id
LEFT JOIN new_tags t USING (user_id)
