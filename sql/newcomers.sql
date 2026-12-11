-- Stage 1: the newcomer table. One row per site x newcomer definition x user.
--
-- Variables (set by src/retention/newcomers.py):
--   slim_path, text_path, users_path   parquet files for ONE site
--   arrivals_from                       first arrival date kept (config.ARRIVALS_FROM, 2018);
--                                       arrival features exist only from TEXT_SINCE (2020)
--   dump_end                            exclusive end of the data: dump date + 1 day
--
-- Three newcomer definitions, because the stage 2 grid varies them:
--   first_question   arrival = user's first question ever (all years, not just 2020+)
--   first_post       arrival = user's first question OR answer ever
--   account_created  arrival = account creation; includes people who never post, so its
--                    outcome measures "became active", not "came back"
--
-- Outcomes: did the user post again in (arrival, arrival + W days], W in {90, 365}, counting
-- any post, questions only, or answers only. The arrival post itself never counts.
-- An outcome is NULL unless its whole window lies inside the dump: no partial follow-up.
--
-- Arrival features come from the user's first question and are fixed at the moment it was
-- posted. Whether it was answered, scored or closed is deliberately absent: ChatGPT changed
-- answerer supply, so those are partly outcomes, not composition.

WITH posts AS (
    SELECT * FROM read_parquet(getvariable('slim_path'))
    WHERE OwnerUserId > 0                       -- drops NULL (deleted accounts) and -1 (Community)
),

-- Each user's first question, ties broken by Id so the choice is deterministic.
first_q AS (
    SELECT OwnerUserId AS user_id, Id AS first_q_id, CreationDate AS first_q_at
    FROM posts
    WHERE PostTypeId = 1
    QUALIFY ROW_NUMBER() OVER (PARTITION BY OwnerUserId ORDER BY CreationDate, Id) = 1
),

-- Each user's first post of either type.
first_p AS (
    SELECT OwnerUserId AS user_id, Id AS first_post_id, CreationDate AS first_post_at,
           PostTypeId AS first_post_type
    FROM posts
    QUALIFY ROW_NUMBER() OVER (PARTITION BY OwnerUserId ORDER BY CreationDate, Id) = 1
),

arrivals AS (
    SELECT 'first_question' AS newcomer_def, user_id, first_q_at AS arrived_at,
           first_q_id AS arrival_post_id
    FROM first_q
    UNION ALL
    SELECT 'first_post', user_id, first_post_at, first_post_id
    FROM first_p
    UNION ALL
    SELECT 'account_created', Id, CreationDate, NULL
    FROM read_parquet(getvariable('users_path'))
    WHERE Id > 0
),

in_range AS (
    SELECT *
    FROM arrivals
    WHERE arrived_at >= CAST(getvariable('arrivals_from') AS TIMESTAMP)
      AND arrived_at <  CAST(getvariable('dump_end') AS TIMESTAMP)
),

-- Later activity within 365 days of arrival (the 90-day flags are a subset).
activity AS (
    SELECT a.newcomer_def, a.user_id,
           bool_or(p.CreationDate <= a.arrived_at + INTERVAL 90 DAY)                         AS any_post_90d,
           bool_or(p.PostTypeId = 1 AND p.CreationDate <= a.arrived_at + INTERVAL 90 DAY)    AS question_90d,
           bool_or(p.PostTypeId = 2 AND p.CreationDate <= a.arrived_at + INTERVAL 90 DAY)    AS answer_90d,
           TRUE                                                                              AS any_post_365d,
           bool_or(p.PostTypeId = 1)                                                         AS question_365d,
           bool_or(p.PostTypeId = 2)                                                         AS answer_365d,
           COUNT(*)                                                                          AS n_posts_365d
    FROM in_range a
    JOIN posts p
      ON p.OwnerUserId = a.user_id
     AND p.CreationDate >= a.arrived_at
     AND p.CreationDate <= a.arrived_at + INTERVAL 365 DAY
     AND p.Id IS DISTINCT FROM a.arrival_post_id
    GROUP BY a.newcomer_def, a.user_id
),

-- Arrival features of the first question (text exists for questions since TEXT_SINCE).
features AS (
    SELECT Id                                      AS first_q_id,
           len(Tags)                               AS n_tags,
           Tags[1]                                 AS first_tag,
           Tags                                    AS tags,
           length(Title)                           AS title_chars,
           length(Body)                            AS body_chars,
           Body LIKE '%<code>%'                    AS has_code,
           Body LIKE '%<pre%'                      AS has_code_block,
           hour(CreationDate)                      AS hour_utc,
           isodow(CreationDate)                    AS weekday
    FROM read_parquet(getvariable('text_path'))
)

SELECT a.newcomer_def,
       a.user_id,
       a.arrived_at,
       date_trunc('month', a.arrived_at)::DATE                         AS cohort_month,
       a.arrival_post_id,
       q.first_q_id,
       q.first_q_at,
       -- answered before asking: arrived as an answerer under first_post
       p.first_post_type = 2                                           AS first_post_was_answer,
       f.n_tags, f.first_tag, f.tags, f.title_chars, f.body_chars,
       f.has_code, f.has_code_block, f.hour_utc, f.weekday,
       a.arrived_at + INTERVAL 90 DAY  <= CAST(getvariable('dump_end') AS TIMESTAMP) AS complete_90d,
       a.arrived_at + INTERVAL 365 DAY <= CAST(getvariable('dump_end') AS TIMESTAMP) AS complete_365d,
       CASE WHEN complete_90d  THEN coalesce(v.any_post_90d,  FALSE) END AS any_post_90d,
       CASE WHEN complete_90d  THEN coalesce(v.question_90d,  FALSE) END AS question_90d,
       CASE WHEN complete_90d  THEN coalesce(v.answer_90d,    FALSE) END AS answer_90d,
       CASE WHEN complete_365d THEN coalesce(v.any_post_365d, FALSE) END AS any_post_365d,
       CASE WHEN complete_365d THEN coalesce(v.question_365d, FALSE) END AS question_365d,
       CASE WHEN complete_365d THEN coalesce(v.answer_365d,   FALSE) END AS answer_365d,
       CASE WHEN complete_365d THEN coalesce(v.n_posts_365d,  0)     END AS n_posts_365d
FROM in_range a
LEFT JOIN first_q  q USING (user_id)
LEFT JOIN first_p  p USING (user_id)
LEFT JOIN features f ON f.first_q_id = q.first_q_id
LEFT JOIN activity v USING (newcomer_def, user_id)
