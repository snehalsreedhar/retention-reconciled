-- Stage 0 data checks. Expects views posts_slim, posts_text, users for ONE site, and
-- variables dump_date, text_since, network_epoch (see tests/test_data_checks.py).
-- Each check returns: check, n_bad, n_total. A check passes when n_bad / n_total is within
-- the tolerance set in the test.

-- 1. Every answer points to a question that exists in the dump.
--    Answers to deleted questions should be deleted too, so this should be (near) zero.
SELECT 'answer_parent_is_question' AS "check",
       COUNT(*) FILTER (WHERE q.Id IS NULL) AS n_bad,
       COUNT(*)                            AS n_total
FROM posts_slim a
LEFT JOIN posts_slim q
  ON q.Id = a.ParentId AND q.PostTypeId = 1
WHERE a.PostTypeId = 2

UNION ALL
-- 2. Only answers have a ParentId.
SELECT 'questions_have_no_parent',
       COUNT(*) FILTER (WHERE ParentId IS NOT NULL),
       COUNT(*)
FROM posts_slim
WHERE PostTypeId = 1

UNION ALL
-- 3. No post dates outside the dump window.
SELECT 'post_dates_in_window',
       COUNT(*) FILTER (
           WHERE CreationDate <  CAST(getvariable('network_epoch') AS TIMESTAMP)
              OR CreationDate >= CAST(getvariable('dump_date') AS TIMESTAMP) + INTERVAL 1 DAY),
       COUNT(*)
FROM posts_slim

UNION ALL
-- 4. No user creation dates outside the dump window.
SELECT 'user_dates_in_window',
       COUNT(*) FILTER (
           WHERE CreationDate <  CAST(getvariable('network_epoch') AS TIMESTAMP)
              OR CreationDate >= CAST(getvariable('dump_date') AS TIMESTAMP) + INTERVAL 1 DAY),
       COUNT(*)
FROM users

UNION ALL
-- 5. Post and user ids are unique.
SELECT 'post_ids_unique', COUNT(*) - COUNT(DISTINCT Id), COUNT(*) FROM posts_slim
UNION ALL
SELECT 'user_ids_unique', COUNT(*) - COUNT(DISTINCT Id), COUNT(*) FROM users

UNION ALL
-- 6. The text table is exactly the slim table's questions from text_since onward.
SELECT 'text_matches_slim_questions',
       (SELECT COUNT(*) FROM posts_text t ANTI JOIN posts_slim s
            ON s.Id = t.Id AND s.PostTypeId = 1)
     + ABS((SELECT COUNT(*) FROM posts_text)
         - (SELECT COUNT(*) FROM posts_slim
            WHERE PostTypeId = 1
              AND CreationDate >= CAST(getvariable('text_since') AS TIMESTAMP))),
       (SELECT COUNT(*) FROM posts_text)

UNION ALL
-- 7. No watermark-pattern ids survived the filter.
SELECT 'no_watermark_ids',
       COUNT(*) FILTER (WHERE Id >= 1000000000),
       COUNT(*)
FROM posts_slim

UNION ALL
-- 8. Post owners exist in Users (needed for the account-creation newcomer definition).
--    Deleted accounts show up as NULL owners, not dangling ids, so this should be ~zero.
SELECT 'post_owner_in_users',
       COUNT(*) FILTER (WHERE u.Id IS NULL),
       COUNT(*)
FROM posts_slim p
LEFT JOIN users u ON u.Id = p.OwnerUserId
WHERE p.OwnerUserId IS NOT NULL;
