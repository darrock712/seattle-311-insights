-- Unusual spikes last week: request types that came in far above normal for a council district.
-- "Normal" is the 12 weeks before. A spike is at least 20 requests and 3+ standard deviations over
-- that average, compared as squares because SQLite may be built without SQRT().
WITH weekly AS (
    SELECT
        date(created_at, 'weekday 0', '-6 days') AS week,      -- the Monday of that week
        request_type,
        district,
        COUNT(*) AS requests
    FROM requests
    WHERE district IS NOT NULL
    GROUP BY week, request_type, district
),
bounds AS (
    -- The first and last weeks in the data are usually cut short, so leave both out.
    SELECT
        date(MIN(created_at), 'weekday 0', '-6 days') AS first_week,
        date(MAX(created_at), 'weekday 0', '-6 days') AS last_week
    FROM requests
),
weeks AS (
    SELECT DISTINCT week FROM weekly, bounds WHERE week > first_week AND week < last_week
),
grid AS (
    -- A week with no requests has to count as 0, or the average comes out too high.
    SELECT w.week, s.request_type, s.district, COALESCE(c.requests, 0) AS requests
    FROM weeks AS w
    CROSS JOIN (SELECT DISTINCT request_type, district FROM weekly) AS s
    LEFT JOIN weekly AS c
        ON c.week = w.week AND c.request_type = s.request_type AND c.district = s.district
),
baseline AS (
    SELECT
        *,
        COUNT(*)                      OVER prior AS weeks_before,
        AVG(requests)                 OVER prior AS mean,
        AVG(1.0 * requests * requests) OVER prior AS mean_square
    FROM grid
    WINDOW prior AS (
        PARTITION BY request_type, district ORDER BY week
        ROWS BETWEEN 12 PRECEDING AND 1 PRECEDING
    )
)
SELECT
    week,
    request_type,
    district,
    requests,
    ROUND(mean, 1)                         AS usual,
    ROUND(requests / NULLIF(mean, 0), 1)   AS times_usual
FROM baseline
WHERE week = (SELECT MAX(week) FROM weeks)
    AND weeks_before = 12
    AND requests >= 20
    AND requests > mean
    AND (requests - mean) * (requests - mean) >= 9 * (mean_square - mean * mean)
ORDER BY requests - mean DESC, request_type, district;
