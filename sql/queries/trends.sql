-- Month-over-month change per request type for the latest complete month.
-- A type x month grid fills months with no requests as 0, then LAG() reads the month before.
WITH latest AS (
    SELECT substr(MAX(created_at), 1, 7) AS in_progress FROM requests
),
counts AS (
    SELECT month, request_type, COUNT(*) AS requests
    FROM requests_v
    WHERE month < (SELECT in_progress FROM latest)
    GROUP BY month, request_type
),
grid AS (
    SELECT m.month, t.request_type, COALESCE(c.requests, 0) AS requests
    FROM (SELECT DISTINCT month FROM counts) AS m
    CROSS JOIN (SELECT DISTINCT request_type FROM counts) AS t
    LEFT JOIN counts AS c ON c.month = m.month AND c.request_type = t.request_type
),
changes AS (
    SELECT
        month,
        request_type,
        requests,
        LAG(requests) OVER (PARTITION BY request_type ORDER BY month) AS prev_requests
    FROM grid
)
SELECT
    month,
    request_type,
    requests,
    prev_requests,
    requests - prev_requests                                   AS change,
    ROUND(100.0 * (requests - prev_requests) / NULLIF(prev_requests, 0), 1) AS pct_change
FROM changes
WHERE month = (SELECT MAX(month) FROM counts) AND prev_requests IS NOT NULL
ORDER BY change DESC, request_type;
