-- Add a persistent counter for each user's ML model calls.
ALTER TABLE users
ADD COLUMN IF NOT EXISTS calls_used INTEGER NOT NULL DEFAULT 0;

-- Initialize counters using successful model calls already recorded.
WITH existing_calls AS (
    SELECT user_id, COUNT(*) AS total_calls
    FROM model_calls
    GROUP BY user_id
)
UPDATE users
SET calls_used = existing_calls.total_calls
FROM existing_calls
WHERE users.id = existing_calls.user_id;

-- Include asynchronous jobs that have not produced a ModelCall record.
WITH unfinished_jobs AS (
    SELECT user_id, COUNT(*) AS total_jobs
    FROM async_jobs
    WHERE status IN ('pending', 'running', 'failed')
    GROUP BY user_id
)
UPDATE users
SET calls_used = calls_used + unfinished_jobs.total_jobs
FROM unfinished_jobs
WHERE users.id = unfinished_jobs.user_id;
